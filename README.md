# Narrato

Narrato is a B2B workspace for building and stewarding story universes and intellectual property.
It brings world foundations, creative workflows, and team context into one focused platform.

## Architecture

The Next.js application renders the workspace on the server and calls the FastAPI service through a server-only backend-for-frontend. API request and response types come from the generated `@narrato/contracts` package. PostgreSQL with pgvector stores application data, while Redis is available for service infrastructure.

```text
.
├── apps/
│   ├── api/                 FastAPI service, migrations, and tests
│   ├── web/                 Next.js App Router application
│   └── mobile/              Existing mobile prototype
├── packages/
│   └── contracts/           Exported OpenAPI schema and generated TypeScript types
├── _/                       Legacy create.xyz comic prototype
├── docker-compose.yml
├── Makefile
├── package.json
└── .github/workflows/ci.yml
```

## Technology stack

| Layer | Technology |
| --- | --- |
| Web | Next.js 16 App Router, React 19, TypeScript, Tailwind CSS v4 |
| API | Python 3.12, FastAPI, Pydantic, SQLAlchemy async |
| Contracts | OpenAPI, `openapi-typescript`, `openapi-fetch` |
| Database | PostgreSQL 16 with pgvector |
| Cache and services | Redis 7; local or S3-compatible asset storage |
| Quality | Ruff, mypy, pytest, ESLint, Vitest |
| Local infrastructure | Docker Compose |

## Prerequisites

- Node.js 24 and npm
- Python 3.12 managed by `uv`
- Docker Engine and Docker Compose v2
- Git

## Run locally

From the repository root, copy the local environment examples and start PostgreSQL and Redis:

```sh
cp .env.example .env
cp apps/api/.env.example apps/api/.env
cp apps/web/.env.example apps/web/.env.local
make dev-infra
```

Install the API environment, migrate the database, and create the development identity:

```sh
cd apps/api && uv sync
cd ../..
make migrate
make seed
```

Run the API in the first terminal and leave it running:

```sh
make api-dev
```

In a second terminal at the repository root, install the web workspace and start Next.js:

```sh
npm install
make web-dev
```

Open [http://localhost:3000](http://localhost:3000) for Narrato and [http://localhost:8000/docs](http://localhost:8000/docs) for the API documentation.

## Run with Docker Compose

Copy the root environment file, build the API and web images, start the data services, then migrate and seed through the API image:

```sh
cp .env.example .env
docker compose build api web
docker compose up -d postgres redis
docker compose run --rm api uv run alembic upgrade head
docker compose run --rm api uv run python -m app.cli seed-dev
docker compose up -d api web
```

The web application is available at [http://localhost:3000](http://localhost:3000), the API at [http://localhost:8000](http://localhost:8000), and the interactive API documentation at [http://localhost:8000/docs](http://localhost:8000/docs). Compose maps PostgreSQL to port 5433 and Redis to port 6380 to avoid the default host ports.

## Checks and tests

Start the Compose data services before API tests. The API test suite uses a separate `narrato_test` database.

```sh
cd apps/api
uv run ruff check .
uv run ruff format --check .
uv run mypy app
uv run pytest -q
cd ../..

npm run web:check
npm run web:build
npm run contracts:generate
git diff --exit-code -- packages/contracts/openapi.json packages/contracts/src/schema.d.ts
docker compose build api web
```

`make check` runs the API checks. `make test` runs API tests, `make web-check` runs web typecheck, lint, and unit tests, and `make contracts` regenerates the OpenAPI schema and TypeScript types.

## Environment variables

| Service | Variable | Purpose |
| --- | --- | --- |
| API | `APP_ENV` | Runtime environment: development, test, or production |
| API | `LOG_LEVEL` | Structured log level |
| API | `DATABASE_URL` | PostgreSQL connection URL; required |
| API | `REDIS_URL` | Optional Redis connection URL |
| API | `CORS_ALLOWED_ORIGINS` | Comma-separated browser origins |
| API | `AUTH_MODE` | `development` for the local identity or `disabled` |
| API | `DEV_USER_EMAIL` | Email for the seeded development identity |
| API | `STORAGE_BACKEND` | `local` or `s3` |
| API | `STORAGE_LOCAL_ROOT` | Local asset storage directory |
| API | `S3_BUCKET` | Required when the S3 storage backend is enabled |
| API | `S3_ENDPOINT_URL` | Optional S3-compatible endpoint, such as MinIO or R2 |
| API | `S3_REGION` | Optional S3 region |
| API | `S3_ACCESS_KEY_ID` | Optional S3 access key |
| API | `S3_SECRET_ACCESS_KEY` | Optional S3 secret key |
| API | `AI_DEFAULT_PROVIDER` | Optional provider registry selection; no provider is wired yet |
| Web | `NARRATO_API_URL` | Server-only API base URL; `http://localhost:8000` locally and `http://api:8000` in Compose |

The root `.env` configures Compose's `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_PORT`, and `REDIS_PORT`. Keep local `.env` files untracked and do not put secrets in browser-visible variables.

## Current status

- Development identity only; no real authentication yet.
- No AI provider is wired.
- The S3 backend has not been tested against a real bucket.
- Characters, story drafting, canon intelligence, multiverse, simulation, studio, IP expansion, and analytics workflows are not available yet.

## Legacy prototype

The earlier comic prototype remains under [`_/`](./_/) and is separate from the Narrato platform. Its existing PDF examples are [Guardian by Day, Savior by Night](./Guardian_by_Day,_Savior_by_Night.pdf), [Narrato presentation](./Narrato_PPT.pdf), and [Webbed in Shadows](./Webbed_in_shadows.pdf).
