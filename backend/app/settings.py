"""Paths, limits, and Whisper runtime settings."""
from __future__ import annotations

import json
import logging
import os
import subprocess
import threading
from pathlib import Path

from dso_contracts import (
    WHISPER_DEVICES,
    WHISPER_MODEL_LABELS,
    WHISPER_MODEL_REPOS,
    load_thresholds,
    write_json_atomic,
)
from dso_contracts.models import (
    ErrorCode,
    Settings,
    SettingsUpdate,
    WhisperDevice,
    WhisperModelInfo,
    WhisperModelName,
)

from .errors import ApiError

log = logging.getLogger("dso.settings")

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTRACTS_DIR = REPO_ROOT / "contracts"

DATA_DIR = Path(os.environ.get("DSO_DATA_DIR", REPO_ROOT / "data")).resolve()
STATE_DIR = Path(os.environ.get("DSO_STATE_DIR", DATA_DIR)).resolve()
ORIGINALS_DIR = DATA_DIR / "originals"
DERIVED_DIR = DATA_DIR / "derived"
DB_PATH = Path(os.environ.get("DSO_DB_PATH", STATE_DIR / "dso.sqlite"))

_INITIAL_DATA_DIR = DATA_DIR
_INITIAL_ORIGINALS_DIR = ORIGINALS_DIR
_INITIAL_DERIVED_DIR = DERIVED_DIR

SCHEMA_SQL = CONTRACTS_DIR / "schema.sql"
THRESHOLDS = CONTRACTS_DIR / "thresholds.json"

MAX_UPLOAD_BYTES = int(os.environ.get("DSO_MAX_UPLOAD_BYTES", str(4 * 1024**3)))
MAX_CONCURRENT_JOBS = max(1, int(os.environ.get("DSO_MAX_CONCURRENT_JOBS", "2")))


def _default_pipeline_python() -> str:
    win = REPO_ROOT / "pipeline" / ".venv" / "Scripts" / "python.exe"
    unix = REPO_ROOT / "pipeline" / ".venv" / "bin" / "python"
    return str(win if win.exists() else unix)


