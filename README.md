# Organization Knowledge (OK)

A self-organizing AI memory for organizations. OK captures the context, narratives, and history behind every decision — the institutional knowledge that currently lives in people's heads and vanishes when they leave. Ask any question about your organization and get a sourced narrative reconstructed from the collective memory.

## The Problem

Organizations don't lose *information* — they lose *context*. Why was this project started? Why was it killed? What does the CEO actually want? What did the team learn from that failed launch? This knowledge — the history and reasoning behind decisions — is the most valuable and the most fragile.

Wikis fail because they capture facts, not narratives. AI search tools (Glean, Copilot, ChatGPT Enterprise) retrieve documents, but documents don't contain the full story. When experts leave, the context they carried leaves with them — and no amount of documentation prevents it.

**OK's core insight:** Organizational knowledge is not facts to be stored — it's narratives to be reconstructed. The AI doesn't retrieve knowledge. The AI *is* the memory.

## How It Works

OK is built on a self-organizing AI memory that continuously ingests, connects, consolidates, and reconstructs institutional knowledge.

### Input: Structured Work History

Employees contribute structured inputs as part of their workflow:
- **Daily plans and work logs** — what you're working on, what you accomplished
- **Meeting notes** — decisions made, context discussed, action items
- **Q&A interactions** — questions asked within the app, answers provided

These mandatory structured inputs create a predictable, rich stream of data that the AI uses as its primary memory fuel. Third-party integrations (Slack, Jira, etc.) are supplementary data sources, not the foundation.

### Memory: Entity Graph

The AI organizes all inputs into an entity graph — people, projects, decisions, events, and goals as connected nodes. When someone asks "Why did we kill Project Atlas?", the AI doesn't keyword-search — it traverses the graph from Project Atlas through the people who worked on it, the meetings where it was discussed, the decisions that deprioritized it, and the leadership priorities at that time.

The AI maintains this graph through full-spectrum memory operations:
- **Merge & consolidate** — Repeated mentions across daily logs converge into a single evolving narrative
- **Version & layer** — New context stacks on top of existing memories, preserving history
- **Decay & prune** — Unreferenced memories fade; recent and frequently accessed stay strong
- **Contradiction resolution** — When inputs conflict, the AI flags or resolves based on recency, source authority, and corroboration

### Retrieval: Just Ask

The interface is radically simple: ask a question in natural language, get a narrative back. No browsing, no dashboards, no graph navigation. The AI does all the work of finding, connecting, and narrating.

Every answer includes **source attribution** — which daily logs, meeting notes, or interactions contributed to the narrative. The employee judges reliability based on the sources, not an algorithmic confidence score.

### The Flywheel

OK operates in two phases:

1. **Ignition** — Initial seeding requires deliberate effort: bulk imports from existing sources, establishing the daily log habit, building enough history for the AI to work with. This phase has real costs.

2. **Combustion** — Once enough structured history accumulates, the system becomes self-sustaining. Every daily log, every meeting note, every question asked enriches the memory. The more people use OK, the more complete the institutional narrative becomes.

The architecture is optimized for combustion. Ignition mechanisms are temporary scaffolding.

## Architecture

### Tech Stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 15 (App Router), React 19, TypeScript 5, Tailwind CSS 4 |
| Backend | Python, FastAPI (async), SQLAlchemy 2.0 async, Pydantic v2 |
| Database | Neon PostgreSQL (serverless) with pgvector for vector search |
| AI/LLM | Anthropic Claude API (memory operations, narrative reconstruction), OpenAI text-embedding-3-small (embeddings) |
| Auth | Clerk (multi-tenant organization management) |
| Background Jobs | ARQ (async Redis queue) via Railway add-on |
| Streaming | SSE via Vercel AI SDK v6 + fastapi-ai-sdk |
| State Management | TanStack Query (server state) + Zustand (client state) |
| Component Library | shadcn/ui |
| Deployment | Vercel (frontend), Railway (backend) |
| Monitoring | Sentry (errors), PostHog (analytics), structlog (logging) |

### Repository Structure

The project is split into two repositories:

**`ok-api/`** — Python/FastAPI backend organized by domain:
```
ok-api/src/
  chat/          # Chat endpoints, SSE streaming, Q&A interface
  memory/        # Entity graph operations, memory maintenance
  extraction/    # Knowledge extraction from structured inputs (Claude API)
  retrieval/     # Graph traversal, narrative reconstruction
  integrations/  # Supplementary data sources (Slack, etc.)
  admin/         # Admin endpoints, dashboard
  core/          # Auth, DB, config, middleware
```

**`ok-web/`** — Next.js/TypeScript frontend organized by feature:
```
ok-web/src/
  app/           # Next.js App Router pages/layouts
  components/    # Shared UI components (shadcn/ui)
  features/      # Feature modules (chat, daily-log, knowledge, admin)
  lib/           # API client, hooks, utilities
```

The OpenAPI spec auto-generated by FastAPI is the single source of truth — the TypeScript client is generated from it via `@hey-api/openapi-ts`.

### Key Architectural Decisions

