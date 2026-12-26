"""Universe asset storage, magic-byte validation, and metadata service."""

import hashlib
import re
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, NotFoundError, PermissionDeniedError
from app.models.animation import AnimationAssetLink
from app.models.architect import AtlasMap, UniverseAsset
from app.models.enums import AssetKind
from app.models.sound import AudioAssetLink
from app.models.universe import Universe
from app.models.visual import VisualAssetLink
from app.schemas.architect import AssetRead, AssetUpdate
from app.services.audit_service import record_event
from app.storage.base import AssetStorage
from app.universe.service import get_entity

MAX_ASSET_BYTES = 10 * 1024 * 1024
MAX_MEDIA_BYTES = 60 * 1024 * 1024
MEDIA_TYPES = {
    "video/mp4",
    "video/webm",
    "audio/mpeg",
    "audio/wav",
    "audio/ogg",
}

ALLOWED_TYPES = {
    "image/png",
    "image/jpeg",
    "image/webp",
    "image/gif",
    "application/pdf",
    "text/plain",
    "text/markdown",
} | MEDIA_TYPES


def upload_limit(content_type: str) -> int:
    declared = content_type.split(";", 1)[0].strip().lower()
    media = declared in MEDIA_TYPES or declared in ("audio/x-wav", "audio/mp3")
    return MAX_MEDIA_BYTES if media else MAX_ASSET_BYTES


def _is_media(data: bytes, declared: str) -> bool:
    match declared:
        case "video/mp4":
            return data[4:8] == b"ftyp"
        case "video/webm":
            return data.startswith(b"\x1a\x45\xdf\xa3")
        case "audio/wav":
            return data[:4] == b"RIFF" and data[8:12] == b"WAVE"
        case "audio/ogg":
            return data.startswith(b"OggS")
        case _:
            return data.startswith(b"ID3") or (
                len(data) > 1 and data[0] == 0xFF and data[1] & 0xE0 == 0xE0
            )


def _sniff_content_type(data: bytes, declared: str) -> str:
    declared_clean = declared.split(";", 1)[0].strip().lower()
    declared_clean = {"audio/x-wav": "audio/wav", "audio/mp3": "audio/mpeg"}.get(
        declared_clean, declared_clean
    )
    if declared_clean not in ALLOWED_TYPES:
        raise AppError("unsupported_media_type", "Unsupported file type", 415)

    if declared_clean in MEDIA_TYPES:
        if not _is_media(data, declared_clean):
            raise AppError(
                "unsupported_media_type",
                f"File bytes do not match {declared_clean}",
                415,
            )
    elif declared_clean == "image/png":
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise AppError(
                "unsupported_media_type", "File bytes do not match image/png", 415
            )
    elif declared_clean == "image/jpeg":
        if not data.startswith(b"\xff\xd8\xff"):
            raise AppError(
                "unsupported_media_type", "File bytes do not match image/jpeg", 415
            )
    elif declared_clean == "image/webp":
        if not (data[:4] == b"RIFF" and data[8:12] == b"WEBP"):
            raise AppError(
                "unsupported_media_type", "File bytes do not match image/webp", 415
            )
    elif declared_clean == "image/gif":
        if not (data.startswith(b"GIF87a") or data.startswith(b"GIF89a")):
            raise AppError(
                "unsupported_media_type", "File bytes do not match image/gif", 415
            )
    elif declared_clean == "application/pdf":
        if not data.startswith(b"%PDF-"):
            raise AppError(
                "unsupported_media_type", "File bytes do not match application/pdf", 415
            )
    elif declared_clean in ("text/plain", "text/markdown"):
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise AppError(
                "unsupported_media_type", "Text file must be valid UTF-8", 415
            ) from exc
    return declared_clean


def _sanitize_filename(name: str | None) -> str:
    raw = (name or "upload").replace("\\", "/").rsplit("/", 1)[-1]
    cleaned = re.sub(r"[^A-Za-z0-9._ -]+", "_", raw).strip(" .")
    return (cleaned or "upload")[:255]


def _asset_read(asset: UniverseAsset) -> AssetRead:
    return AssetRead(
        id=asset.id,
        universe_id=asset.universe_id,
        entity_id=asset.entity_id,
        kind=asset.kind,
        title=asset.title,
        description=asset.description,
        original_filename=asset.original_filename,
        content_type=asset.content_type,
        size_bytes=asset.size_bytes,
        uploaded_by_user_id=asset.uploaded_by_user_id,
        created_at=asset.created_at,
        updated_at=asset.updated_at,
    )


