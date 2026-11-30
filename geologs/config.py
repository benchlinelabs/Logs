"""Configuración de rutas para ejecución en desarrollo y binario empaquetado (PyInstaller)."""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

APP_NAME = "Logs"
APP_SUBTITLE = "Perforaciones · SPT/RQD · Litología & Secciones CAD"


def _is_writable_dir(path: Path) -> bool:
    try:
        path.mkdir(parents=True, exist_ok=True)
        probe = path / ".write_test"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        return True
    except OSError:
        return False


def _resolve_root() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def _resolve_writable_dir() -> Path:
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        is_installed = (exe_dir / "unins000.exe").exists() or (exe_dir / ".installed").exists()
        candidates: list[Path] = []
        if not is_installed:
            candidates.append(exe_dir / "data")
        local = os.environ.get("LOCALAPPDATA")
        if local:
            candidates.append(Path(local) / "Benchline" / "Logs")
        candidates.append(Path.home() / ".benchline_logs")
        candidates.append(Path(tempfile.gettempdir()) / "benchline_logs")
        for cand in candidates:
            if _is_writable_dir(cand):
                return cand
    base = Path(__file__).resolve().parent.parent / "data"
    if _is_writable_dir(base):
        return base
    fallback = Path(tempfile.gettempdir()) / "benchline_logs"
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


BUNDLE_ROOT = _resolve_root()
PKG_DIR = Path(__file__).resolve().parent
STATIC_DIR = BUNDLE_ROOT / "geologs" / "static" if (BUNDLE_ROOT / "geologs" / "static").exists() else PKG_DIR / "static"
DATA_DIR = _resolve_writable_dir()
DEFAULT_DB_PATH = DATA_DIR / "logs.db"
