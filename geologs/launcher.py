"""Lanzador nativo de escritorio (pywebview) y servidor local FastAPI para Logs."""

from __future__ import annotations

import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from typing import Any

import uvicorn

from geologs import __version__
from geologs.api.server import create_app
from geologs.config import STATIC_DIR

_DEVNULL_STREAMS: list[Any] = []


def ensure_stdio() -> bool:
    """Garantiza streams válidos cuando Windows lanza sin consola; retorna True si había consola."""
    has_console = sys.stdout is not None and sys.stderr is not None
    if sys.stdout is None:
        s_out = open(os.devnull, "w", encoding="utf-8")
        _DEVNULL_STREAMS.append(s_out)
        sys.stdout = s_out
    if sys.stderr is None:
        s_err = open(os.devnull, "w", encoding="utf-8")
        _DEVNULL_STREAMS.append(s_err)
        sys.stderr = s_err
    return has_console


def resolve_uvicorn_log_config(has_console: bool | None = None) -> dict[str, Any] | None:
    """Devuelve log_config seguro: None en modo sin consola para evitar isatty() sobre NoneType."""
    if has_console is None:
        has_console = sys.stdout is not None and sys.stderr is not None
    if not has_console:
        return None
    if not hasattr(sys.stderr, "isatty"):
        return None
    return uvicorn.config.LOGGING_CONFIG


def _find_free_port(preferred: int = 8768) -> int:
    for p in [preferred, 0]:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", p))
                return int(s.getsockname()[1])
            except OSError:
                continue
    return 8768


def _find_chromium_app_binary() -> str | None:
    candidates = [
        shutil.which("msedge"),
        shutil.which("chrome"),
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    ]
    for c in candidates:
        if c and os.path.exists(c):
            return c
    return None


def _wait_health(url: str, timeout_s: float = 15.0) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(url + "api/health", timeout=1.0) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.15)


def _open_browser_app(url: str) -> None:
    _wait_health(url)
    if sys.platform == "darwin":
        for app_name in ("Google Chrome", "Microsoft Edge", "Safari"):
            try:
                args = ["open", "-a", app_name, "--args", f"--app={url}"] if app_name != "Safari" else ["open", url]
                if subprocess.run(["open", "-Ra", app_name], capture_output=True).returncode == 0:
                    subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return
            except OSError:
                pass
        webbrowser.open(url)
        return
    if sys.platform.startswith("linux"):
        for c in (shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser"), shutil.which("microsoft-edge")):
            if c:
                try:
                    subprocess.Popen([c, f"--app={url}", "--window-size=1420,880"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                    return
                except OSError:
                    pass
        if shutil.which("xdg-open"):
            subprocess.Popen(["xdg-open", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return
        webbrowser.open(url)
        return
    browser_bin = _find_chromium_app_binary()
    if browser_bin:
        try:
            subprocess.Popen(
                [browser_bin, f"--app={url}", "--window-size=1420,880"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return
        except OSError:
            pass
    webbrowser.open(url)


def main() -> None:
    has_console = ensure_stdio()
    log_cfg = resolve_uvicorn_log_config(has_console)

    port = _find_free_port()
    app = create_app()
    cfg = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", log_config=log_cfg)
    server = uvicorn.Server(cfg)
    t = threading.Thread(target=server.run, daemon=True)
    t.start()

    url = f"http://127.0.0.1:{port}/"
    _wait_health(url)

    if "--no-window" in sys.argv:
        try:
            while t.is_alive():
                time.sleep(0.5)
        except KeyboardInterrupt:
            server.should_exit = True
        return

    use_browser_mode = "--browser" in sys.argv
    if not use_browser_mode:
        try:
            import webview

            webview.settings["ALLOW_DOWNLOADS"] = True
            icon_path = STATIC_DIR / "assets" / "logs_app.ico"
            win = webview.create_window(
                f"Logs v{__version__} — Exploración, Perforaciones y Secciones CAD",
                url,
                width=1420,
                height=880,
                min_size=(1100, 700),
            )

            def _on_closed() -> None:
                server.should_exit = True

            win.events.closed += _on_closed
            start_kwargs: dict[str, Any] = {}
            if sys.platform == "win32" and icon_path.exists():
                start_kwargs["icon"] = str(icon_path)
            webview.start(**start_kwargs)
            server.should_exit = True
            t.join(timeout=3.0)
            return
        except Exception:
            server.should_exit = True
            t.join(timeout=2.0)

    # Respaldo automático en navegador de escritorio si WebView2 no estuviera disponible
    cfg_fb = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning", log_config=log_cfg)
    srv_fb = uvicorn.Server(cfg_fb)
    threading.Thread(target=_open_browser_app, args=(url,), daemon=True).start()
    srv_fb.run()


if __name__ == "__main__":
    main()
