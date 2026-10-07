"""Filesystem-backed ObjectStorage for local development and tests."""

import os
from pathlib import Path
from uuid import uuid4

from app.adapters.storage import ObjectStorage


class LocalStorage:
    """Store objects below one configured root without exposing paths to callers."""

    def __init__(self, root: Path | str = "local_data/objects") -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        if not key or "\\" in key or "\0" in key:
            raise ValueError("Object key must be a non-empty POSIX relative path")
        relative = Path(*key.split("/"))
        if relative.is_absolute() or any(part in {"", ".", ".."} for part in key.split("/")):
            raise ValueError("Object key must not escape the storage root")
        path = (self.root / relative).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("Object key must not escape the storage root")
        return path

    def put(self, key: str, content: bytes) -> str:
        """Atomically write opaque bytes so interrupted uploads are not visible."""
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
        try:
            temporary.write_bytes(content)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
        return key

    def get(self, key: str) -> bytes:
        """Read object bytes through the storage contract."""
        return self._path(key).read_bytes()

    def delete(self, key: str) -> bool:
        """Remove one object without deleting its parent dataset directory."""
        path = self._path(key)
        try:
            path.unlink()
            return True
        except FileNotFoundError:
            return False


def local_storage_from_environment() -> ObjectStorage:
    """Build local storage from the optional OBJECT_STORAGE_PATH setting."""
    return LocalStorage(os.getenv("OBJECT_STORAGE_PATH", "local_data/objects"))


def storage_from_environment() -> ObjectStorage:
    """Select local or S3 storage using OBJECT_STORAGE_BACKEND."""
    backend = os.getenv("OBJECT_STORAGE_BACKEND", "local").lower()
    if backend == "local":
        return local_storage_from_environment()
    if backend == "s3":
        from app.adapters.s3_storage import s3_storage_from_environment

        return s3_storage_from_environment()
    raise ValueError(f"Unsupported OBJECT_STORAGE_BACKEND: {backend}")