async def upload_asset(
    session: AsyncSession,
    *,
    storage: AssetStorage,
    universe: Universe,
    data: bytes,
    filename: str | None,
    content_type: str,
    kind: AssetKind,
    title: str | None,
    description: str | None,
    entity_id: UUID | None,
    actor_user_id: UUID | None,
) -> AssetRead:
    if len(data) == 0:
        raise AppError("empty_file", "Uploaded file is empty", 422)
    limit = upload_limit(content_type)
    if len(data) > limit:
        raise AppError(
            "payload_too_large", f"File exceeds the {limit // 1048576} MiB limit", 413
        )

    verified_type = _sniff_content_type(data, content_type)
    if entity_id is not None:
        await get_entity(session, universe.id, entity_id)

    asset_id = uuid4()
    safe_name = _sanitize_filename(filename)
    storage_key = f"universes/{universe.id}/assets/{asset_id}"
    sha256 = hashlib.sha256(data).hexdigest()

    storage.put(storage_key, data, verified_type)

    asset = UniverseAsset(
        id=asset_id,
        organization_id=universe.organization_id,
        universe_id=universe.id,
        entity_id=entity_id,
        kind=kind,
        title=(title.strip() if title and title.strip() else safe_name)[:160],
        description=(
            description.strip() if description and description.strip() else None
        ),
        original_filename=safe_name,
        content_type=verified_type,
        size_bytes=len(data),
        storage_key=storage_key,
        sha256=sha256,
        uploaded_by_user_id=actor_user_id,
    )
    session.add(asset)
    record_event(
        session,
        organization_id=universe.organization_id,
        workspace_id=universe.workspace_id,
        actor_user_id=actor_user_id,
        action="asset.uploaded",
        target_type="asset",
        target_id=asset.id,
        metadata={
            "universe_id": str(universe.id),
            "name": asset.title,
            "kind": asset.kind.value,
        },
    )
    await session.commit()
    await session.refresh(asset)
    return _asset_read(asset)


async def list_assets(
    session: AsyncSession,
    universe_id: UUID,
    *,
    entity_id: UUID | None = None,
    kind: AssetKind | None = None,
) -> list[AssetRead]:
    query = select(UniverseAsset).where(
        UniverseAsset.universe_id == universe_id,
        UniverseAsset.deleted_at.is_(None),
    )
    if entity_id is not None:
        query = query.where(UniverseAsset.entity_id == entity_id)
    if kind is not None:
        query = query.where(UniverseAsset.kind == kind)
    rows = await session.scalars(query.order_by(UniverseAsset.created_at.desc()))
    return [_asset_read(row) for row in rows]


async def get_asset(
    session: AsyncSession, universe_id: UUID, asset_id: UUID
) -> UniverseAsset:
    asset = await session.scalar(
        select(UniverseAsset).where(
            UniverseAsset.id == asset_id,
            UniverseAsset.universe_id == universe_id,
            UniverseAsset.deleted_at.is_(None),
        )
    )
    if asset is None:
        raise NotFoundError("asset_not_found", "Asset not found")
    return asset


async def update_asset(
    session: AsyncSession,
    *,
    universe: Universe,
    asset_id: UUID,
    payload: AssetUpdate,
) -> AssetRead:
    asset = await get_asset(session, universe.id, asset_id)
    if payload.move_entity:
        if payload.entity_id is not None:
            await get_entity(session, universe.id, payload.entity_id)
        asset.entity_id = payload.entity_id
    if payload.title is not None:
        asset.title = payload.title
    if "description" in payload.model_fields_set:
        asset.description = payload.description
    if payload.kind is not None:
        asset.kind = payload.kind
    await session.commit()
    await session.refresh(asset)
    return _asset_read(asset)


async def delete_asset(
    session: AsyncSession,
    *,
    storage: AssetStorage,
    universe: Universe,
    asset_id: UUID,
    actor_user_id: UUID | None,
    can_manage: bool,
) -> None:
    asset = await get_asset(session, universe.id, asset_id)
    if not can_manage and asset.uploaded_by_user_id != actor_user_id:
        raise PermissionDeniedError(
            "Only the uploader or a manager can delete this asset"
        )
    await session.refresh(asset, with_for_update={"key_share": True})
    if await session.scalar(
        select(VisualAssetLink.id).where(VisualAssetLink.asset_id == asset.id).limit(1)
    ):
        raise AppError(
            "asset_in_use",
            "Remove this image from active visual project cuts first",
            409,
        )
    if await session.scalar(
        select(AnimationAssetLink.id)
        .where(AnimationAssetLink.asset_id == asset.id)
        .limit(1)
    ):
        raise AppError(
            "asset_in_use", "Remove this file from active animation reels first", 409
        )
    if await session.scalar(
        select(AudioAssetLink.id).where(AudioAssetLink.asset_id == asset.id).limit(1)
    ):
        raise AppError(
            "asset_in_use", "Remove this file from the sound timeline first", 409
        )
    asset.deleted_at = datetime.now(UTC)
    await session.execute(
        update(AtlasMap)
        .where(
            AtlasMap.universe_id == universe.id,
            AtlasMap.background_asset_id == asset.id,
        )
        .values(background_asset_id=None)
    )
    record_event(
        session,
        organization_id=universe.organization_id,
        workspace_id=universe.workspace_id,
        actor_user_id=actor_user_id,
        action="asset.deleted",
        target_type="asset",
        target_id=asset.id,
        metadata={"universe_id": str(universe.id), "name": asset.title},
    )
    await session.commit()
    try:
        storage.delete(asset.storage_key)
    except Exception:
        pass
