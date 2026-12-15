from pathlib import Path

from moto import mock_aws

from app.storage.local import LocalFilesystemStorage
from app.storage.s3 import S3CompatibleStorage


def test_local_storage_put_get_delete_and_path_traversal(tmp_path: Path) -> None:
    storage = LocalFilesystemStorage(tmp_path)
    stored = storage.put("assets/story.txt", b"story", "text/plain")

    assert stored.key == "assets/story.txt"
    assert stored.content_type == "text/plain"
    assert stored.size == 5
    assert storage.exists("assets/story.txt")
    assert storage.get("assets/story.txt") == b"story"
    storage.delete("assets/story.txt")
    assert not storage.exists("assets/story.txt")

    try:
        storage.put("../escape.txt", b"x", "text/plain")
    except ValueError:
        pass
    else:
        raise AssertionError("path traversal key was accepted")


def test_s3_storage_with_moto() -> None:
    with mock_aws():
        storage = S3CompatibleStorage(
            "narrato-assets",
            region_name="us-east-1",
            access_key_id="testing",
            secret_access_key="testing",
        )
        storage.client.create_bucket(Bucket="narrato-assets")
        stored = storage.put("assets/story.txt", b"story", "text/plain")

        assert stored.size == 5
        assert storage.exists("assets/story.txt")
        assert storage.get("assets/story.txt") == b"story"
        storage.delete("assets/story.txt")
        assert not storage.exists("assets/story.txt")
