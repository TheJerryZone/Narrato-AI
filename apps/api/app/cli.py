import argparse
import asyncio
import json
from pathlib import Path

from app.core.config import get_settings
from app.db.session import make_engine, make_session_factory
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


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("seed-dev")
    export = commands.add_parser("export-openapi")
    export.add_argument("path")
    arguments = parser.parse_args()

    if arguments.command == "seed-dev":
        asyncio.run(_seed_dev())
    elif arguments.command == "export-openapi":
        _export_openapi(arguments.path)


if __name__ == "__main__":
    main()
