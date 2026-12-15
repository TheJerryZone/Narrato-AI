from app.core.config import Settings
from app.storage.base import AssetStorage
from app.storage.local import LocalFilesystemStorage
from app.storage.s3 import S3CompatibleStorage


def build_storage(settings: Settings) -> AssetStorage:
    if settings.storage_backend == "local":
        return LocalFilesystemStorage(settings.storage_local_root)
    if settings.s3_bucket is None:
        raise ValueError("S3_BUCKET is required when STORAGE_BACKEND=s3")
    return S3CompatibleStorage(
        settings.s3_bucket,
        endpoint_url=settings.s3_endpoint_url,
        region_name=settings.s3_region,
        access_key_id=(
            settings.s3_access_key_id.get_secret_value()
            if settings.s3_access_key_id
            else None
        ),
        secret_access_key=(
            settings.s3_secret_access_key.get_secret_value()
            if settings.s3_secret_access_key
            else None
        ),
    )
