from typing import Any, cast

import boto3
from botocore.exceptions import ClientError

from app.storage.base import StoredAsset
from app.storage.keys import validate_key


class S3CompatibleStorage:
    def __init__(
        self,
        bucket: str,
        *,
        endpoint_url: str | None = None,
        region_name: str | None = None,
        access_key_id: str | None = None,
        secret_access_key: str | None = None,
    ) -> None:
        options: dict[str, Any] = {
            "service_name": "s3",
            "endpoint_url": endpoint_url,
            "region_name": region_name,
            "aws_access_key_id": access_key_id,
            "aws_secret_access_key": secret_access_key,
        }
        self.client: Any = boto3.client(
            **{key: value for key, value in options.items() if value is not None}
        )
        self.bucket = bucket

    def put(self, key: str, data: bytes, content_type: str) -> StoredAsset:
        safe_key = validate_key(key)
        self.client.put_object(
            Bucket=self.bucket,
            Key=safe_key,
            Body=data,
            ContentType=content_type,
        )
        return StoredAsset(key=safe_key, content_type=content_type, size=len(data))

    def get(self, key: str) -> bytes:
        return self._read(key)

    def get_range(self, key: str, start: int, length: int) -> bytes:
        return self._read(key, Range=f"bytes={start}-{start + length - 1}")

    def _read(self, key: str, **options: str) -> bytes:
        response = self.client.get_object(
            Bucket=self.bucket, Key=validate_key(key), **options
        )
        body = response["Body"]
        try:
            return cast(bytes, body.read())
        finally:
            body.close()

    def delete(self, key: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=validate_key(key))

    def exists(self, key: str) -> bool:
        try:
            self.client.head_object(Bucket=self.bucket, Key=validate_key(key))
            return True
        except ClientError as exc:
            code = str(exc.response.get("Error", {}).get("Code", ""))
            if code in {"404", "NoSuchKey", "NotFound"}:
                return False
            raise
