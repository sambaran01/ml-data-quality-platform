from pathlib import Path

import pytest
from app.adapters.local_storage import LocalStorage


def test_local_storage_round_trips_and_deletes_object(tmp_path: Path) -> None:
    storage = LocalStorage(tmp_path / "objects")

    assert storage.put("datasets/abc/data.csv", b"id,value\n1,2\n") == "datasets/abc/data.csv"
    assert storage.get("datasets/abc/data.csv") == b"id,value\n1,2\n"
    assert storage.delete("datasets/abc/data.csv")
    assert not storage.delete("datasets/abc/data.csv")


@pytest.mark.parametrize("key", ["../secret", "/absolute", "datasets/../../secret", "a\\b", ""])
def test_local_storage_rejects_unsafe_keys(tmp_path: Path, key: str) -> None:
    storage = LocalStorage(tmp_path / "objects")

    with pytest.raises(ValueError):
        storage.put(key, b"secret")
