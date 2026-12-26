"""Universe export and validated transactional import."""

from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.principal import Principal
from app.authz.service import WorkspaceAccess
from app.characters.transfer import (
    check_characters,
    export_characters,
    import_characters,
)
from app.core.errors import AppError
from app.models.architect import (
    AtlasFeature,
    AtlasLayer,
    AtlasMap,
    EntityRelationship,
    UniverseAsset,
    UniverseEntity,
    UniverseSettings,
)
from app.models.enums import (
    AtlasGeometryType,
    AtlasLayerKind,
    CanonStatus,
    EntityOrigin,
    EntityType,
    UniverseGenre,
    UniverseRole,
    UniverseStatus,
    UniverseType,
    VersionSource,
)
from app.models.universe import Universe, UniverseMembership
from app.models.workspace import Workspace
from app.schemas.architect import (
    EntityCreate,
    ImportIssue,
    ImportReport,
    ImportResult,
    RelationshipCreate,
    UniverseExportDocument,
    UniverseSettingsWrite,
)
from app.services.audit_service import record_event
from app.services.universe_service import _slugify, ensure_universe_settings
from app.universe.entity_types import ALLOWED_PARENTS, ENTITY_ATTRIBUTE_MODELS
from app.universe.relationship_types import RELATIONSHIP_TYPES
from app.universe.service import create_entity, create_relationship

FORMAT_ID = "narrato.universe"
FORMAT_VERSION = 1


async def export_universe(
    session: AsyncSession, universe: Universe
) -> UniverseExportDocument:
    settings = await ensure_universe_settings(session, universe)
    entities = list(
        await session.scalars(
            select(UniverseEntity)
            .where(
                UniverseEntity.universe_id == universe.id,
                UniverseEntity.deleted_at.is_(None),
            )
            .order_by(UniverseEntity.created_at.asc())
        )
    )
    relationships = list(
        await session.scalars(
            select(EntityRelationship)
            .where(
                EntityRelationship.universe_id == universe.id,
                EntityRelationship.deleted_at.is_(None),
            )
            .order_by(EntityRelationship.created_at.asc())
        )
    )
    maps = list(
        await session.scalars(
            select(AtlasMap).where(AtlasMap.universe_id == universe.id)
        )
    )
    layers = list(
        await session.scalars(
            select(AtlasLayer).where(AtlasLayer.universe_id == universe.id)
        )
    )
    features = list(
        await session.scalars(
            select(AtlasFeature)
            .join(UniverseEntity, UniverseEntity.id == AtlasFeature.entity_id)
            .where(
                AtlasFeature.universe_id == universe.id,
                UniverseEntity.deleted_at.is_(None),
            )
        )
    )
    assets = list(
        await session.scalars(
            select(UniverseAsset).where(
                UniverseAsset.universe_id == universe.id,
                UniverseAsset.deleted_at.is_(None),
            )
        )
    )

    return UniverseExportDocument(
        format=FORMAT_ID,
        format_version=FORMAT_VERSION,
        exported_at=datetime.now(UTC),
        universe={
            "name": universe.name,
            "description": universe.description,
            "tagline": universe.tagline,
            "genre": universe.genre.value,
            "custom_genre": universe.custom_genre,
            "universe_type": universe.universe_type.value,
            "primary_language": universe.primary_language,
            "settings": {
                "core_concept": settings.core_concept,
                "subgenres": settings.subgenres,
                "narrative_tone": settings.narrative_tone,
                "intended_audience": settings.intended_audience,
                "inspiration_notes": settings.inspiration_notes,
                "world_configuration": (
                    settings.world_configuration.value
                    if settings.world_configuration
                    else None
                ),
                "world_configuration_notes": settings.world_configuration_notes,
                "differentiator": settings.differentiator,
                "central_conflict": settings.central_conflict,
                "world_uniqueness": settings.world_uniqueness,
                "defining_rules": settings.defining_rules,
                "audience_emotion": settings.audience_emotion,
                "calendar_name": settings.calendar_name,
                "time_unit_label": settings.time_unit_label,
                "epoch_label": settings.epoch_label,
            },
        },
        entities=[
            {
                "id": str(e.id),
                "entity_type": e.entity_type.value,
                "name": e.name,
                "summary": e.summary,
                "description": e.description,
                "parent_id": str(e.parent_id) if e.parent_id else None,
                "attributes": e.attributes or {},
                "canon_status": e.canon_status.value,
                "importance": e.importance,
                "sort_key": float(e.sort_key) if e.sort_key is not None else None,
                "end_sort_key": (
                    float(e.end_sort_key) if e.end_sort_key is not None else None
                ),
                "display_date": e.display_date,
            }
            for e in entities
        ],
        relationships=[
            {
                "id": str(r.id),
                "source_entity_id": str(r.source_entity_id),
                "target_entity_id": str(r.target_entity_id),
                "relationship_type": r.relationship_type,
                "label": r.label,
                "description": r.description,
                "intensity": r.intensity,
                "canon_status": r.canon_status.value,
                "valid_from_sort_key": (
                    float(r.valid_from_sort_key)
                    if r.valid_from_sort_key is not None
                    else None
                ),
                "valid_to_sort_key": (
                    float(r.valid_to_sort_key)
                    if r.valid_to_sort_key is not None
                    else None
                ),
            }
            for r in relationships
        ],
        atlas={
            "maps": [
                {
                    "id": str(m.id),
                    "world_entity_id": str(m.world_entity_id),
                    "name": m.name,
                    "width": float(m.width),
                    "height": float(m.height),
                    "unit_label": m.unit_label,
                }
                for m in maps
            ],
            "layers": [
                {
                    "id": str(layer.id),
                    "map_id": str(layer.map_id),
                    "name": layer.name,
                    "kind": layer.kind.value,
                    "color": layer.color,
                    "sort_order": layer.sort_order,
                    "is_visible_default": layer.is_visible_default,
                }
                for layer in layers
            ],
            "features": [
                {
                    "map_id": str(f.map_id),
                    "layer_id": str(f.layer_id),
                    "entity_id": str(f.entity_id),
                    "geometry_type": f.geometry_type.value,
                    "coordinates": f.coordinates,
                    "label_override": f.label_override,
                    "style": f.style or {},
                }
                for f in features
            ],
        },
        assets=[
            {
                "id": str(a.id),
                "entity_id": str(a.entity_id) if a.entity_id else None,
                "kind": a.kind.value,
                "title": a.title,
                "original_filename": a.original_filename,
                "content_type": a.content_type,
                "size_bytes": a.size_bytes,
            }
            for a in assets
        ],
        characters=await export_characters(session, universe),
    )


