"""Local file storage for immutable originals and atomically published derived artifacts."""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import stat
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path, PureWindowsPath
from typing import BinaryIO, Callable

from dso_contracts import is_safe_rel_path
from dso_contracts.models import ErrorCode
from fastapi.responses import FileResponse, Response

from . import settings
from .errors import ApiError, not_found

CHUNK = 1024 * 1024
ASSET_ID_RE = re.compile(r"^a_[A-Za-z0-9]+$")
SERVABLE_DERIVED_RE = re.compile(
    r"^(?:(?:frames|pages)/[A-Za-z0-9][A-Za-z0-9._-]*\.(?:webp|png|jpg)|(?:manifest|transcript)\.json)$"
)


@dataclass(frozen=True)
class StoredObject:
    storage_key: str
    bytes: int
    sha256: str


@dataclass(frozen=True)
class PublishHandle:
    asset_id: str
    job_id: str
    final_dir: Path
    backup_dir: Path | None


def inside_no_symlink(base: Path, candidate: Path) -> bool:
    """True when *candidate* resolves inside *base* without traversing symlinks."""
    try:
        base_resolved = base.resolve()
        cand_resolved = candidate.resolve()
        cand_resolved.relative_to(base_resolved)
    except ValueError:
        return False
    cur = candidate
    while True:
        if cur.is_symlink():
            return False
        if cur == base or cur == cur.parent:
            break
        cur = cur.parent
    return not base.is_symlink()


def _rename_with_retry(src: Path, dst: Path, tries: int = 40) -> None:
    last: Exception | None = None
    for i in range(tries):
        try:
            os.replace(src, dst)
            return
        except PermissionError as exc:
            last = exc
            time.sleep(min(0.05 * (i + 1), 0.5))
    assert last is not None
    raise last


def _rmtree_quiet(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path, ignore_errors=True)


