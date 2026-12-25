"""Runtime directories shared by backend services."""

import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def data_dir() -> Path:
    return Path(os.environ.get("CAUSALPIN_DATA_DIR", PROJECT_ROOT / ".runtime_data")).resolve()


def key_dir() -> Path:
    return Path(os.environ.get("CAUSALPIN_KEY_DIR", PROJECT_ROOT / ".local_keys")).resolve()
