# Narrato

Narrato is a B2B workspace for building and stewarding story universes and intellectual property.
It brings world foundations, creative workflows, and team context into one focused platform.

## Architecture

The Next.js application renders the workspace on the server and calls the FastAPI service through a server-only backend-for-frontend. API request and response types come from the generated `@narrato/contracts` package. PostgreSQL with pgvector stores application data, Redis supports rate limits, and Mailpit captures local email.

```text
.
├── apps/
│   ├── api/                 FastAPI service, migrations, and tests
│   ├── web/                 Next.js App Router application
├── packages/
│   └── contracts/           Exported OpenAPI schema and generated TypeScript types
├── _/                       Legacy create.xyz comic prototype (web + mobile)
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

From the repository root, copy the local environment examples and start PostgreSQL, Redis, and Mailpit:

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

Copy the root environment file, build the API and web images, start the data services and Mailpit, then migrate and seed through the API image:

```sh
cp .env.example .env
docker compose build api web
docker compose up -d postgres redis mailpit
docker compose run --rm api uv run alembic upgrade head
docker compose run --rm api uv run python -m app.cli seed-dev
docker compose up -d api web
```

The web application is available at [http://localhost:3000](http://localhost:3000), the API at [http://localhost:8000](http://localhost:8000), interactive API documentation at [http://localhost:8000/docs](http://localhost:8000/docs), and the Mailpit inbox at [http://localhost:8025](http://localhost:8025). SMTP is available on port 1025. Compose binds published ports to loopback; PostgreSQL is on 5433 and Redis is on 6380.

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
| Compose | `POSTGRES_USER` | Local PostgreSQL user |
| Compose | `POSTGRES_PASSWORD` | Local PostgreSQL password; replace outside local development |
| Compose | `POSTGRES_DB` | Local PostgreSQL database |
| Compose | `POSTGRES_PORT` | Loopback-published PostgreSQL port |
| Compose | `REDIS_PORT` | Loopback-published Redis port |
| Compose | `MAILPIT_SMTP_PORT` | Loopback-published local SMTP port |
| Compose | `MAILPIT_UI_PORT` | Loopback-published Mailpit web UI port |
| API | `APP_ENV` | Runtime environment: development, test, or production |
| API | `LOG_LEVEL` | Structured log level |
| API | `DATABASE_URL` | PostgreSQL connection URL; required |
| API | `REDIS_URL` | Optional Redis connection URL |
| API | `CORS_ALLOWED_ORIGINS` | Comma-separated browser origins |
| API | `AUTH_MODE` | `session` for password-based sessions or `development` for the local identity |
| API | `DEV_USER_EMAIL` | Email for the seeded development identity |
| API | `WEB_APP_URL` | Base URL used in verification, reset, and invitation links |
| API | `EMAIL_BACKEND` | `smtp` or `disabled` |
| API | `SMTP_HOST` | SMTP host; required when `EMAIL_BACKEND=smtp` |
| API | `SMTP_PORT` | SMTP port |
| API | `SMTP_USERNAME` | Optional SMTP username |
| API | `SMTP_PASSWORD` | Optional SMTP password |
| API | `SMTP_STARTTLS` | Whether to upgrade SMTP with STARTTLS |
| API | `EMAIL_FROM` | Sender shown on outgoing email |
| API | `SESSION_IDLE_HOURS` | Idle lifetime for non-remembered sessions |
| API | `SESSION_ABSOLUTE_HOURS` | Absolute lifetime for non-remembered sessions |
| API | `SESSION_REMEMBER_DAYS` | Idle and absolute lifetime for remembered sessions |
| API | `STORAGE_BACKEND` | `local` or `s3` |
| API | `STORAGE_LOCAL_ROOT` | Local asset storage directory |
| API | `S3_BUCKET` | Required when the S3 storage backend is enabled |
| API | `S3_ENDPOINT_URL` | Optional S3-compatible endpoint, such as MinIO or R2 |
| API | `S3_REGION` | Optional S3 region |
| API | `S3_ACCESS_KEY_ID` | Optional S3 access key |
| API | `S3_SECRET_ACCESS_KEY` | Optional S3 secret key |
| API | `AI_DEFAULT_PROVIDER` | Set to `gemini` to enable AI features; they report as unavailable when unset |
| API | `GEMINI_API_KEY` | Required when the Gemini provider is selected |
| API | `GEMINI_MODEL` | Optional text model |
| API | `GEMINI_IMAGE_MODEL` | Optional image model; the key needs image quota |
| Web | `NARRATO_API_URL` | Server-only API base URL; `http://localhost:8000` locally and `http://api:8000` in Compose |

