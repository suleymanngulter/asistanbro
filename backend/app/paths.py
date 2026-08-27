"""Backend filesystem roots (outside the ``app`` package)."""

from __future__ import annotations

from pathlib import Path

# backend/app/paths.py → parents[1] == backend/
BACKEND_ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = BACKEND_ROOT / "data"
DEFAULT_CONFIG_PATH = Path(__file__).resolve().parent / "config" / "default.json"
