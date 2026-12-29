"""HTTPS: self-signed certificate, and the app on an HTTP port and an HTTPS one."""

import asyncio
import ipaddress
import socket
import ssl
from pathlib import Path

import pytest
import uvicorn

from tracks_dsp_controller import cli
from tracks_dsp_controller.server import tls
from tracks_dsp_controller.server.listener import (
    DualListener,
    HttpAndHttpsServer,
    redirect_response,
)

NAMES: list[tls.HostName] = ["localhost", ipaddress.ip_address("127.0.0.1")]


def test_self_signed_is_generated_then_reused(tmp_path: Path) -> None:
    files = tls.self_signed(tmp_path, NAMES)
    assert files.cert.exists()
    assert files.key.stat().st_mode & 0o077 == 0  # the key is private
    first = files.cert.read_bytes()
    assert tls.self_signed(tmp_path, NAMES).cert.read_bytes() == first  # kept across restarts
    # a new address of this machine: renewed so that it is covered
    renewed = tls.self_signed(tmp_path, [*NAMES, ipaddress.ip_address("192.0.2.7")])
    assert renewed.cert.read_bytes() != first
    assert isinstance(tls.server_context(renewed), ssl.SSLContext)


def test_unusable_files_are_reported(tmp_path: Path) -> None:
    (tmp_path / "cert.pem").write_text("not a certificate")
    with pytest.raises(tls.TlsError, match="cannot use"):
        tls.server_context(tls.TlsFiles(tmp_path / "cert.pem", tmp_path / "missing.pem"))


def test_an_unwritable_directory_is_reported(tmp_path: Path) -> None:
    (tmp_path / "file").write_text("")
    with pytest.raises(tls.TlsError, match="--https-dir"):
        tls.self_signed(tmp_path / "file" / "tls", NAMES)


def test_parse_names() -> None:
    assert tls.parse_names(" 192.168.1.10, dsp.local ,,") == [
        ipaddress.ip_address("192.168.1.10"),
        "dsp.local",
    ]
    with pytest.raises(tls.TlsError, match="not a host name"):
        tls.parse_names("bad name")


def test_local_names_include_localhost() -> None:
    names = [str(n) for n in tls.local_names()]
    assert "localhost" in names
    assert "127.0.0.1" in names
    assert "0.0.0.0" not in names


def test_redirect_response() -> None:
    head = b"GET /presets?x=1 HTTP/1.1\r\nHost: dsp.local:8080\r\nAccept: */*\r\n\r\n"
    response = redirect_response(head, "10.0.0.5:8080")
    assert response.startswith(b"HTTP/1.1 308 Permanent Redirect\r\n")
    assert b"Location: https://dsp.local:8080/presets?x=1\r\n" in response
    # no usable Host header: the address the connection came in on
    assert b"Location: https://10.0.0.5:8080/\r\n" in redirect_response(
        b"GET / HTTP/1.0\r\n\r\n", "10.0.0.5:8080"
    )
    # a forged Host header is not copied
    forged = b"GET / HTTP/1.1\r\nHost: evil\r\nX: y\r\nHost: a b\r\n\r\n"
    assert b"Location: https://evil/\r\n" in redirect_response(forged, "h:1")
    assert b"Location: https://h:1/\r\n" in redirect_response(
        b"GET / HTTP/1.1\r\nHost: a\x0bb\r\n\r\n", "h:1"
    )
    assert b"https://[::1]:8080/" in redirect_response(
        b"GET / HTTP/1.1\r\nHost: [::1]:8080\r\n\r\n", "h:1"
    )


class Echo(asyncio.Protocol):
    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        assert isinstance(transport, asyncio.Transport)
        self.transport = transport
        self.tls = transport.get_extra_info("sslcontext") is not None

    def data_received(self, data: bytes) -> None:
        self.transport.write(b"tls:" + data if self.tls else b"plain:" + data)


async def test_one_port_serves_tls_and_redirects_plain_http(tmp_path: Path) -> None:
    context = tls.server_context(tls.self_signed(tmp_path, NAMES))
    sock = socket.create_server(("127.0.0.1", 0))
    sock.setblocking(False)
    port = sock.getsockname()[1]
    listener = DualListener(sock, Echo, context)
    listener.start()
    try:
        # TLS: the app's protocol, over TLS
        client = ssl.create_default_context()
        client.check_hostname = False
        client.verify_mode = ssl.CERT_NONE
        reader, writer = await asyncio.open_connection("127.0.0.1", port, ssl=client)
        writer.write(b"hello")
        assert await asyncio.wait_for(reader.read(100), 5) == b"tls:hello"
        writer.close()
        # plain HTTP: redirected
        reader, writer = await asyncio.open_connection("127.0.0.1", port)
        writer.write(b"GET /x HTTP/1.1\r\nHost: 127.0.0.1:%d\r\n\r\n" % port)
        response = await asyncio.wait_for(reader.read(), 5)
        assert response.startswith(b"HTTP/1.1 308")
        assert b"Location: https://127.0.0.1:%d/x\r\n" % port in response
        writer.close()
        # a client that connects and leaves at once does not disturb the listener
        _, writer = await asyncio.open_connection("127.0.0.1", port)
        writer.close()
        reader, writer = await asyncio.open_connection("127.0.0.1", port, ssl=client)
        writer.write(b"again")
        assert await asyncio.wait_for(reader.read(100), 5) == b"tls:again"
        writer.close()
    finally:
        listener.close()
        await listener.wait_closed()