PIPELINE_PYTHON = os.environ.get("DSO_PIPELINE_PYTHON", _default_pipeline_python())
PIPELINE_CWD = Path(os.environ.get("DSO_PIPELINE_CWD", REPO_ROOT / "pipeline"))
PIPELINE_TIMEOUT_S = float(os.environ.get("DSO_PIPELINE_TIMEOUT_S", 4 * 3600))
STATIC_DIR = Path(os.environ["DSO_STATIC_DIR"]).resolve() if os.environ.get("DSO_STATIC_DIR") else None
CORS_ORIGINS = [
    origin.strip()
    for origin in os.environ.get("DSO_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if origin.strip()
]
API_VERSION = "2.0.0"

ENV_MODEL, ENV_DEVICE = "DSO_WHISPER_MODEL", "DSO_WHISPER_DEVICE"
_SETTINGS_LOCK = threading.Lock()
_gpu_cache: list[bool | None] = []


def data_dir() -> Path:
    return DATA_DIR


def state_dir() -> Path:
    return Path(DB_PATH).parent


def originals_dir() -> Path:
    return ORIGINALS_DIR if ORIGINALS_DIR != _INITIAL_ORIGINALS_DIR else DATA_DIR / "originals"


def derived_dir() -> Path:
    return DERIVED_DIR if DERIVED_DIR != _INITIAL_DERIVED_DIR else DATA_DIR / "derived"


def settings_path() -> Path:
    return Path(os.environ.get("DSO_SETTINGS_PATH", state_dir() / "settings.json"))


def _defaults() -> tuple[str, str]:
    try:
        video = load_thresholds(THRESHOLDS).get("video", {})
    except (OSError, ValueError):
        video = {}
    model = video.get("whisper_model", "small")
    device = video.get("whisper_device", "cpu")
    return (
        model if model in WHISPER_MODEL_REPOS else "small",
        device if device in WHISPER_DEVICES else "cpu",
    )


def load_whisper_settings() -> tuple[str, str]:
    model, device = _defaults()
    try:
        raw = json.loads(settings_path().read_text(encoding="utf-8"))
        saved = SettingsUpdate.model_validate({
            "whisper_model": raw.get("whisper_model"),
            "whisper_device": raw.get("whisper_device"),
        })
        return saved.whisper_model.value, saved.whisper_device.value
    except FileNotFoundError:
        return model, device
    except Exception as exc:  # noqa: BLE001
        log.warning("ignoring invalid %s: %s", settings_path(), exc)
        return model, device


def _cache_dirs() -> list[Path]:
    dirs = [Path(os.environ[v]) for v in ("DSO_WHISPER_MODEL_DIR", "HF_HUB_CACHE", "HUGGINGFACE_HUB_CACHE") if os.environ.get(v)]
    if os.environ.get("HF_HOME"):
        dirs.append(Path(os.environ["HF_HOME"]) / "hub")
    dirs.append(Path.home() / ".cache" / "huggingface" / "hub")
    return dirs


def is_installed(name: str) -> bool:
    folder = "models--" + WHISPER_MODEL_REPOS[name].replace("/", "--")
    for d in _cache_dirs():
        snaps = d / folder / "snapshots"
        if snaps.is_dir() and any((s / "model.bin").is_file() for s in snaps.iterdir()):
            return True
    return False


def _probe_gpu() -> bool | None:
    if not Path(PIPELINE_PYTHON).exists():
        return None
    try:
        r = subprocess.run(
            [PIPELINE_PYTHON, "-m", "dso_pipeline", "gpu-check"],
            cwd=PIPELINE_CWD if PIPELINE_CWD.exists() else None,
            capture_output=True,
            text=True,
            timeout=60,
        )
        if r.returncode != 0:
            return None
        lines = [ln for ln in r.stdout.strip().splitlines() if ln.strip()]
        if not lines:
            return None
        res = json.loads(lines[-1])
        return bool(res.get("cuda_available") or res.get("device_count", 0) > 0)
    except Exception:  # noqa: BLE001
        return None


def gpu_available() -> bool | None:
    with _SETTINGS_LOCK:
        if _gpu_cache:
            return _gpu_cache[0]
    probed = _probe_gpu()
    with _SETTINGS_LOCK:
        if not _gpu_cache:
            _gpu_cache.append(probed)
        return _gpu_cache[0]


def current_settings() -> Settings:
    model, device = load_whisper_settings()
    overrides = [v for v in (ENV_MODEL, ENV_DEVICE) if os.environ.get(v)]
    return Settings(
        whisper_model=WhisperModelName(model),
        whisper_device=WhisperDevice(device),
        effective_model=os.environ.get(ENV_MODEL) or model,
        effective_device=(os.environ.get(ENV_DEVICE) or device).strip().lower(),
        env_overrides=overrides,
        models=[
            WhisperModelInfo(name=WhisperModelName(n), label=WHISPER_MODEL_LABELS[n], installed=is_installed(n))
            for n in WHISPER_MODEL_REPOS
        ],
        gpu_available=gpu_available(),
    )


def save_settings(update: SettingsUpdate) -> Settings:
    model, device = update.whisper_model.value, update.whisper_device.value
    if device == "cuda" and gpu_available() is False:
        raise ApiError(
            ErrorCode.validation_error,
            "No usable NVIDIA GPU was found, so 'cuda' cannot be chosen. Pick Auto or CPU.",
            {"whisper_device": device},
        )
    with _SETTINGS_LOCK:
        write_json_atomic(settings_path(), {"whisper_model": model, "whisper_device": device})
    return current_settings()


def pipeline_env(env: dict[str, str]) -> dict[str, str]:
    model, device = load_whisper_settings()
    env.setdefault(ENV_MODEL, model)
    env.setdefault(ENV_DEVICE, device)
    return env
