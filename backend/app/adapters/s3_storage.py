"""AWS S3 implementation of the logical ObjectStorage boundary."""

import os
from collections.abc import Mapping
from typing import Any

from app.adapters.storage import ObjectStorage


def _validate_key(key: str) -> None:
    """Apply the same logical-key rules locally and in S3."""
    if not key or "\\" in key or "\0" in key:
        raise ValueError("Object key must be a non-empty POSIX relative path")
    if any(part in {"", ".", ".."} for part in key.split("/")) or key.startswith("/"):
        raise ValueError("Object key must not escape the storage root")


def _is_missing_object(error: Exception) -> bool:
    """Recognize S3 not-found responses without importing botocore eagerly."""
    response = getattr(error, "response", None)
    if not isinstance(response, Mapping):
        return False
    details = response.get("Error", {})
    metadata = response.get("ResponseMetadata", {})
    return (
        details.get("Code") in {"NoSuchKey", "NotFound", "404"}
        or metadata.get("HTTPStatusCode") == 404
    )


class S3Storage:
    """Store opaque bytes in one bucket, using the AWS SDK credential chain."""

    def __init__(self, bucket: str, client: Any) -> None:
        if not bucket:
            raise ValueError("S3 bucket name is required")
        self.bucket = bucket
        self.client = client

    def put(self, key: str, content: bytes) -> str:
        """Write bytes to the configured bucket and return the logical key."""
        _validate_key(key)
        self.client.put_object(Bucket=self.bucket, Key=key, Body=content)
        return key

    def get(self, key: str) -> bytes:
        """Fetch bytes, translating an absent S3 object to FileNotFoundError."""
        _validate_key(key)
        try:
            return self.client.get_object(Bucket=self.bucket, Key=key)["Body"].read()
        except Exception as error:
            if _is_missing_object(error):
                raise FileNotFoundError(key) from error
            raise

    def delete(self, key: str) -> bool:
        """Delete an object, returning false when it was already absent."""
        _validate_key(key)
        try:
            self.client.head_object(Bucket=self.bucket, Key=key)
        except Exception as error:
            if _is_missing_object(error):
                return False
            raise
        self.client.delete_object(Bucket=self.bucket, Key=key)
        return True


def s3_storage_from_environment() -> ObjectStorage:
    """Create an S3 adapter only when selected, leaving local installs lightweight."""
    bucket = os.getenv("S3_BUCKET")
    if not bucket:
        raise RuntimeError("S3_BUCKET is required when OBJECT_STORAGE_BACKEND=s3")
    import boto3

    region = os.getenv("AWS_REGION") or os.getenv("AWS_DEFAULT_REGION")
    client = boto3.client("s3", region_name=region)
    return S3Storage(bucket, client)
