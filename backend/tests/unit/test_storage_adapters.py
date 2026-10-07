from io import BytesIO
from pathlib import Path

import pytest
from app.adapters.local_storage import LocalStorage, storage_from_environment
from app.adapters.s3_storage import S3Storage


class MissingObjectError(Exception):
    response = {"Error": {"Code": "NoSuchKey"}, "ResponseMetadata": {"HTTPStatusCode": 404}}


class FakeS3:
    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], bytes] = {}

    def put_object(self, *, Bucket: str, Key: str, Body: bytes) -> None:
        self.objects[(Bucket, Key)] = Body

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, BytesIO]:
        try:
            return {"Body": BytesIO(self.objects[(Bucket, Key)])}
        except KeyError as error:
            raise MissingObjectError from error

    def head_object(self, *, Bucket: str, Key: str) -> None:
        if (Bucket, Key) not in self.objects:
            raise MissingObjectError

    def delete_object(self, *, Bucket: str, Key: str) -> None:
        self.objects.pop((Bucket, Key), None)


@pytest.fixture(params=["local", "s3"])
def storage(request: pytest.FixtureRequest, tmp_path: Path):
    if request.param == "local":
        return LocalStorage(tmp_path / "objects")
    return S3Storage("test-bucket", FakeS3())


def test_storage_interface_round_trips_and_deletes(storage: LocalStorage | S3Storage) -> None:
    key = "datasets/abc/data.csv"
    content = b"id,value\n1,2\n"

    assert storage.put(key, content) == key
    assert storage.get(key) == content
    assert storage.delete(key)
    assert not storage.delete(key)
    with pytest.raises(FileNotFoundError):
        storage.get(key)


@pytest.mark.parametrize("key", ["../secret", "/absolute", "datasets/../../secret", "a\\b", ""])
def test_s3_storage_rejects_unsafe_keys(key: str) -> None:
    storage = S3Storage("test-bucket", FakeS3())

    with pytest.raises(ValueError):
        storage.put(key, b"secret")


def test_storage_environment_defaults_to_local(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("OBJECT_STORAGE_BACKEND", raising=False)
    monkeypatch.setenv("OBJECT_STORAGE_PATH", str(tmp_path / "objects"))

    assert isinstance(storage_from_environment(), LocalStorage)


def test_storage_environment_rejects_unknown_backend(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OBJECT_STORAGE_BACKEND", "remote")

    with pytest.raises(ValueError, match="Unsupported OBJECT_STORAGE_BACKEND"):
        storage_from_environment()