def validate_import_document(doc: UniverseExportDocument) -> ImportReport:
    errors: list[ImportIssue] = []
    warnings: list[str] = []
    entity_counts: dict[str, int] = {}

    if doc.format != FORMAT_ID or doc.format_version != FORMAT_VERSION:
        errors.append(
            ImportIssue(
                path="format",
                message=f"Expected format {FORMAT_ID} v{FORMAT_VERSION}",
            )
        )

    u = doc.universe
    if not u.get("name") or not isinstance(u.get("name"), str):
        errors.append(
            ImportIssue(path="universe.name", message="Universe name is required")
        )
    try:
        UniverseGenre(u.get("genre", ""))
    except ValueError:
        errors.append(ImportIssue(path="universe.genre", message="Invalid genre"))
    try:
        UniverseType(u.get("universe_type", ""))
    except ValueError:
        errors.append(
            ImportIssue(path="universe.universe_type", message="Invalid universe_type")
        )
    if u.get("settings") is not None:
        try:
            UniverseSettingsWrite.model_validate(u["settings"])
        except ValidationError as exc:
            errors.append(
                ImportIssue(
                    path="universe.settings", message=str(exc.errors()[0]["msg"])
                )
            )

    entity_types_by_id: dict[str, EntityType] = {}
    for idx, raw in enumerate(doc.entities):
        eid = raw.get("id")
        if not eid or not isinstance(eid, str):
            errors.append(
                ImportIssue(path=f"entities[{idx}].id", message="Entity id is required")
            )
            continue
        try:
            etype = EntityType(raw.get("entity_type", ""))
        except ValueError:
            errors.append(
                ImportIssue(
                    path=f"entities[{idx}].entity_type", message="Invalid entity_type"
                )
            )
            continue
        entity_types_by_id[eid] = etype
        entity_counts[etype.value] = entity_counts.get(etype.value, 0) + 1
        try:
            ENTITY_ATTRIBUTE_MODELS[etype].model_validate(raw.get("attributes") or {})
        except ValidationError as exc:
            errors.append(
                ImportIssue(
                    path=f"entities[{idx}].attributes",
                    message=str(exc.errors()[0]["msg"]),
                )
            )

    for idx, raw in enumerate(doc.entities):
        eid = raw.get("id")
        resolved_type = entity_types_by_id.get(eid or "")
        if resolved_type is None:
            continue
        etype = resolved_type
        parent_id = raw.get("parent_id")
        if parent_id is None:
            if None not in ALLOWED_PARENTS[etype]:
                errors.append(
                    ImportIssue(
                        path=f"entities[{idx}].parent_id",
                        message=f"{etype.value} requires a parent",
                    )
                )
        else:
            parent_type = entity_types_by_id.get(parent_id)
            if parent_type is None:
                errors.append(
                    ImportIssue(
                        path=f"entities[{idx}].parent_id",
                        message="Referenced parent_id not found in document",
                    )
                )
            elif parent_type not in ALLOWED_PARENTS[etype]:
                errors.append(
                    ImportIssue(
                        path=f"entities[{idx}].parent_id",
                        message=f"{etype.value} cannot have parent of type {parent_type.value}",
                    )
                )

    for idx, rel in enumerate(doc.relationships):
        src_id = rel.get("source_entity_id")
        tgt_id = rel.get("target_entity_id")
        rtype = rel.get("relationship_type")
        spec = RELATIONSHIP_TYPES.get(rtype or "")
        if spec is None:
            errors.append(
                ImportIssue(
                    path=f"relationships[{idx}].relationship_type",
                    message="Unknown relationship_type",
                )
            )
            continue
        if src_id not in entity_types_by_id or tgt_id not in entity_types_by_id:
            errors.append(
                ImportIssue(
                    path=f"relationships[{idx}]",
                    message="Relationship endpoints must exist in entities",
                )
            )
            continue
        if src_id == tgt_id:
            errors.append(
                ImportIssue(
                    path=f"relationships[{idx}]",
                    message="Self-relationship not allowed",
                )
            )
        if spec.requires_label and not rel.get("label"):
            errors.append(
                ImportIssue(
                    path=f"relationships[{idx}].label",
                    message="Custom relationship requires label",
                )
            )

    errors.extend(
        ImportIssue(path=path, message=message)
        for path, message in check_characters(
            doc.characters,
            entity_types_by_id,
            {
                str(rel.get("id")): {
                    str(rel.get("source_entity_id")),
                    str(rel.get("target_entity_id")),
                }
                for rel in doc.relationships
            },
        )
    )

    maps = (doc.atlas or {}).get("maps") or []
    map_ids: set[str] = set()
    for idx, m in enumerate(maps):
        mid = m.get("id")
        wid = m.get("world_entity_id")
        if mid:
            map_ids.add(mid)
        if wid not in entity_types_by_id or entity_types_by_id[wid] != EntityType.WORLD:
            errors.append(
                ImportIssue(
                    path=f"atlas.maps[{idx}].world_entity_id",
                    message="Map world_entity_id must reference a world entity",
                )
            )

    if doc.assets:
        warnings.append(
            f"{len(doc.assets)} asset metadata record(s) skipped because binary files are not included in JSON export."
        )

    return ImportReport(
        valid=len(errors) == 0,
        entity_counts=entity_counts,
        relationship_count=len(doc.relationships),
        map_count=len(maps),
        asset_count=len(doc.assets),
        errors=errors,
        warnings=warnings,
    )