class LocalStorage:
    """Originals have NO delete or overwrite methods."""

    def staging_root(self) -> Path:
        return settings.derived_dir() / ".staging"

    def trash_root(self) -> Path:
        return settings.derived_dir() / ".trash"

    def _resolve_original(self, storage_key: str) -> Path | None:
        if not storage_key or "\x00" in storage_key or "\\" in storage_key:
            return None
        if Path(storage_key).is_absolute() or PureWindowsPath(storage_key).drive or storage_key.startswith("/"):
            return None
        if not storage_key.startswith("originals/"):
            return None
        orig_root = settings.originals_dir()
        target = orig_root / storage_key[len("originals/"):]
        return target if inside_no_symlink(orig_root, target) else None

    def put_original(
        self,
        asset_id: str,
        filename: str,
        stream: BinaryIO,
        *,
        validator: Callable[[bytes], None] | None = None,
        max_bytes: int | None = None,
    ) -> StoredObject:
        folder = settings.originals_dir() / asset_id
        folder.mkdir(parents=True, exist_ok=False)
        target = folder / filename
        part = folder / f"{filename}.part"
        hasher = hashlib.sha256()
        size = 0
        validated = False
        head_buf = bytearray()
        try:
            with open(part, "xb") as out:
                while chunk := stream.read(CHUNK):
                    size += len(chunk)
                    if max_bytes is not None and size > max_bytes:
                        raise ApiError(
                            ErrorCode.validation_error,
                            f"Uploaded file exceeds the maximum allowed size ({max_bytes} bytes).",
                            {"max_bytes": max_bytes},
                            status=413,
                        )
                    if not validated:
                        head_buf.extend(chunk[: max(0, 64 - len(head_buf))])
                        if len(head_buf) >= 16:
                            if validator:
                                validator(bytes(head_buf))
                            validated = True
                    hasher.update(chunk)
                    out.write(chunk)
            if not validated and validator:
                validator(bytes(head_buf))
            os.replace(part, target)
            os.chmod(target, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
        except BaseException:
            try:
                part.unlink(missing_ok=True)
            except OSError:
                pass
            if not target.exists():
                _rmtree_quiet(folder)
            raise
        return StoredObject(storage_key=f"originals/{asset_id}/{filename}", bytes=size, sha256=hasher.hexdigest())

    def exists_original(self, storage_key: str) -> bool:
        target = self._resolve_original(storage_key)
        return bool(target and target.is_file())

    @contextmanager
    def stage_original(self, storage_key: str):
        target = self._resolve_original(storage_key)
        if target is None or not target.is_file():
            raise FileNotFoundError(storage_key)
        yield target

    def serve_original(self, storage_key: str, filename: str, kind: str) -> Response:
        target = self._resolve_original(storage_key)
        if target is None or not target.is_file():
            raise not_found("The original file is not on this machine.")
        disposition = "inline" if kind == "video" else "attachment"
        return FileResponse(
            target,
            filename=filename,
            content_disposition_type=disposition,
            headers={"X-Content-Type-Options": "nosniff"},
        )

    def publish_derived(self, asset_id: str, job_id: str, local_stage_dir: Path) -> PublishHandle:
        final = settings.derived_dir() / asset_id
        backup: Path | None = None
        if final.exists():
            self.trash_root().mkdir(parents=True, exist_ok=True)
            backup = self.trash_root() / f"{asset_id}-{job_id}"
            _rename_with_retry(final, backup)
        try:
            _rename_with_retry(local_stage_dir, final)
        except Exception:
            if backup is not None and backup.exists() and not final.exists():
                _rename_with_retry(backup, final)
            raise
        return PublishHandle(asset_id=asset_id, job_id=job_id, final_dir=final, backup_dir=backup)

    def commit_derived(self, handle: PublishHandle) -> None:
        if handle.backup_dir is not None:
            _rmtree_quiet(handle.backup_dir)

    def rollback_derived(self, handle: PublishHandle) -> None:
        final = handle.final_dir
        self.trash_root().mkdir(parents=True, exist_ok=True)
        failed = self.trash_root() / f"{handle.asset_id}-{handle.job_id}-failed"
        if handle.backup_dir is None:
            if final.exists():
                try:
                    _rename_with_retry(final, failed)
                    _rmtree_quiet(failed)
                except OSError:
                    _rmtree_quiet(final)
            return
        if final.exists():
            _rename_with_retry(final, failed)
        _rename_with_retry(handle.backup_dir, final)
        _rmtree_quiet(failed)

    def _resolve_derived(self, asset_id: str, rel_path: str) -> Path | None:
        if not ASSET_ID_RE.fullmatch(asset_id):
            return None
        if rel_path != "manifest.json" and not is_safe_rel_path(rel_path):
            return None
        base = settings.derived_dir() / asset_id
        target = base / rel_path
        return target if inside_no_symlink(base, target) else None

    def read_derived_bytes(self, asset_id: str, rel_path: str) -> bytes:
        target = self._resolve_derived(asset_id, rel_path)
        if target is None or not target.is_file():
            raise FileNotFoundError(f"{asset_id}/{rel_path}")
        return target.read_bytes()

    def exists_derived(self, asset_id: str, rel_path: str) -> bool:
        target = self._resolve_derived(asset_id, rel_path)
        return bool(target and target.is_file())

    def serve_derived(self, asset_id: str, rel_path: str) -> Response:
        if not ASSET_ID_RE.fullmatch(asset_id) or not SERVABLE_DERIVED_RE.fullmatch(rel_path):
            raise not_found(f"Derived file {asset_id}/{rel_path} was not found.")
        target = self._resolve_derived(asset_id, rel_path)
        if target is None or not target.is_file():
            raise not_found(f"Derived file {asset_id}/{rel_path} was not found.")
        return FileResponse(target, content_disposition_type="inline", headers={"X-Content-Type-Options": "nosniff"})


def get_storage() -> LocalStorage:
    return LocalStorage()
