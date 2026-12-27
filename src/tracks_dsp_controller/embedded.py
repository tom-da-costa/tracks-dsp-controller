"""The server inside another program: started and stopped by calls, in a thread of its own.

Prototype for the Android app (``android/``, "Direct to the DSP"): Kotlin calls ``start`` and
``stop`` through Chaquopy. The server listens on the loopback interface only, on a free port, and
starts without a DSP: the UI adds it. Only pure-Python packages are needed, besides
``pydantic-core`` (no uvloop, httptools nor cryptography).
"""

from __future__ import annotations

import asyncio
import logging
import socket
import threading
import time

import tracks_dsp_controller

log = logging.getLogger(__name__)

HOST = "127.0.0.1"
START_TIMEOUT_S = 30.0
STOP_TIMEOUT_S = 5.0


class EmbeddedServer:
    """One server and its thread."""

    def __init__(self, pin: str) -> None:
        import uvicorn

        from tracks_dsp_controller.protocol.profile import load_profile
        from tracks_dsp_controller.server.app import create_app
        from tracks_dsp_controller.server.settings import ServerConfig

        self._socket = socket.create_server((HOST, 0))
        self.port: int = self._socket.getsockname()[1]
        config = ServerConfig(host=HOST, port=self.port, pin=pin)
        app = create_app(config, load_profile(), profile_for=lambda key: load_profile(model=key))
        self._server = uvicorn.Server(
            uvicorn.Config(app, log_level="warning", access_log=False, ws_ping_interval=20)
        )
        self._thread = threading.Thread(target=self._run, name="tdsp-server", daemon=True)

    def _run(self) -> None:
        try:
            asyncio.run(self._server.serve(sockets=[self._socket]))
        except BaseException:  # uvicorn may raise SystemExit
            log.exception("the embedded server stopped")
        finally:
            self._socket.close()

    def start(self) -> None:
        self._thread.start()
        deadline = time.monotonic() + START_TIMEOUT_S
        while not self._server.started:
            if not self._thread.is_alive() or time.monotonic() > deadline:
                raise RuntimeError("the embedded server did not start")
            time.sleep(0.01)

    def stop(self) -> bool:
        """Close the connections to the DSPs (they are free for another client), then the server;
        whether it stopped in time."""
        self._server.should_exit = True
        self._thread.join(STOP_TIMEOUT_S)
        if self._thread.is_alive():  # a client that does not close its WebSocket
            self._server.force_exit = True
            self._thread.join(STOP_TIMEOUT_S)
        return not self._thread.is_alive()


# One per process: what the Android app holds.
_current: EmbeddedServer | None = None
_guard = threading.Lock()


def start(pin: str, version: str = "") -> int:
    """Start the server (stopping the previous one) and return its port. ``version``: the app's,
    as an embedded copy has no package metadata to read it from."""
    global _current
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    with _guard:
        if _current is not None:
            _current.stop()
            _current = None
        if version:  # before server.app reads it
            tracks_dsp_controller.__version__ = version
        server = EmbeddedServer(pin)
        server.start()
        _current = server
        return server.port


def stop() -> bool:
    """Stop the server; whether it did (True when none runs)."""
    global _current
    with _guard:
        server, _current = _current, None
        return server is None or server.stop()