The root `.env` configures Compose's PostgreSQL credentials and database plus PostgreSQL, Redis, and Mailpit ports. Keep local `.env` files untracked and do not put secrets in browser-visible variables.

The API trusts `X-Narrato-Client-IP` and `X-Narrato-Client-User-Agent` when present. Do not expose the API publicly without a trusted proxy that strips client-supplied copies and sets these headers itself.

## Current status

- Sign-in, organizations, RBAC, invitations, the Universe Architect, Character Intelligence, the Narrative Studio, Visual Production Studio, Motion Studio, Sound Studio and Publishing are available in the API and web app.
- Gemini is the only AI provider. AI output stays a proposal until someone approves it.
- Image and video generation have not succeeded against the live provider, because the key used had no quota for either. Reference uploads work without it.
- Voice profiles and dialogue are text only.
- The S3 backend has not been tested against a real bucket.
- Standalone canon intelligence, simulation, studio management, IP expansion and general analytics workflows are not available yet.

## Narrative Studio

Open **Narrative Studio** or select it inside a universe. Choose **New story** to create a brief or import UTF-8 text, Markdown, Fountain text or a Narrato story JSON export. The file picker accepts up to 10 MiB. Use structured JSON to preserve the full working cut, including non-manuscript material. Referenced universe entities must exist in the destination. Universe export and story export are separate.

- Each branch has its own ordered manifest of immutable section revisions. Autosaves write a changed section, not a second copy of every chapter. A stale branch version returns 409: download the unsaved draft before reloading. Checkpoints and restored revisions never erase older cuts.
- Author and co-writer use the existing Writer role. Reviewers can discuss and propose edits. Approval and promotion require `content.approve`. A new edit is a draft, not an inherited sign-off. Collaboration is asynchronous.
- Writing assistance uses the configured text provider. Each brief controls the excerpt budget (2,000–24,000 approximate tokens, estimated at three characters per token; instructions and selection are separate). Context is selective, not an exhaustive audit. The Guardian can check chronology, repeated scenes and plot links without a provider.
- The writing workspace is plain text. Markdown and Fountain downloads use a heading/scene subset, not a full typesetting or publishing pipeline. Append a chosen ending as a scene to include it in the manuscript. Revision logs and individual snapshots download separately.

## Visual Production Studio

Open **Visual Production Studio** from Systems or a universe. Choose **New visual project**. Projects can be independent of a story, but always use the access boundary of a universe. Selecting a story pins its current official version. Changes and restores create new cuts via **Save cut**. When another editor wins a save, download the draft before discarding it to reload the latest cut.

- **Storyboard:** plan manually or request an adaptation of selected text. The AI returns editable proposals; accepting them only appends to the local draft. The original manuscript does not change.
- **Identity Lock:** assign approved Visual Lab references to timeline ranges. Explicit panel overrides win, then matching ranges, then an undated default. An attachment is guidance, not a guarantee of identity.
- **Frame Generator:** the API claims PostgreSQL jobs asynchronously when the image provider is configured. Use the same provider/model and shared asset storage across API replicas. Transient provider failures retry once; quota failures do not. A take stays private to the project until review. Approving adds it to the universe asset library, not the panel. Placement, saving and locking are separate actions. Uploaded artwork works without AI.
- **Canvas:** use the layer inspector or drag and resize directly. The reader and exports use the same Canvas 2D renderer. Webtoons are continuous sheets exported in slices. Red guides indicate lettering overflow, which must be corrected before export. Layer locks prevent accidental direct edits; the server enforces artwork approval locks. Active cut assets cannot be deleted. Back up storage and PostgreSQL together; historical versions do not duplicate asset bytes.
- **Outputs:** export on the client in PNG, JPEG or raster PDF. Full-project packages include JSON, originals, page renders and storyboard sheets. Downloaded archives are not database backups. Verify the result against the target publication's own specifications. External provider use sends selected excerpts and, for image operations, reference artwork. Review your studio’s content policy before enabling it.

