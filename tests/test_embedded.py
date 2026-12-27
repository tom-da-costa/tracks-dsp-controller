"""The server started inside another program (the Android app's direct mode)."""

from __future__ import annotations

import subprocess
import sys

import httpx
import pytest

from tracks_dsp_controller import embedded


@pytest.fixture(autouse=True)
def stopped():
    yield
    assert embedded.stop()


def test_starts_without_a_dsp_and_stops():
    port = embedded.start("4242")
    base = f"http://127.0.0.1:{port}"
    assert httpx.get(f"{base}/api/health").json()["devices"] == []
    assert httpx.post(f"{base}/api/login", json={"pin": "0000"}).status_code == 401
    assert httpx.post(f"{base}/api/login", json={"pin": "4242"}).json()["token"]
    assert embedded.stop()
    with pytest.raises(httpx.ConnectError):
        httpx.get(f"{base}/api/health")


def test_starting_again_replaces_the_server():
    first = embedded.start("1111")
    second = embedded.start("2222")
    with pytest.raises(httpx.ConnectError):
        httpx.get(f"http://127.0.0.1:{first}/api/health")
    response = httpx.post(f"http://127.0.0.1:{second}/api/login", json={"pin": "2222"})
    assert response.status_code == 200


def test_needs_no_native_package_but_pydantic_core():
    """What Android has no wheel for must not be imported (in a new process: this one has)."""
    code = """
import sys
for name in ("uvloop", "httptools", "cryptography", "watchfiles", "yaml", "dotenv", "hid"):
    sys.modules[name] = None  # importing it fails
from tracks_dsp_controller import embedded
embedded.start("4242", "9.8.7")
from tracks_dsp_controller.server import app
assert app.__version__ == "9.8.7"
assert embedded.stop()
"""
    subprocess.run([sys.executable, "-c", code], check=True, timeout=60)
