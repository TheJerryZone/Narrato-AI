.PHONY: dev-infra api-dev web-dev web-check migrate seed test contracts check

dev-infra:
	docker compose up -d postgres redis mailpit

api-dev:
	cd apps/api && uv run --env-file .env uvicorn app.main:app --reload

web-dev:
	npm run dev -w @narrato/web

web-check:
	npm run typecheck -w @narrato/web && npm run lint -w @narrato/web && npm run test -w @narrato/web

migrate:
	cd apps/api && uv run --env-file .env alembic upgrade head

seed:
	cd apps/api && uv run --env-file .env python -m app.cli seed-dev

test:
	cd apps/api && uv run pytest -q

contracts:
	cd apps/api && uv run --env-file .env python -m app.cli export-openapi ../../packages/contracts/openapi.json
	npm run generate -w @narrato/contracts

check:
	cd apps/api && uv run ruff check . && uv run ruff format --check . && uv run mypy app && uv run pytest -q
