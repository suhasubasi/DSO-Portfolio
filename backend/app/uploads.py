"""Save uploaded originals immutably (read-only once written) in local storage."""
from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import BinaryIO

from dso_contracts.models import ErrorCode

from . import db, settings, storage
from .errors import ApiError

KIND_BY_EXT = {".mp4": "video", ".pdf": "document", ".pptx": "document"}
_BAD_CHARS = re.compile(r"[\x00-\x1f\x7f?#%\"<>|*:;/\\]")
_WIN_RESERVED = frozenset({
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
})
_MAX_FILENAME_LEN = 180


def safe_filename(name: str | None) -> str:
    base = Path((name or "").replace("\\", "/")).name.strip()
    if (
        not base
        or base.startswith(".")
        or base.endswith(".part")
        or len(base) > _MAX_FILENAME_LEN
        or _BAD_CHARS.search(base)
        or Path(base).stem.upper() in _WIN_RESERVED
    ):
        raise ApiError(ErrorCode.validation_error, "The uploaded file needs a valid file name.", {"filename": name})
    if base.lower().endswith((".slides.pptx", ".slides.pdf", ".transcript.txt")):
        raise ApiError(
            ErrorCode.validation_error,
            "Generated DSO export files (.slides.pptx, .slides.pdf, .transcript.txt) cannot be re-uploaded as source originals.",
            {"filename": base},
        )
    return base


def kind_for(filename: str) -> str:
    kind = KIND_BY_EXT.get(Path(filename).suffix.lower())
    if kind is None:
        raise ApiError(
            ErrorCode.unsupported_file_type,
            "Only .mp4 videos and .pdf / .pptx documents are supported.",
            {"filename": filename},
        )
    return kind


def validate_magic_bytes(filename: str, head: bytes) -> None:
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        ok = head.startswith(b"%PDF-")
    elif ext == ".pptx":
        ok = head.startswith(b"PK\x03\x04")
    elif ext == ".mp4":
        ok = len(head) >= 12 and head[4:8] == b"ftyp"
    else:
        ok = False
    if not ok:
        raise ApiError(
            ErrorCode.unsupported_file_type,
            f"File content does not match the {ext} file type.",
            {"filename": filename},
        )


def save_original(src: BinaryIO, filename: str | None, source_system: str, owner: str) -> str:
    """Validate and save one original immutably, and insert its metadata into SQLite."""
    clean_name = safe_filename(filename)
    kind = kind_for(clean_name)
    clean_owner = (owner or "").strip()
    if not clean_owner:
        raise ApiError(ErrorCode.validation_error, "Owner must not be empty.", {"field": "owner"})

    backend = storage.get_storage()
    with db.read() as conn:
        while True:
            asset_id = "a_" + uuid.uuid4().hex[:12]
            candidate_key = f"originals/{asset_id}/{clean_name}"
            if (
                not conn.execute("SELECT 1 FROM assets WHERE id = ?", (asset_id,)).fetchone()
                and not backend.exists_original(candidate_key)
                and not (settings.originals_dir() / asset_id).exists()
            ):
                break

    stored = backend.put_original(
        asset_id,
        clean_name,
        src,
        validator=lambda head: validate_magic_bytes(clean_name, head),
        max_bytes=settings.MAX_UPLOAD_BYTES,
    )
    now = db.utc_now()
    with db.write() as conn:
        conn.execute(
            "INSERT INTO assets (id, filename, kind, bytes, sha256, source_system, source_simulated, owner, status, "
            "original_path, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (asset_id, clean_name, kind, stored.bytes, stored.sha256, source_system, 1,
             clean_owner, "uploaded", stored.storage_key, now),
        )
    return asset_id
