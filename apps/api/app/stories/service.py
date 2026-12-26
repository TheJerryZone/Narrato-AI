"""All edits create a new branch head; approvals always refer to a particular cut."""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.authz.catalog import PermissionKey as P
from app.core.errors import (
    AppError,
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
)
from app.models import (
    EntityRelationship,
    NarrativeBranch,
    SectionEntity,
    SectionRevision,
    Story,
    StoryApproval,
    StoryComment,
    StoryConsistencyReport,
    StorySuggestion,
    StoryVersion,
    Universe,
    UniverseEntity,
    User,
)
from app.stories import schemas as s


@dataclass
class Desk:
    db: AsyncSession
    universe: Universe
    actor: UUID
    permissions: frozenset[str]

    def require(self, *keys: P) -> None:
        if not any(key.value in self.permissions for key in keys):
            raise PermissionDeniedError()

    async def story(self, sid: UUID, lock: bool = False) -> Story:
        q = select(Story).where(Story.universe_id == self.universe.id, Story.id == sid)
        row = await self.db.scalar(q.with_for_update(key_share=True) if lock else q)
        if not row:
            raise NotFoundError()
        return row

    async def version(self, sid: UUID, vid: UUID | None) -> StoryVersion:
        v = await self.db.scalar(
            select(StoryVersion)
            .join(NarrativeBranch, StoryVersion.branch_id == NarrativeBranch.id)
            .where(NarrativeBranch.story_id == sid, StoryVersion.id == vid)
        )
        if not v:
            raise NotFoundError()
        return v

    async def head(
        self, sid: UUID, bid: UUID | None, expected: int | None = None
    ) -> tuple[NarrativeBranch, StoryVersion]:
        b = await self.db.scalar(
            select(NarrativeBranch).where(
                NarrativeBranch.story_id == sid,
                NarrativeBranch.id == bid if bid else NarrativeBranch.official,
            )
        )
        if not b:
            raise NotFoundError()
        if expected is not None and expected != b.version:
            raise ConflictError(
                "stale_version",
                "Someone saved a newer revision. Copy your draft and reload before editing.",
            )
        v = await self.db.scalar(
            select(StoryVersion).where(
                StoryVersion.branch_id == b.id, StoryVersion.version == b.version
            )
        )
        if not v:
            raise NotFoundError()
        return b, v

    async def read(self, sid: UUID, v: StoryVersion) -> list[s.Section]:
        rows = await self.db.scalars(
            select(SectionRevision).where(
                SectionRevision.story_id == sid,
                SectionRevision.id.in_([UUID(i) for i in v.manifest]),
            )
        )
        data = {str(r.id): s.Section.model_validate(r.content) for r in rows}
        return [data[i] for i in v.manifest]

    async def validate_sources(self, items: list[s.Section]) -> None:
        refs = {id for i in items for id in [*i.locations, *i.events, *i.characters]}
        kinds = dict(
            (
                await self.db.execute(
                    select(UniverseEntity.id, UniverseEntity.entity_type).where(
                        UniverseEntity.universe_id == self.universe.id,
                        UniverseEntity.deleted_at.is_(None),
                        UniverseEntity.id.in_(refs),
                    )
                )
            ).all()
        )
        for i in items:
            if (
                any(kinds.get(k) != "character" for k in i.characters)
                or any(kinds.get(k) != "historical_event" for k in i.events)
                or any(
                    kinds.get(k) not in ("world", "continent", "region", "location")
                    for k in i.locations
                )
            ):
                raise invalid(
                    "Choose existing cast, events and places in this universe"
                )
            if (
                i.settings
                and i.settings.relationship_id
                and not await self.db.scalar(
                    select(EntityRelationship.id).where(
                        EntityRelationship.universe_id == self.universe.id,
                        EntityRelationship.id == i.settings.relationship_id,
                        EntityRelationship.deleted_at.is_(None),
                    )
                )
            ):
                raise invalid("Unknown relationship")

    async def snapshot(
        self,
        story: Story,
        b: NarrativeBranch,
        items: list[s.Section],
        note: str,
        previous: dict[UUID, str],
        changed: list[UUID],
    ) -> s.Stamp:
        validate(items)
        fresh = [i for i in items if i.id not in previous]
        await self.validate_sources(fresh)
        revisions = []
        entities: list[SectionEntity] = []
        for i in fresh:
            rid = uuid4()
            revisions.append(
                SectionRevision(
                    id=rid,
                    story_id=story.id,
                    author_id=self.actor,
                    item_id=i.id,
                    kind=i.kind,
                    content=i.model_dump(mode="json", exclude_defaults=True)
                    | {"id": str(i.id)},
                )
            )
            previous[i.id] = str(rid)
            for role in ("characters", "locations", "events"):
                entities.extend(
                    SectionEntity(section_id=rid, entity_id=k, role=role)
                    for k in getattr(i, role)
                )
        self.db.add_all(revisions)
        await self.db.flush()
        self.db.add_all(entities)
        b.version += 1
        version = StoryVersion(
            branch_id=b.id,
            version=b.version,
            manifest=[previous[i.id] for i in items],
            changed=[str(k) for k in changed],
            note=note,
            author_id=self.actor,
        )
        self.db.add(version)
        if b.official:
            root = items[0]
            assert root.settings
            story.title = root.title
            story.format = root.settings.format
            story.updated_at = datetime.now(UTC)
        await self.db.flush()
        author = await self.db.scalar(
            select(User.display_name).where(User.id == self.actor)
        )
        revision = s.Revision(
            id=version.id,
            version=b.version,
            author=author or "Former member",
            created_at=version.created_at,
            note=note,
            changed=version.changed,
        )
        return s.Stamp(branch_id=b.id, version=b.version, revision=revision)

    async def create(self, items: list[s.Section]) -> s.Card:
        self.require(P.CONTENT_CREATE)
        validate(items)
        root = items[0]
        assert root.settings
        story = Story(
            universe_id=self.universe.id,
            organization_id=self.universe.organization_id,
            title=root.title,
            format=root.settings.format,
            author_id=self.actor,
        )
        self.db.add(story)
        await self.db.flush()
        b = NarrativeBranch(
            story_id=story.id, name="Original", official=True, author_id=self.actor
        )
        self.db.add(b)
        await self.db.flush()
        await self.snapshot(story, b, items, "First draft", {}, [i.id for i in items])
        result = s.Card.model_validate(story, from_attributes=True)
        await self.db.commit()
        return result

    async def studio(self, sid: UUID, bid: UUID | None) -> s.Studio:
        await self.story(sid)
        b, v = await self.head(sid, bid)
        branches = await self.db.scalars(
            select(NarrativeBranch)
            .where(NarrativeBranch.story_id == sid)
            .order_by(NarrativeBranch.created_at)
        )
        history = [
            s.Revision(
                id=r.id,
                version=r.version,
                note=r.note,
                created_at=r.created_at,
                changed=r.changed,
                author=r.display_name or "Former member",
            )
            for r in await self.db.execute(
                select(
                    StoryVersion.id,
                    StoryVersion.version,
                    StoryVersion.note,
                    StoryVersion.created_at,
                    StoryVersion.changed,
                    User.display_name,
                )
                .outerjoin(User, User.id == StoryVersion.author_id)
                .where(
                    StoryVersion.branch_id == b.id, StoryVersion.version <= v.version
                )
                .order_by(StoryVersion.version.desc())
            )
        ]
        notes = []
        for model in (
            StoryComment,
            StoryApproval,
            StorySuggestion,
            StoryConsistencyReport,
        ):
            for row, n, author in await self.db.execute(
                select(model, StoryVersion.version, User.display_name)
                .join(StoryVersion, model.version_id == StoryVersion.id)
                .outerjoin(User, model.author_id == User.id)
                .where(
                    StoryVersion.branch_id == b.id, StoryVersion.version <= v.version
                )
            ):
                assert isinstance(
                    row,
                    (
                        StoryComment,
                        StoryApproval,
                        StorySuggestion,
                        StoryConsistencyReport,
                    ),
                )
                meta: dict[str, Any] = dict(
                    id=row.id,
                    item_id=row.item_id,
                    author=author or "Former member",
                    created_at=row.created_at,
                    version=n,
                )
                if isinstance(row, StoryComment):
                    notes.append(
                        s.Annotation(
                            **meta,
                            type="comment",
                            body=row.body,
                            status="resolved" if row.resolved else "open",
                        )
                    )
                elif isinstance(row, StoryApproval):
                    notes.append(
                        s.Annotation(
                            **meta, type="approval", body=row.note, status="approved"
                        )
                    )
                elif isinstance(row, StorySuggestion):
                    notes.append(
                        s.Annotation(
                            **meta,
                            type="suggestion",
                            body=row.summary,
                            status=row.status,
                            proposal=row.proposal if row.status == "pending" else [],
                        )
                    )
                elif isinstance(row, StoryConsistencyReport):
                    notes.append(
                        s.Annotation(
                            **meta,
                            type="finding",
                            body=row.body,
                            status=row.status,
                            severity=row.severity,
                            solution=row.solution,
                            evidence=row.evidence,
                            area=row.area,
                        )
                    )
        return s.Studio(
            branch_id=b.id,
            items=await self.read(sid, v),
            branches=[
                s.Branch.model_validate(row, from_attributes=True) for row in branches
            ],
            head=history[0],
            history=history,
            notes=sorted(notes, key=lambda x: x.created_at, reverse=True),
        )

    async def change(self, sid: UUID, c: s.Change) -> s.Stamp:
        a = c.action
        if a in ("approve", "promote", "accept", "reject", "finding"):
            self.require(P.CONTENT_APPROVE)
        elif a in ("comment", "suggest", "resolve"):
            self.require(P.CONTENT_REVIEW, P.CONTENT_EDIT)
        else:
            self.require(P.CONTENT_EDIT)
        story = await self.story(sid, True)
        b, v = await self.head(sid, c.branch_id, c.expected_version)
        if b.abandoned and a != "reopen":
            raise ConflictError(message="Reopen this branch first")
        items = await self.read(sid, v)
        ids = {i.id: i for i in items}
        previous = {i.id: key for i, key in zip(items, v.manifest, strict=True)}
        if c.item_id and c.item_id not in ids and a not in ("restore", "merge"):
            raise NotFoundError()
        meta = dict(version_id=v.id, author_id=self.actor, item_id=c.item_id)
        note = c.note.strip()
        changes: list[s.Section] = []
        touched: list[UUID] = []
        current = s.Stamp(branch_id=b.id, version=b.version)
        if a == "comment" and note:
            self.db.add(StoryComment(**meta, body=note))
        elif a == "approve":
            if await self.db.scalar(
                select(StoryApproval.id).where(
                    StoryApproval.version_id == v.id, StoryApproval.item_id == c.item_id
                )
            ):
                raise ConflictError(message="Already approved")
            self.db.add(StoryApproval(**meta, note=note))
        elif a == "suggest" and c.item and c.item.id == c.item_id:
            validate(replace(items, [c.item]))
            await self.validate_sources([c.item])
            self.db.add(
                StorySuggestion(
                    **meta,
                    summary=note or "Suggested edit",
                    proposal=[c.item.model_dump(mode="json")],
                )
            )
        elif a in ("resolve", "finding", "accept", "reject"):
            model = (
                StoryComment
                if a == "resolve"
                else StoryConsistencyReport
                if a == "finding"
                else StorySuggestion
            )
            row = await self.db.scalar(
                select(model)
                .join(StoryVersion, model.version_id == StoryVersion.id)
                .where(StoryVersion.branch_id == b.id, model.id == c.source_id)
            )
            if isinstance(row, StoryComment):
                row.resolved = True
            elif isinstance(row, StoryConsistencyReport) and c.decision:
                row.status = c.decision
            elif isinstance(row, StorySuggestion):
                if row.status != "pending":
                    raise ConflictError(message="Proposal already reviewed")
                row.decided_by = self.actor
                row.status = "rejected" if a == "reject" else "accepted"
                if a == "accept":
                    if row.version_id != v.id:
                        raise ConflictError(
                            message="This proposal is based on an earlier revision"
                        )
                    changes = [s.Section.model_validate(raw) for raw in row.proposal]
                    note = "Accepted: " + row.summary
            else:
                raise NotFoundError()
        elif a == "save" and c.item:
            changes = [c.item]
            note = note or f"Saved {c.item.title}"
        elif (
            a == "order"
            and c.order
            and len(c.order) == len(items)
            and set(c.order) == set(ids)
        ):
            touched = [k for i, k in zip(items, c.order, strict=True) if i.id != k]
            items = [ids[k] for k in c.order]
        elif a == "remove" and c.item_id:
            items = [i for i in items if i.id != c.item_id]
            touched = [c.item_id]
            note = f"Removed {ids[c.item_id].title}"
        elif a in ("restore", "merge"):
            source = await self.version(sid, c.source_id)
            other = await self.read(sid, source)
            if a == "restore" and source.branch_id != b.id:
                raise invalid("Use merge for other branches")
            if c.item_id:
                selected = next((i for i in other if i.id == c.item_id), None)
                if not selected:
                    raise NotFoundError()
                if a == "restore":
                    items = replace(items, [selected])
                    touched = [selected.id]
                    previous[selected.id] = source.manifest[other.index(selected)]
                else:
                    changes = [selected]
            elif a == "restore":
                touched = list(set(ids) | {i.id for i in other})
                previous = {
                    i.id: key for i, key in zip(other, source.manifest, strict=True)
                }
                items = other
            else:
                raise invalid("Select a section to merge")
            note = f"{a.title()} from revision {source.version}"
        elif a == "fork" and note and len(note) <= 240:
            b = NarrativeBranch(
                story_id=sid, fork_id=v.id, name=note, author_id=self.actor
            )
            self.db.add(b)
            await self.db.flush()
            note = f"Branched from revision {v.version}"
        elif a == "promote" and not b.official:
            old, _ = await self.head(sid, None)
            old.official = False
            await self.db.flush()
            b.official = True
            note = "Promoted to official storyline"
        elif a in ("abandon", "reopen") and not b.official:
            b.abandoned = a == "abandon"
        elif a != "checkpoint" or not note:
            raise invalid("Missing or invalid revision details")
        if changes:
            items = replace(items, changes)
            touched = [i.id for i in changes]
            for k in touched:
                previous.pop(k, None)
        if changes or a in (
            "remove",
            "order",
            "restore",
            "checkpoint",
            "fork",
            "promote",
            "abandon",
            "reopen",
        ):
            current = await self.snapshot(
                story, b, items, note or a.title(), previous, touched
            )
        await self.db.commit()
        return current


