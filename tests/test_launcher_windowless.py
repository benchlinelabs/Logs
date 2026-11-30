"""Pruebas de inicialización sin consola (PyInstaller --windowed / pythonw) y entorno CAD."""

from __future__ import annotations

import os
from pathlib import Path

import uvicorn

from geologs import config as cfg_mod
from geologs.api.server import create_app
from geologs.io.cad_bridge import _clean_external_env, detect_dwg_converters
from geologs.launcher import _DEVNULL_STREAMS, ensure_stdio, resolve_uvicorn_log_config


def test_uvicorn_config_works_without_console(monkeypatch) -> None:
    monkeypatch.setattr("sys.stdout", None)
    monkeypatch.setattr("sys.stderr", None)

    has_console = ensure_stdio()
    assert has_console is False

    log_cfg = resolve_uvicorn_log_config(has_console)
    assert log_cfg is None

    app = create_app()
    cfg = uvicorn.Config(app, host="127.0.0.1", port=0, log_level="warning", log_config=log_cfg)
    srv = uvicorn.Server(cfg)
    assert srv.config.log_config is None
    while _DEVNULL_STREAMS:
        try:
            _DEVNULL_STREAMS.pop().close()
        except Exception:
            pass


def test_writable_dir_falls_back_on_permission_error(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr("sys.frozen", True, raising=False)
    monkeypatch.setattr("sys.executable", str(tmp_path / "Logs.exe"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "locked_localappdata"))

    def fake_writable(p: Path) -> bool:
        return "temp_ok" in str(p) or ".benchline_logs" in str(p)

    monkeypatch.setattr(cfg_mod, "_is_writable_dir", fake_writable)
    chosen = cfg_mod._resolve_writable_dir()
    assert ".benchline_logs" in str(chosen)


def test_clean_external_env_removes_meipass(monkeypatch, tmp_path: Path) -> None:
    mei = str(tmp_path / "_internal")
    monkeypatch.setattr("sys._MEIPASS", mei, raising=False)
    monkeypatch.setenv("PATH", f"{mei}{os.pathsep}C:\\Windows\\System32")
    cleaned = _clean_external_env()
    assert mei not in cleaned["PATH"]
    res = detect_dwg_converters(force_refresh=True, probe_exec=False)
    assert isinstance(res, dict) and "available" in res
