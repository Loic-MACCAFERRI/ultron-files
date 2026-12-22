"""The desktop app must not wait on ports nobody uses."""

from __future__ import annotations

import http.server
import socket
import sys
import threading
import time

import pytest

if sys.platform != "win32":
    pytest.skip("the desktop app is Windows only", allow_module_level=True)

from ultron import ultron_desktop as d


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def test_closed_ports_are_ruled_out_at_once():
    port, t = free_port(), time.time()
    assert not d._port_open(port) and not d._is_hud(port) and not d._is_ultron(port)
    assert time.time() - t < 1


@pytest.mark.parametrize("title, ours", [("Ultron", True), ("Other app", False)])
def test_only_ultrons_page_counts_as_the_hud(title, ours):
    class Page(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            self.send_response(200)
            self.end_headers()
            self.wfile.write(f"<title>{title}</title>".encode())

        def log_message(self, *a):
            pass

    with http.server.HTTPServer(("127.0.0.1", 0), Page) as srv:
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            assert d._port_open(srv.server_port)
            assert d._is_hud(srv.server_port) is ours
        finally:
            srv.shutdown()


@pytest.mark.parametrize("provider, waits", [("nvidia", False), ("", True)])
def test_waits_for_omniroute_only_when_it_is_used(
    provider, waits, tmp_path, monkeypatch
):
    monkeypatch.setenv("ULTRON_PROVIDER", provider)
    monkeypatch.delenv("OMNIROUTE_URL", raising=False)
    monkeypatch.setattr(d, "HOME_DIR", tmp_path)
    monkeypatch.setattr(d, "_port_open", lambda p: p == 8000)  # OmniRoute never comes
    monkeypatch.setattr(d, "_api_port", lambda: 8000)
    monkeypatch.setattr(d, "_is_hud", lambda p: True)
    monkeypatch.setattr(d.subprocess, "Popen", lambda *a, **k: None)
    naps: list[float] = []
    monkeypatch.setattr(d.time, "sleep", naps.append)
    monkeypatch.setattr(d, "_CHILDREN", [])
    d.ensure_services()
    assert bool(naps) is waits
