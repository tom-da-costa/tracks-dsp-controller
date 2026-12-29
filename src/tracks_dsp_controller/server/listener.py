"""HTTPS on its own port (``--https-port``); the HTTP port (``--port``) redirects to it.

uvicorn serves either HTTP or HTTPS on a socket. To answer someone who types the address
without ``https://``, each connection's first byte is looked at (without reading it): ``0x16``
opens a TLS handshake and the connection goes to uvicorn with TLS; anything else is plain HTTP
and gets a ``308`` redirect to the same address in https. The HTTP port is listened to in the
same way, but redirects both, so that an ``https://`` address with that port still works.

Only public asyncio calls are used (``sock_accept``, ``connect_accepted_socket``), so it works
with every event loop, Windows' included; the first byte is peeked in a worker thread.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import re
import socket
import ssl
import sys
from collections.abc import Callable

import uvicorn

log = logging.getLogger(__name__)

TLS_HANDSHAKE = 0x16  # first byte of a TLS record carrying a ClientHello
PEEK_TIMEOUT_S = 10.0
REQUEST_HEAD_MAX = 8192
_HOST_RE = re.compile(r"^[A-Za-z0-9.\-]+(:\d{1,5})?$|^\[[0-9A-Fa-f:.]+\](:\d{1,5})?$")
_PORT_RE = re.compile(r":\d{1,5}$")


class RedirectProtocol(asyncio.Protocol):
    """Answer one HTTP request with a redirect to the same URL in https, on ``https_port``
    (None: the port the request was sent to)."""

    def __init__(self, https_port: int | None = None) -> None:
        self.https_port = https_port
        self.fallback_host = ""
        self.transport: asyncio.Transport | None = None
        self.buffer = b""
        self.timer: asyncio.TimerHandle | None = None

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        assert isinstance(transport, asyncio.Transport)
        self.transport = transport
        host, port = transport.get_extra_info("sockname")[:2]
        self.fallback_host = f"[{host}]:{port}" if ":" in host else f"{host}:{port}"
        self.timer = asyncio.get_running_loop().call_later(PEEK_TIMEOUT_S, transport.close)

    def connection_lost(self, exc: Exception | None) -> None:
        if self.timer is not None:
            self.timer.cancel()

    def data_received(self, data: bytes) -> None:
        assert self.transport is not None
        self.buffer += data
        if b"\r\n\r\n" not in self.buffer and len(self.buffer) < REQUEST_HEAD_MAX:
            return
        self.transport.write(redirect_response(self.buffer, self.fallback_host, self.https_port))
        self.transport.close()


def redirect_response(head: bytes, fallback_host: str, https_port: int | None = None) -> bytes:
    """The ``308`` response for the request ``head`` (its first line and headers), to
    ``https_port`` (None: the port of the request's own address)."""
    lines = head.split(b"\r\n\r\n", 1)[0].decode("latin-1").split("\r\n")
    parts = lines[0].split(" ")
    target = parts[1] if len(parts) == 3 and parts[1].startswith("/") else "/"
    host = fallback_host
    for line in lines[1:]:
        name, _, value = line.partition(":")
        if name.strip().lower() == "host" and _HOST_RE.match(value.strip()):
            host = value.strip()
    if any(ch in target for ch in "\r\n"):
        host, target = fallback_host, "/"
    if https_port is not None:
        host = f"{_PORT_RE.sub('', host)}:{https_port}"
    location = f"https://{host}{target}"
    body = f"Use HTTPS: {location}\n".encode()
    return (
        "HTTP/1.1 308 Permanent Redirect\r\n"
        f"Location: {location}\r\n"
        "Content-Type: text/plain; charset=utf-8\r\n"
        f"Content-Length: {len(body)}\r\n"
        "Connection: close\r\n\r\n"
    ).encode() + body


def _peek(conn: socket.socket) -> bytes:
    conn.settimeout(PEEK_TIMEOUT_S)
    try:
        return conn.recv(1, socket.MSG_PEEK)
    finally:
        conn.setblocking(False)


class DualListener:
    """Accepts on one socket and dispatches each connection to TLS or to the redirect
    (to ``https_port``, None: the same port).

    Has what uvicorn needs of an ``asyncio.Server`` at shutdown: ``close()``,
    ``wait_closed()`` and ``sockets``."""

    def __init__(
        self,
        sock: socket.socket,
        app_protocol: Callable[[], asyncio.Protocol],
        context: ssl.SSLContext,
        https_port: int | None = None,
    ) -> None:
        self.sock = sock
        self.sockets = [sock]
        self.app_protocol = app_protocol
        self.context = context
        self.https_port = https_port
        self._task: asyncio.Task[None] | None = None
        self._pending: set[asyncio.Task[None]] = set()

    def start(self) -> None:
        self._task = asyncio.create_task(self._accept_loop(), name="https-accept")

    async def _accept_loop(self) -> None:
        loop = asyncio.get_running_loop()
        while True:
            try:
                conn, _ = await loop.sock_accept(self.sock)
            except OSError as exc:
                if self.sock.fileno() == -1:
                    return  # closed
                log.warning("accept failed: %s", exc)
                await asyncio.sleep(0.1)
                continue
            task = asyncio.create_task(self._dispatch(conn))
            self._pending.add(task)
            task.add_done_callback(self._pending.discard)

    async def _dispatch(self, conn: socket.socket) -> None:
        loop = asyncio.get_running_loop()
        try:
            first = await asyncio.to_thread(_peek, conn)
            if not first:
                conn.close()
                return
            if first[0] == TLS_HANDSHAKE:
                await loop.connect_accepted_socket(
                    self.app_protocol, conn, ssl=self.context, ssl_handshake_timeout=PEEK_TIMEOUT_S
                )
            else:
                await loop.connect_accepted_socket(lambda: RedirectProtocol(self.https_port), conn)
        except (OSError, ssl.SSLError, TimeoutError) as exc:
            log.debug("connection dropped before it started: %s", exc)
            with contextlib.suppress(OSError):
                conn.close()

    def close(self) -> None:
        if self._task is not None:
            self._task.cancel()
        with contextlib.suppress(OSError):
            self.sock.close()

    async def wait_closed(self) -> None:
        if self._task is not None:
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
        for task in list(self._pending):
            task.cancel()


class HttpsServer(uvicorn.Server):
    """uvicorn with HTTPS on ``config.port``, and ``http_port`` redirected to it (when it is the
    same port, that one redirects plain http by itself)."""

    def __init__(self, config: uvicorn.Config, context: ssl.SSLContext, http_port: int) -> None:
        super().__init__(config)
        self.context = context
        self.http_port = http_port

    async def startup(self, sockets: list[socket.socket] | None = None) -> None:
        await self.lifespan.startup()
        if self.lifespan.should_exit:
            sys.exit(3)
        config = self.config
        loop = asyncio.get_running_loop()

        def create_protocol() -> asyncio.Protocol:
            protocol: asyncio.Protocol = config.http_protocol_class(  # type: ignore[call-arg]
                config=config,
                server_state=self.server_state,
                app_state=self.lifespan.state,
                _loop=loop,
            )
            return protocol

        ports = [config.port]
        if self.http_port != config.port:
            ports.append(self.http_port)
        family = socket.AF_INET6 if ":" in config.host else socket.AF_INET
        socks: list[socket.socket] = []
        for port in ports:
            try:
                sock = socket.create_server((config.host, port), family=family)
            except OSError as exc:
                log.error("port %d: %s", port, exc)
                for opened in socks:
                    opened.close()
                await self.lifespan.shutdown()
                sys.exit(3)
            sock.setblocking(False)
            socks.append(sock)
        https_port = socks[0].getsockname()[1]
        listeners = [DualListener(socks[0], create_protocol, self.context)]
        listeners += [
            DualListener(sock, lambda: RedirectProtocol(https_port), self.context, https_port)
            for sock in socks[1:]
        ]
        for listener in listeners:
            listener.start()
        self.servers = listeners  # type: ignore[assignment]
        log.info(
            "Uvicorn running on https://%s:%d (http on port %d is redirected to it)",
            config.host,
            https_port,
            socks[-1].getsockname()[1],
        )
        self.started = True
