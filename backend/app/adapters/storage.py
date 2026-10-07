"""Storage boundary used by dataset services instead of filesystem paths."""

from typing import Protocol


class ObjectStorage(Protocol):
    """Store opaque object bytes behind a replaceable infrastructure boundary."""

    def put(self, key: str, content: bytes) -> str:
        """Persist bytes at a logical key and return the canonical key."""

    def get(self, key: str) -> bytes:
        """Return bytes for a logical key or raise FileNotFoundError."""

    def delete(self, key: str) -> bool:
        """Delete a key, returning false when it does not exist."""