async def import_universe(
    session: AsyncSession,
    *,
    principal: Principal,
    access: WorkspaceAccess,
    doc: UniverseExportDocument,
    dry_run: bool,
    can_approve: bool,
) -> ImportReport | ImportResult:
    report = validate_import_document(doc)
    if dry_run:
        return report
    if not report.valid:
        raise AppError(
            "invalid_import_document",
            "Import document failed validation",
            422,
            [issue.model_dump() for issue in report.errors],
        )

    await session.scalar(
        select(Workspace)
        .where(Workspace.id == access.workspace.id)
        .with_for_update(key_share=True)
    )

    base_name = doc.universe["name"].strip()
    name = base_name
    existing = await session.scalar(
        select(Universe.id).where(
            Universe.workspace_id == access.workspace.id,
            func.lower(Universe.name) == func.lower(name),
        )
    )
    if existing is not None:
        name = f"{base_name} (imported)"
        suffix = 2
        while await session.scalar(
            select(Universe.id).where(
                Universe.workspace_id == access.workspace.id,
                func.lower(Universe.name) == func.lower(name),
            )
        ):
            name = f"{base_name} (imported {suffix})"
            suffix += 1

    base_slug = _slugify(name)
    slug = base_slug
    suffix = 2
    while await session.scalar(
        select(Universe.id).where(
            Universe.workspace_id == access.workspace.id,
            Universe.slug == slug,
        )
    ):
        slug = f"{base_slug}-{suffix}"
        suffix += 1

    universe = Universe(
        organization_id=access.organization_id,
        workspace_id=access.workspace.id,
        created_by_user_id=principal.user_id,
        name=name,
        slug=slug,
        description=doc.universe.get("description"),
        tagline=doc.universe.get("tagline"),
        genre=UniverseGenre(doc.universe["genre"]),
        custom_genre=doc.universe.get("custom_genre"),
        universe_type=UniverseType(doc.universe["universe_type"]),
        primary_language=doc.universe.get("primary_language") or "en",
        status=UniverseStatus.DRAFT,
    )
    session.add(universe)
    await session.flush()

    settings_write = UniverseSettingsWrite.model_validate(
        doc.universe.get("settings") or {}
    )
    session.add(
        UniverseSettings(
            universe_id=universe.id,
            organization_id=access.organization_id,
            core_concept=settings_write.core_concept,
            subgenres=settings_write.subgenres,
            narrative_tone=settings_write.narrative_tone,
            intended_audience=settings_write.intended_audience,
            inspiration_notes=settings_write.inspiration_notes,
            world_configuration=settings_write.world_configuration,
            world_configuration_notes=settings_write.world_configuration_notes,
            differentiator=settings_write.differentiator,
            central_conflict=settings_write.central_conflict,
            world_uniqueness=settings_write.world_uniqueness,
            defining_rules=settings_write.defining_rules,
            audience_emotion=settings_write.audience_emotion,
            calendar_name=settings_write.calendar_name or "Standard reckoning",
            time_unit_label=settings_write.time_unit_label or "year",
            epoch_label=settings_write.epoch_label,
            version=1,
        )
    )
    session.add(
        UniverseMembership(
            universe_id=universe.id,
            user_id=principal.user_id,
            role=UniverseRole.OWNER,
        )
    )

    # Topological insert for entities so parents exist before children
    id_map: dict[str, UUID] = {}
    remaining = list(doc.entities)
    while remaining:
        progressed = False
        next_remaining: list[dict[str, Any]] = []
        for raw in remaining:
            parent_old = raw.get("parent_id")
            if parent_old is not None and parent_old not in id_map:
                next_remaining.append(raw)
                continue
            canon = CanonStatus(raw.get("canon_status") or "draft")
            if not can_approve and canon != CanonStatus.DRAFT:
                canon = CanonStatus.DRAFT
            created = await create_entity(
                session,
                universe=universe,
                payload=EntityCreate(
                    entity_type=EntityType(raw["entity_type"]),
                    name=raw["name"],
                    summary=raw.get("summary"),
                    description=raw.get("description"),
                    parent_id=id_map[parent_old] if parent_old else None,
                    attributes=raw.get("attributes") or {},
                    canon_status=canon,
                    importance=raw.get("importance"),
                    sort_key=raw.get("sort_key"),
                    end_sort_key=raw.get("end_sort_key"),
                    display_date=raw.get("display_date"),
                ),
                actor_user_id=principal.user_id,
                can_approve=can_approve,
                origin=EntityOrigin.IMPORT,
                source=VersionSource.IMPORT,
            )
            id_map[raw["id"]] = created.id
            progressed = True
        if not progressed:
            raise AppError(
                "invalid_import_document",
                "Cyclic entity parent references detected",
                422,
            )
        remaining = next_remaining

    relationship_ids: dict[str, UUID] = {}
    for rel in doc.relationships:
        canon = CanonStatus(rel.get("canon_status") or "draft")
        if not can_approve and canon != CanonStatus.DRAFT:
            canon = CanonStatus.DRAFT
        created_relationship = await create_relationship(
            session,
            universe=universe,
            payload=RelationshipCreate(
                source_entity_id=id_map[rel["source_entity_id"]],
                target_entity_id=id_map[rel["target_entity_id"]],
                relationship_type=rel["relationship_type"],
                label=rel.get("label"),
                description=rel.get("description"),
                intensity=rel.get("intensity"),
                canon_status=canon,
                valid_from_sort_key=rel.get("valid_from_sort_key"),
                valid_to_sort_key=rel.get("valid_to_sort_key"),
            ),
            actor_user_id=principal.user_id,
            can_approve=can_approve,
            origin=EntityOrigin.IMPORT,
            source=VersionSource.IMPORT,
        )
        if rel.get("id"):
            relationship_ids[str(rel["id"])] = created_relationship.id

    await import_characters(
        session,
        universe=universe,
        raw=doc.characters,
        entity_ids=id_map,
        relationship_ids=relationship_ids,
        actor_user_id=principal.user_id,
        can_approve=can_approve,
    )

    map_id_map: dict[str, UUID] = {}
    for m in (doc.atlas or {}).get("maps") or []:
        new_map = AtlasMap(
            organization_id=access.organization_id,
            universe_id=universe.id,
            world_entity_id=id_map[m["world_entity_id"]],
            name=m["name"],
            width=m.get("width", 1000),
            height=m.get("height", 1000),
            unit_label=m.get("unit_label", "league"),
            version=1,
        )
        session.add(new_map)
        await session.flush()
        map_id_map[m["id"]] = new_map.id

    layer_id_map: dict[str, UUID] = {}
    for layer in (doc.atlas or {}).get("layers") or []:
        if layer["map_id"] not in map_id_map:
            continue
        new_layer = AtlasLayer(
            organization_id=access.organization_id,
            universe_id=universe.id,
            map_id=map_id_map[layer["map_id"]],
            name=layer["name"],
            kind=AtlasLayerKind(layer.get("kind", "custom")),
            color=layer.get("color", "#8fb4ff"),
            sort_order=layer.get("sort_order", 0),
            is_visible_default=layer.get("is_visible_default", True),
        )
        session.add(new_layer)
        await session.flush()
        layer_id_map[layer["id"]] = new_layer.id

    for feat in (doc.atlas or {}).get("features") or []:
        if (
            feat["map_id"] not in map_id_map
            or feat["layer_id"] not in layer_id_map
            or feat["entity_id"] not in id_map
        ):
            continue
        session.add(
            AtlasFeature(
                organization_id=access.organization_id,
                universe_id=universe.id,
                map_id=map_id_map[feat["map_id"]],
                layer_id=layer_id_map[feat["layer_id"]],
                entity_id=id_map[feat["entity_id"]],
                geometry_type=AtlasGeometryType(feat["geometry_type"]),
                coordinates=feat["coordinates"],
                label_override=feat.get("label_override"),
                style=feat.get("style") or {},
            )
        )

    record_event(
        session,
        organization_id=access.organization_id,
        workspace_id=access.workspace.id,
        actor_user_id=principal.user_id,
        action="universe.imported",
        target_type="universe",
        target_id=universe.id,
        metadata={"universe_id": str(universe.id), "universe_name": universe.name},
    )
    await session.commit()
    return ImportResult(
        universe_id=universe.id, universe_name=universe.name, report=report
    )
