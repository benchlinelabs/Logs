"""Configuración de rutas para ejecución en desarrollo y binario empaquetado (PyInstaller)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "Logs"
APP_SUBTITLE = "Perforaciones · SPT/RQD · Litología & Secciones CAD"


def _resolve_root() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def _resolve_writable_dir() -> Path:
    if getattr(sys, "frozen", False):
        local = os.environ.get("LOCALAPPDATA")
        base = Path(local) / "Benchline" / "Logs" if local else Path.home() / ".benchline_logs"
        base.mkdir(parents=True, exist_ok=True)
        return base
    base = Path(__file__).resolve().parent.parent / "data"
    base.mkdir(parents=True, exist_ok=True)
    return base


BUNDLE_ROOT = _resolve_root()
PKG_DIR = Path(__file__).resolve().parent
STATIC_DIR = BUNDLE_ROOT / "geologs" / "static" if (BUNDLE_ROOT / "geologs" / "static").exists() else PKG_DIR / "static"
DATA_DIR = _resolve_writable_dir()
DEFAULT_DB_PATH = DATA_DIR / "logs.db"
