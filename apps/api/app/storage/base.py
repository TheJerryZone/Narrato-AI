from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True, slots=True)
class StoredAsset:
    key: str
    content_type: str
    size: int


class AssetStorage(Protocol):
    def put(self, key: str, data: bytes, content_type: str) -> StoredAsset: ...

    def get(self, key: str) -> bytes: ...

    def get_range(self, key: str, start: int, length: int) -> bytes: ...

    def delete(self, key: str) -> None: ...

    def exists(self, key: str) -> bool: ...