def invalid(reason: str) -> AppError:
    return AppError("invalid_manuscript", reason, 422)


def replace(items: list[s.Section], changes: list[s.Section]) -> list[s.Section]:
    index = {i.id: i for i in items}
    for i in changes:
        if i.id in index and index[i.id].kind != i.kind:
            raise invalid("The section type cannot change")
        index[i.id] = i
    return list(index.values())


def validate(items: list[s.Section]) -> None:
    index = {i.id: i for i in items}
    if (
        not items
        or items[0].kind != "brief"
        or sum(i.kind == "brief" for i in items) != 1
        or len(items) != len(index)
    ):
        raise invalid("Keep one story brief first and use unique section IDs")
    if (
        len(items) > 5000
        or sum(len(i.model_dump_json().encode()) for i in items) > 12_000_000
    ):
        raise invalid(
            "Manuscripts support up to 5,000 sections and 12 MB of structured text"
        )
    for i in items:
        if (
            i.id in i.links
            or not set(i.links) <= index.keys()
            or (
                i.timeline_id
                and (
                    i.timeline_id not in index
                    or index[i.timeline_id].kind != "timeline"
                    or i.timeline_id == i.id
                )
            )
        ):
            raise invalid("Remove references before deleting a linked section")
        parent = i.parent_id
        seen = {i.id}
        while parent:
            if (
                parent in seen
                or parent not in index
                or index[parent].kind != ("plot" if i.kind == "plot" else "chapter")
                or len(seen) > 20
            ):
                raise invalid(
                    "Choose a valid parent, or move its children before deleting it"
                )
            seen.add(parent)
            parent = index[parent].parent_id