- **Tenant isolation at the query layer** — Every database query is scoped by `org_id`. Enforced as an architectural primitive, not a feature.
- **Async memory operations** — Memory maintenance (merge, consolidate, decay) is decoupled from user-facing responses via ARQ background jobs. Q&A stays fast (< 2s), memory operations run asynchronously.
- **Entity graph as core data model** — People, projects, decisions, events stored as nodes with typed edges. Narrative reconstruction is graph traversal, not keyword search.
- **UUIDs everywhere** — All primary keys are UUIDs, never auto-incrementing integers.
- **Audit logging in the data access layer** — Cannot be bypassed.
- **Graceful degradation** — Failures degrade from edges inward: integrations -> memory maintenance -> Q&A interface.

## Features (MVP)

### Core Memory System
- **Daily Log & Meeting Notes** — Structured input forms for employees to capture work context
- **AI Memory Ingestion** — Automatic extraction of entities, relationships, and context from structured inputs
- **Entity Graph Construction** — AI builds and maintains a connected graph of people, projects, decisions, and events
- **Memory Maintenance** — Continuous merge, consolidation, decay, and contradiction resolution

### Q&A Interface
- **Natural Language Questions** — Ask anything about organizational history, decisions, and context
- **Narrative Reconstruction** — AI assembles coherent narratives by traversing the entity graph
- **Source Attribution** — Every answer shows which specific inputs contributed — who said it, when, in what context
- **Streaming Responses** — SSE-streamed answers via Vercel AI SDK

### Knowledge Quality
- **Answer Flagging** — Users can flag answers as wrong or outdated
- **Correction Capture** — Corrections feed back into the memory graph as high-priority signals
- **Knowledge Gap Identification** — Surfaces frequently asked but poorly answered topics

### Administration
- **Admin Dashboard** — Memory health, entity graph growth, usage metrics
- **Initial Seeding Tools** — Bulk import workflows for ignition phase
- **GDPR Deletion** — Full user data cascade deletion with anonymization
- **Audit Logging** — All data access events logged for compliance
- **Usage Metering** — Per-org tracking of queries, memory operations, and storage

## Epics

| Epic | Description |
|------|-------------|
| 1. Project Foundation & User Access | Scaffolding, database schema, entity graph model, Clerk auth, tenant isolation |
| 2. Structured Input & Memory Ingestion | Daily log UI, meeting notes, AI extraction pipeline, entity graph construction |
| 3. Q&A Interface & Narrative Reconstruction | Streaming chat, graph traversal, narrative assembly, source attribution |
| 4. Memory Maintenance | Merge/consolidation engine, decay/pruning, contradiction resolution, memory health monitoring |
| 5. Knowledge Quality & Self-Correction | Flagging, correction capture, gap identification, feedback loops into memory |
| 6. Administration, Compliance & Seeding | Admin dashboard, bulk import tools, retention policies, audit logs, GDPR, metering |

## Target Users

- **Knowledge Seekers** — New hires and team members who need the *context* behind decisions, not just the decisions themselves
- **Daily Contributors** — Every employee whose daily logs and meeting notes fuel the institutional memory
- **Engineering Managers** — Leaders who need visibility into knowledge health, coverage gaps, and onboarding effectiveness

## Success Metrics

| Metric | Target |
|--------|--------|
| Onboarding ramp time | 3 weeks -> 1 week |
| Time-to-context (new hire can explain "why" behind a decision) | < 5 minutes |
| Daily log completion rate | > 80% |
| Narrative accuracy (user-judged via source attribution) | > 80% |
| Daily active usage (pilot) | > 40% |
| Entity graph nodes per org (6-month) | 50,000+ |

## Development

### Prerequisites

- Node.js 20+ / pnpm (frontend)
- Python 3.12+ / UV (backend)
- PostgreSQL with pgvector extension (via Neon)
- Redis (via Railway add-on, for ARQ job queue)

### Getting Started

**Frontend:**
```bash
cd ok-web
pnpm install
pnpm dev          # starts on localhost:3000
```

**Backend:**
```bash
cd ok-api
uv sync
uv run uvicorn src.main:app --reload   # starts on localhost:8000
```

API docs available at `http://localhost:8000/docs` (Swagger UI).

### Environment Variables

Copy `.env.example` (backend) and `.env.local.example` (frontend) and fill in:
- Clerk API keys
- Neon PostgreSQL connection string
- Anthropic Claude API key
- OpenAI API key (for embeddings)
- Redis URL (for ARQ)

## Future Vision

- **Phase 2 (Months 4-6):** Knowledge graph visualization, expert discovery from entity graph, cross-team narrative surfacing
- **Phase 3 (Months 7-9):** Multi-team rollout, emergent taxonomy from graph structure, supplementary integrations (Jira, Drive)
- **Phase 4 (Months 10-12):** API platform, advanced analytics, proactive context surfacing ("You're starting a project similar to Atlas — here's what happened last time")
- **Long-term:** Predictive institutional intelligence, automated onboarding narratives, inter-organizational knowledge networks

## License

Proprietary. All rights reserved.
