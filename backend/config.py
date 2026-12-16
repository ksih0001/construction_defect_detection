"""Paths and runtime configuration for the construction-defect backend.

All settings can be overridden with environment variables so the same code can
run on a laptop, in a container, or from a different working directory.

    PCS_MODE      auto | rules | yolo | hybrid       (default: auto)
    PCS_MODEL     path to an Ultralytics .pt file    (default: repository crack model)
    PCS_WEB       path to the static front-end dir   (default: backend/web)
    PCS_DB        path to the SQLite database        (default: backend/data/inspections.db)
    PCS_BIND      address to listen on               (default: 127.0.0.1)
    PCS_PUBLIC_HOST  extra Host names to accept over HTTPS, comma separated
                  (default: SPACE_HOST, set automatically on Hugging Face Spaces)
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO_ROOT = ROOT.parent
WEB = ROOT / "web"
DATA = ROOT / "data"
DATABASE = DATA / "inspections.db"

# Trained crack detector committed in this repository (code/Yolo/...).
REPO_MODEL = REPO_ROOT / "code" / "Yolo" / "yolov8_crack_detection" / "best.pt"


def _configured_path(name, default):
    value = os.environ.get(name, "").strip()
    if not value:
        return default
    path = Path(value).expanduser()
    return path if path.is_absolute() else ROOT / path


def web_dir():
    return _configured_path("PCS_WEB", WEB)


def model_path():
    """Prefer an explicit setting, then a bundled weight, then the repo weight."""
    value = os.environ.get("PCS_MODEL", "").strip()
    if value:
        path = Path(value).expanduser()
        return path if path.is_absolute() else ROOT / path
    # Prefer the three-class YOLO26m-seg weight, then the crack-only seg weight,
    # then the older crack detector.
    for name in ("rc1841_m_spalling.pt", "crack_seg.pt", "best.pt"):
        bundled = ROOT / "models" / name
        if bundled.is_file():
            return bundled
    return REPO_MODEL


def database_path():
    return _configured_path("PCS_DB", DATABASE)


def detect_mode():
    return os.environ.get("PCS_MODE", "auto").strip().lower()


def bind_address():
    return os.environ.get("PCS_BIND", "127.0.0.1").strip() or "127.0.0.1"


def public_hosts():
    """Host names (no port) served over HTTPS by a reverse proxy, e.g. a Space."""
    value = os.environ.get("PCS_PUBLIC_HOST") or os.environ.get("SPACE_HOST") or ""
    return {h.strip().lower() for h in value.split(",") if h.strip()}