## Motion Studio

Open **Motion Studio** from Systems or a universe. An animation can use a story, a visual production's panels, or neither. Each **Save** creates a new version; older ones can be loaded as a draft.

- **Rendering needs `ffmpeg` on the API host.** Captions in Japanese, Chinese and Korean also need `fonts-noto-cjk`. The API image installs both. Set `MOTION_WORKERS=false` to run an API process without render and generation workers.
- **Preview and export share their motion rules.** `apps/web/src/components/motion/stage.ts` mirrors `apps/api/app/motion/compose.py`. Change them together.
- **Limits:** timelines run up to ten minutes. Video and audio uploads are up to 60 MiB. GIF exports are silent, up to 30 seconds and 480p.
- **Artwork motion** moves whole drawings or soft-edged regions. There is no skeletal rigging or frame-by-frame drawing.
- **Generated takes** use the Gemini Interactions API and wait for approval. Approving adds the file to universe assets without changing the timeline.
- **Motion Guardian** samples up to eight frames per clip, so it can miss problems between them.
- **Voice and lip-sync** are not connected. Captions store speaker, line and timing.

## Sound Studio

Open **Sound Studio** from Systems or a universe. Import a scene's lines, give each speaker a voice, record and approve lines, then arrange dialogue, effects and music and send the result to an animation or export it.

- **Voices use Gemini TTS** (`GEMINI_SPEECH_MODEL`) and need the same key as the other AI features. Lines record one at a time. Short rate limits are retried automatically; an exhausted quota fails the recording with the reason.
- **Recordings need `content.approve`** before they can go on the timeline. Approved ones become universe assets, so re-recording one line never changes another.
- **Built-in effects** are synthesised with `ffmpeg`, not recorded.
- **Not included:** voice cloning, lip-sync, AI music, dubbing and mastering.

## Legacy prototype

The earlier comic prototype remains under [`_/`](./_/) and is separate from the Narrato platform. Its existing PDF examples are [Guardian by Day, Savior by Night](./Guardian_by_Day,_Savior_by_Night.pdf), [Narrato presentation](./Narrato_PPT.pdf), and [Webbed in Shadows](./Webbed_in_shadows.pdf).

## Publishing and reading

Open **Publishing** from Systems. A publication holds chapters or episodes, optionally grouped by volume or season. Each chapter keeps versions that are frozen copies of story text, rendered pages or a finished MP4. Later studio edits never change them.

- **Releasing needs `content.approve`.** A chapter and its publication are released separately. Replacing a live version or editing a live publication must be confirmed. A release time in the future needs no worker: access is checked on every read.
- **Readers** use `/discover`, `/read/{slug}` and `/creators/{handle}` without an account. `/register?as=reader` creates an account without a studio, for `/library`, bookmarks, likes, comments and follows. Commenting and invitations need a confirmed email.
- **Analytics** count one view per reader, chapter and UTC day after two seconds on the page. Signed-out readers are told apart by the `narrato_reader` cookie. Team members are not counted.
- **Paid work has no checkout.** `content_entitlements` records who may open it, and studios add rows by email. A payment provider would write to the same table.
- **Downloads:** EPUB, PDF, CBZ, image ZIP, MP4 and MP3. CBR is not supported. Nothing is sent to other publishing platforms.
- **Moderation:** studios handle comments and reports on their own work. To block a publication across Narrato, run `python -m app.cli block-publication <slug>` on the API host, and `unblock-publication` to undo it.
