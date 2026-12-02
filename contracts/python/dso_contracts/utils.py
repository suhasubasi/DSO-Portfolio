"""Shared stdlib-only helpers for backend and pipeline streams."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
import time
import unicodedata
from pathlib import Path
from typing import Any

DEFAULT_THRESHOLDS_PATH = Path(__file__).resolve().parents[2] / "thresholds.json"

_WS = re.compile(r"\s+")
SAFE_DERIVED_REL_PATH_RE = re.compile(r"^(?:(?:frames|pages|audio)/[A-Za-z0-9][A-Za-z0-9._-]*|transcript\.json)$")

WHISPER_MODEL_REPOS: dict[str, str] = {
    "small": "Systran/faster-whisper-small",
    "large-v3-turbo": "mobiuslabsgmbh/faster-whisper-large-v3-turbo",
    "large-v3": "Systran/faster-whisper-large-v3",
}
WHISPER_MODEL_LABELS: dict[str, str] = {
    "small": "Fast (CPU / GPU)",
    "large-v3-turbo": "Balanced (GPU)",
    "large-v3": "Most accurate (GPU)",
}
WHISPER_MODELS: tuple[str, ...] = tuple(WHISPER_MODEL_REPOS.keys())
WHISPER_DEVICES: tuple[str, ...] = ("cpu", "cuda", "auto")


def normalise_text(text: str) -> str:
    """NFKC -> lowercase -> collapse whitespace -> strip."""
    return _WS.sub(" ", unicodedata.normalize("NFKC", text).lower()).strip()


def text_sha256(text: str) -> str:
    return hashlib.sha256(normalise_text(text).encode("utf-8")).hexdigest()


def phash_distance(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


def is_safe_rel_path(rel_path: str) -> bool:
    """Return True if *rel_path* is a safe relative derived file path without traversal."""
    if not isinstance(rel_path, str) or not rel_path or "\x00" in rel_path or "\\" in rel_path:
        return False
    return bool(SAFE_DERIVED_REL_PATH_RE.fullmatch(rel_path))


def load_thresholds(path: Path | None = None) -> dict[str, Any]:
    """Load contracts/thresholds.json, honoring env DSO_THRESHOLDS when set."""
    resolved = Path(os.environ.get("DSO_THRESHOLDS") or path or DEFAULT_THRESHOLDS_PATH)
    with open(resolved, "r", encoding="utf-8") as f:
        return json.load(f)


def write_json_atomic(path: Path, data: Any) -> None:
    """Write JSON via a unique temporary file in the target directory, then atomic replace."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent))
    tmp = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        last_err: Exception | None = None
        for attempt in range(12):
            try:
                os.replace(tmp, target)
                return
            except PermissionError as exc:
                last_err = exc
                time.sleep(0.05 * (attempt + 1))
        assert last_err is not None
        raise last_err
    finally:
        if tmp.exists():
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass
