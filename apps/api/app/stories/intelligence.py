from collections.abc import Awaitable, Callable
from typing import Any
from uuid import UUID

from pydantic import ValidationError

from app.ai.narrative import Checks, Outline, Response, generate
from app.ai.provider import LLMProvider
from app.ai.types import AIProviderError
from app.authz.catalog import PermissionKey as P
from app.core.errors import ConflictError, NotFoundError, ServiceUnavailableError
from app.models import AIWritingSession, StoryConsistencyReport, StorySuggestion
from app.stories.context import retrieve
from app.stories.schemas import Answer, Section, WritingRequest
from app.stories.service import Desk, invalid, replace, validate


def reading_order(items: list[Section]) -> list[Section]:
    children: dict[UUID | None, list[Section]] = {}
    for i in items:
        children.setdefault(i.parent_id, []).append(i)

    def walk(parent: UUID | None) -> list[Section]:
        return [item for i in children.get(parent, []) for item in (i, *walk(i.id))]

    return walk(None)


def scan(items: list[Section]) -> list[dict[str, Any]]:
    issues = []

    def report(area: str, body: str, solution: str, *refs: Section) -> None:
        if any(r.intentional.strip() for r in refs):
            return
        issues.append(
            dict(
                area=area,
                body=body,
                solution=solution,
                severity="low",
                evidence=[
                    dict(
                        id=str(i.id),
                        title=i.title,
                        excerpt=i.body[:220]
                        or i.description[:220]
                        or f"{i.style} · {i.moment}",
                    )
                    for i in refs
                ],
            )
        )

    seen: dict[str, Section] = {}
    last: dict[UUID | None, Section] = {}
    plots = [i for i in items if i.kind == "plot"]
    linked = {k for i in items for k in i.links}
    for i in items:
        if len(issues) >= 100:
            break
        if i.kind == "scene":
            body = " ".join(i.body.lower().split())
            if body and body in seen:
                report(
                    "Repetition",
                    "These scenes have identical prose.",
                    "Check for a duplicated scene or mark an intentional echo.",
                    seen[body],
                    i,
                )
            seen[body] = i
            if i.moment is not None and i.style.lower() in ("", "linear"):
                prev = last.get(i.timeline_id)
                if prev and prev.moment is not None and prev.moment > i.moment:
                    report(
                        "Chronology",
                        f"Linear sequence moves backwards from {prev.moment} to {i.moment}.",
                        "Check the dates or mark the shift as a flashback.",
                        prev,
                        i,
                    )
                last[i.timeline_id] = i
        if i.kind == "plot":
            if not i.resolution.strip():
                report(
                    "Resolution",
                    "No resolution recorded for this thread.",
                    "Plan a payoff or mark it as intentionally open.",
                    i,
                )
            if (
                len(plots) > 1
                and not i.links
                and i.id not in linked
                and not i.parent_id
                and not any(
                    p.parent_id == i.id
                    or (
                        p.id != i.id
                        and set(i.characters + i.events + i.locations)
                        & set(p.characters + p.events + p.locations)
                    )
                    for p in plots
                )
            ):
                report(
                    "Intersection",
                    "This thread has no shared cast, setting, events or links.",
                    "Tie a choice in this thread to another plot.",
                    i,
                )
    return issues


async def write(
    d: Desk,
    sid: UUID,
    req: WritingRequest,
    provider: LLMProvider | None,
    check_limits: Callable[[], Awaitable[None]],
) -> Answer:
    d.require(P.CONTENT_EDIT, P.CONTENT_REVIEW)
    await d.story(sid)
    b, v = await d.head(sid, req.branch_id, req.expected_version)
    if b.abandoned:
        raise ConflictError(message="Reopen this branch first")
    items = reading_order(await d.read(sid, v))
    focus = (
        next((i for i in items if i.id == req.item_id), None)
        if req.item_id
        else items[0]
    )
    if not focus:
        raise NotFoundError()
    if req.task == "alternative" and b.official:
        raise invalid("Explore alternatives on a separate branch")
    if req.selection and (
        req.task != "rewrite"
        or focus.body[req.start : req.start + len(req.selection)] != req.selection
    ):
        raise invalid("Select text from the saved revision")
    meta = dict(item_id=focus.id, author_id=d.actor, version_id=v.id)
    if provider:
        await check_limits()
    issues = scan(items) if req.task == "guardian" else []
    sources = []
    text = ""
    session_id = None
    if provider:
        context = await retrieve(d, v, items, focus, req)
        await d.db.commit()
        run = AIWritingSession(
            **meta,
            task=req.task,
            provider=provider.name,
            model=getattr(provider, "default_model", ""),
            direction=req.direction,
            usage={"sources": list(context.sources), "style": req.style},
        )
        try:
            result, out = await generate(provider, req, context.text)
            run.model = result.model
            run.usage = {
                **run.usage,
                "input": result.input_tokens,
                "output": result.output_tokens,
            }
            changes = []
            if isinstance(out, Checks):
                for f in out.issues:
                    refs = [
                        context.sources[x] for x in f.references if x in context.sources
                    ]
                    if (
                        not f.explanation.strip()
                        or not f.solution.strip()
                        or not any(
                            i
                            for i in items
                            if not i.intentional
                            and str(i.id) in f.references
                            and str(i.id) in context.sources
                        )
                    ):
                        continue
                    issues.append(
                        dict(
                            area=f.area,
                            severity=f.severity,
                            body=f.explanation,
                            solution=f.solution,
                            evidence=refs,
                        )
                    )
            elif isinstance(out, Outline):
                changes = [
                    Section(kind="beat", title=i.title, body=i.text) for i in out.beats
                ]
                text = "Proposed blueprint · " + str(len(changes)) + " beats"
            elif isinstance(out, Response):
                text = out.text.strip()
                if not text or "\x00" in text:
                    raise ValueError()
                sources = [
                    context.sources[k] for k in out.references if k in context.sources
                ]
                if req.task not in ("question", "impact", "connect"):
                    field = "dialogue" if req.task == "dialogue" else "body"
                    content = text
                    if req.task == "continue":
                        content = focus.body + "\n\n" + text
                    if req.selection:
                        content = (
                            focus.body[: req.start]
                            + text
                            + focus.body[req.start + len(req.selection) :]
                        )
                    changes = [
                        Section.model_validate({**focus.model_dump(), field: content})
                    ]
            if changes:
                validate(replace(items, changes))
        except (AIProviderError, ValidationError, ValueError) as exc:
            run.error = (
                exc.code if isinstance(exc, AIProviderError) else "invalid_output"
            )
            d.db.add(run)
            await d.db.commit()
            raise ServiceUnavailableError(
                "writing_failed",
                "The writing provider failed or returned unusable output. Nothing was applied.",
            ) from exc
        d.db.add(run)
        await d.db.flush()
        session_id = run.id
        if changes:
            d.db.add(
                StorySuggestion(
                    **meta,
                    session_id=run.id,
                    summary=f"AI · {req.task} · {focus.title}",
                    proposal=[i.model_dump(mode="json") for i in changes],
                )
            )
    elif req.task != "guardian":
        raise ServiceUnavailableError(
            "ai_unavailable", "Writing assistance is not configured"
        )
    for issue in issues:
        d.db.add(StoryConsistencyReport(**meta, session_id=session_id, **issue))
    if req.task in ("guardian", "voice"):
        text = f"{len(issues)} findings · " + (
            "rules and AI"
            if provider and req.task == "guardian"
            else "AI voice review"
            if provider
            else "rules only · AI unavailable"
        )
    await d.db.commit()
    return Answer(text=text, sources=sources, session_id=session_id)