async def _get(port: int, client: ssl.SSLContext | None) -> bytes:
    reader, writer = await asyncio.open_connection("127.0.0.1", port, ssl=client)
    writer.write(b"GET /x HTTP/1.1\r\nHost: 127.0.0.1:%d\r\nConnection: close\r\n\r\n" % port)
    response = await asyncio.wait_for(reader.read(), 5)
    writer.close()
    return response


def _free_port() -> int:
    with socket.create_server(("127.0.0.1", 0)) as sock:
        port: int = sock.getsockname()[1]
        return port


def _server(tmp_path: Path, http_port: int, https_port: int) -> HttpAndHttpsServer:
    async def app(scope, receive, send) -> None:  # type: ignore[no-untyped-def]
        body = scope["scheme"].encode()
        headers = [(b"content-length", b"%d" % len(body))]
        await send({"type": "http.response.start", "status": 200, "headers": headers})
        await send({"type": "http.response.body", "body": body})

    config = uvicorn.Config(app, host="127.0.0.1", port=http_port, lifespan="off", log_config=None)
    context = tls.server_context(tls.self_signed(tmp_path, NAMES))
    return HttpAndHttpsServer(config, context, https_port)


async def test_both_ports_serve_the_app(tmp_path: Path) -> None:
    http_port, https_port = _free_port(), _free_port()
    server = _server(tmp_path, http_port, https_port)
    task = asyncio.create_task(server.serve())
    try:
        async with asyncio.timeout(10):
            while not server.started:
                await asyncio.sleep(0.01)
        client = ssl.create_default_context(cafile=tmp_path / tls.CERT_NAME)
        response = await _get(https_port, client)
        assert response.startswith(b"HTTP/1.1 200")
        assert response.endswith(b"\r\n\r\nhttps")
        response = await _get(http_port, None)  # not redirected
        assert response.startswith(b"HTTP/1.1 200")
        assert response.endswith(b"\r\n\r\nhttp")
        # http:// typed with the HTTPS port
        location = b"Location: https://127.0.0.1:%d/x\r\n" % https_port
        assert location in await _get(https_port, None)
    finally:
        server.should_exit = True
        await asyncio.wait_for(task, 10)


@pytest.mark.parametrize("busy_is_https", [False, True])
async def test_a_busy_port_stops_the_start(tmp_path: Path, busy_is_https: bool) -> None:
    free = _free_port()
    with socket.create_server(("127.0.0.1", 0)) as busy:
        taken = busy.getsockname()[1]
        server = _server(tmp_path, *((free, taken) if busy_is_https else (taken, free)))
        server.config.load()
        server.lifespan = server.config.lifespan_class(server.config)
        with pytest.raises(SystemExit):
            await server.startup()
    socket.create_server(("127.0.0.1", free)).close()  # released


@pytest.mark.parametrize(
    ("options", "variables"),
    [
        (["--https-cert", "c.pem", "--https-key", "k.pem"], {}),
        ([], {"TDSP_HTTPS_CERT": "c.pem", "TDSP_HTTPS_KEY": "k.pem"}),
    ],
)
def test_https_settings_without_https_are_refused(
    options: list[str],
    variables: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Not ignored: the server would silently be on HTTP only."""
    for name, value in variables.items():
        monkeypatch.setenv(name, value)
    assert cli.main(["--dsp", "demo", *options]) == 1
    assert "--https" in capsys.readouterr().err


OLD_NAMES = ["cert", "key", "names", "dir"]


@pytest.mark.parametrize(
    ("option", "instead"),
    [("--tls-self-signed", "--https"), *((f"--tls-{n}", f"--https-{n}") for n in OLD_NAMES)],
)
def test_an_old_option_names_its_replacement(
    option: str, instead: str, capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit):
        cli.main(["--dsp", "demo", "--https", option, "x"])
    assert capsys.readouterr().err.rstrip().endswith(f"use {instead}")


@pytest.mark.parametrize(
    ("name", "instead"),
    [
        ("TDSP_TLS_SELF_SIGNED", "TDSP_HTTPS=true"),
        *((f"TDSP_TLS_{n.upper()}", f"TDSP_HTTPS_{n.upper()}") for n in OLD_NAMES),
    ],
)
def test_an_old_variable_names_its_replacement(
    name: str, instead: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv(name, "true")
    assert cli.main(["--dsp", "demo", "--https"]) == 1
    assert capsys.readouterr().err.rstrip().endswith(f"use {instead}")
