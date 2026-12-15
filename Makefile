.PHONY: dev-infra api-dev web-dev migrate seed test contracts check

dev-infra:
	docker compose up -d postgres redis

api-dev:
	cd apps/api && uv run uvicorn app.main:app --reload

web-dev:
	npm run dev -w @narrato/web

migrate:
	cd apps/api && uv run alembic upgrade head

seed:
	cd apps/api && uv run python -m app.cli seed-dev

test:
	cd apps/api && uv run pytest -q

contracts:
	cd apps/api && uv run python -m app.cli export-openapi ../../packages/contracts/openapi.json
	npm run generate -w @narrato/contracts

check:
	cd apps/api && uv run ruff check . && uv run ruff format --check . && uv run mypy app && uv run pytest -q
