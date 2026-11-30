"""Lanzador nativo de escritorio (pywebview) y servidor local FastAPI para Logs."""

from __future__ import annotations

import socket
import sys
import threading
import time
import urllib.request

import uvicorn

from geologs import __version__
from geologs.api.server import create_app


def _find_free_port(preferred: int = 8768) -> int:
    for p in [preferred, 0]:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", p))
                return int(s.getsockname()[1])
            except OSError:
                continue
    return 8768


def main() -> None:
    port = _find_free_port()
    app = create_app()
    cfg = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(cfg)
    t = threading.Thread(target=server.run, daemon=True)
    t.start()

    url = f"http://127.0.0.1:{port}/"
    for _ in range(50):
        try:
            with urllib.request.urlopen(url + "api/health", timeout=1.0) as resp:
                if resp.status == 200:
                    break
        except Exception:
            time.sleep(0.15)

    if "--no-window" in sys.argv:
        try:
            while t.is_alive():
                time.sleep(0.5)
        except KeyboardInterrupt:
            server.should_exit = True
        return

    try:
        import webview

        webview.create_window(
            f"Logs v{__version__} — Exploración, Perforaciones y Secciones CAD",
            url,
            width=1420,
            height=880,
            min_size=(1100, 700),
        )
        webview.start()
    finally:
        server.should_exit = True


if __name__ == "__main__":
    main()
