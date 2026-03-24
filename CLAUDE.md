# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

**OK (Organization Knowledge)** — A self-organizing AI memory for organizations. Captures institutional knowledge (context, narratives, decision history) and reconstructs it via natural language Q&A with source attribution. The core data model is an entity graph (people, projects, decisions, events) traversed for narrative reconstruction.

## Repository Structure

This is a monorepo with two main application directories plus planning/design artifacts:

- **`ok/backend/`** — Python 3.13+ / FastAPI async backend
- **`ok/frontend/`** — Next.js 16 / React 19 / TypeScript frontend
- **`_bmad-output/`** — Planning artifacts (PRD, architecture, epics, stories)
- **`design-artifacts/`** — WDS design system artifacts (product brief, trigger maps, UX scenarios, PRD)
- **`docs/`** — Research and competitive analysis documents

The frontend and backend are separate apps with their own git histories inside `ok/`. The root repo tracks the full project including planning docs.

## Commands

### Backend (`ok/backend/`)

```bash
# Install dependencies
uv sync

# Run API server
uv run uvicorn src.main:app --reload    # localhost:8000

# Run ARQ background worker
arq worker.WorkerSettings

# Lint & format
uv run ruff check src/
uv run ruff format --check src/

# Type check
uv run mypy src/

# Run all tests
uv run pytest tests/

# Run a single test file
uv run pytest tests/graph/test_extraction.py

# Run a single test
uv run pytest tests/graph/test_extraction.py::test_function_name -v

# Database migrations
uv run alembic upgrade head
uv run alembic revision --autogenerate -m "description"
```

### Frontend (`ok/frontend/`)

```bash
# Install dependencies
pnpm install

# Run dev server
pnpm dev                    # localhost:3000

# Lint
pnpm lint

# Type check
pnpm tsc --noEmit

# Run tests (Vitest + jsdom)
pnpm test
pnpm test -- src/features/canvas/components/query-input.test.tsx   # single file

# Generate API client from backend OpenAPI spec (requires backend running)
pnpm openapi-ts
```

## Architecture

### Backend Domain Modules

Each module under `ok/backend/src/` follows the pattern: `models.py` (SQLAlchemy), `schemas.py` (Pydantic), `service.py` (business logic), `router.py` (FastAPI endpoints), `exceptions.py`, `dependencies.py`, `tasks.py` (ARQ background jobs).

- **`core/`** — Config (pydantic-settings), database (async SQLAlchemy + asyncpg), middleware, security (Clerk JWT verification via JWKS), Redis, worker utilities
- **`auth/`** — Clerk webhook handling, user provisioning from auth events
- **`users/`** — User management endpoints (invite, role update, remove)
- **`ingestion/`** — Document upload, text extraction (PDF, DOCX, TXT), sanitization. Extractors in `extractors/` subpackage
- **`integrations/`** — OAuth framework and connectors (Slack, Google Drive, Gmail, Microsoft Email, Confluence) in `connectors/` subpackage. Token encryption via Fernet
- **`graph/`** — Entity graph: extraction (Claude API), embeddings (OpenAI), resolution/deduplication, traversal, service layer
- **`narrative/`** — Q&A: query classification, graph traversal + retrieval, narrative reconstruction (Claude API), SSE streaming

### Backend Key Patterns

- **Tenant isolation**: Every DB query is scoped by `org_id`. `get_scoped_session()` sets PostgreSQL RLS context via `SET app.current_org_id`
- **All API routes are versioned** under `/api/v1` via `api_v1_router` (except webhooks and user routes)
- **Background jobs**: ARQ with three queues (`default`, `priority`, `bulk`). Worker entry point: `worker.py`. Cron jobs handle integration syncs
- **Async throughout**: All DB operations use SQLAlchemy 2.0 async, asyncpg driver, async test fixtures
- **Tests use ASGI transport**: `httpx.AsyncClient` with `ASGITransport(app=app)`. Auth fixtures generate real RS256 JWTs with mocked JWKS verification

### Frontend Architecture

- **Next.js 16 App Router** with route groups: `(authenticated)/` wraps pages in `AppShell` layout
- **Auth**: Clerk in production, `DevAuthProvider` fallback when `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY` is placeholder — allows dev without Clerk setup
- **Feature modules** in `src/features/`: `canvas/` (Q&A interface, narrative viewer, streaming), `user-management/` (admin). Each has `components/`, `hooks/`, `types.ts`, `index.ts` barrel
- **State**: TanStack Query for server state, Zustand stores (`canvas-store`, `sidebar-store`, `theme-store`) for client state
- **UI**: shadcn/ui components in `src/components/ui/`, shared components in `src/components/shared/`
- **API client**: Auto-generated from FastAPI OpenAPI spec via `@hey-api/openapi-ts` into `src/lib/api/`
- **SSE streaming**: Vercel AI SDK v6 (`ai` + `@ai-sdk/react`) for narrative streaming

### CI

GitHub Actions workflows trigger on changes to their respective `ok/backend/**` or `ok/frontend/**` paths:
- **Backend CI**: ruff check, ruff format, mypy, pytest
- **Frontend CI**: eslint, tsc --noEmit, vitest

## Key Configuration

- Backend config: `ok/backend/src/core/config.py` (pydantic-settings, reads from `.env`)
- Backend env template: `ok/backend/.env.example`
- Frontend env template: `ok/frontend/.env.example`
- Ruff: configured in `pyproject.toml` — line-length 120, Python 3.13 target, select rules E/F/I/N/W/UP
- mypy: strict mode with pydantic plugin
- pytest: `asyncio_mode = "auto"` — no need for `@pytest.mark.asyncio`
- Vitest: jsdom environment, `@` alias maps to `./src`
- Alembic migrations: `ok/backend/alembic/versions/` with numeric prefixes (001_, 002_, etc.)

## BMAD Framework

This project uses the BMAD (BMad Agent-Driven) methodology for planning and implementation. Planning artifacts live in `_bmad-output/planning-artifacts/` and implementation stories in `_bmad-output/implementation-artifacts/`. The `_bmad/` directory contains BMAD agent configurations and skills. Use BMAD slash commands (e.g., `/bmad-help`, `/bmad-dev-story`) for structured workflows.
