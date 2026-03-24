# OK (Organization Knowledge)

A self-organizing AI institutional memory system for enterprises.

## Project Structure

```
ok/
├── frontend/    # Next.js 16 + TypeScript + Tailwind CSS v4
├── backend/     # Python 3.13 + FastAPI
└── .github/     # CI/CD workflows
```

## Prerequisites

- Node.js 20.9+
- pnpm 10+
- Python 3.13
- uv (Python package manager)
- Redis (local instance or Docker)

## Getting Started

### Frontend

```bash
cd frontend
pnpm install
pnpm dev
# Runs on http://localhost:3000
```

### Backend

```bash
cd backend
uv sync
uv run uvicorn src.main:app --reload
# Runs on http://localhost:8000
# API docs at http://localhost:8000/docs
```

### API Client Generation

```bash
cd frontend
pnpm openapi-ts
# Regenerates TypeScript client from backend OpenAPI spec
```

## Environment Setup

Copy `.env.example` to `.env` in both `frontend/` and `backend/` directories and fill in the required values.
