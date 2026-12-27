import argparse
import asyncio
import json
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import update

from app.core.config import get_settings
from app.db.session import make_engine, make_session_factory
from app.models.publishing import Publication
from app.services.dev_seed import seed_development_data


async def _seed_dev() -> None:
    settings = get_settings()
    engine = make_engine(settings.database_url)
    try:
        session_factory = make_session_factory(engine)
        async with session_factory() as session:
            identifiers = await seed_development_data(session, settings.dev_user_email)
        print(json.dumps(identifiers, sort_keys=True))
    finally:
        await engine.dispose()


def _export_openapi(path: str) -> None:
    from app.main import app

    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(app.openapi(), indent=2) + "\n", encoding="utf-8")


async def _block(slug: str, blocked: bool) -> None:
    engine = make_engine(get_settings().database_url)
    try:
        async with make_session_factory(engine)() as session:
            found = await session.scalar(
                update(Publication)
                .where(Publication.slug == slug)
                .values(blocked_at=datetime.now(UTC) if blocked else None)
                .returning(Publication.title)
            )
            await session.commit()
    finally:
        await engine.dispose()
    if found is None:
        raise SystemExit(f"No publication has the slug {slug}")
    print(f"{'Blocked' if blocked else 'Unblocked'}: {found}")


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("seed-dev")
    export = commands.add_parser("export-openapi")
    export.add_argument("path")
    for name in ("block-publication", "unblock-publication"):
        commands.add_parser(name).add_argument("slug")
    arguments = parser.parse_args()

    if arguments.command == "seed-dev":
        asyncio.run(_seed_dev())
    elif arguments.command == "export-openapi":
        _export_openapi(arguments.path)
    else:
        asyncio.run(_block(arguments.slug, arguments.command == "block-publication"))


if __name__ == "__main__":
    main()
