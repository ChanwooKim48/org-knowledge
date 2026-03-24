# OK — Organization Knowledge

Your organization's memory, powered by AI. Upload documents, meeting notes, and work logs — then ask any question and get a sourced narrative answer.

> Organizations don't lose *information* — they lose *context*.
> Why was this project started? What did the team learn from that failed launch? What does the CDO actually want?
> OK captures these narratives before they vanish.

---

## Ask a question, get the full story

Just type a question in plain language. OK reconstructs a narrative from everything your team has shared — meeting notes, Slack threads, work journals, decisions.

<p align="center">
  <img src="docs/images/query-response.png" alt="Ask OK about project status and get a narrative answer with source attribution" width="800" />
</p>

Every answer includes:
- **Source attribution** — see exactly which documents and people contributed to the answer
- **Follow-up suggestions** — dig deeper with one click ("Who was involved?", "What happened after this decision?")
- **Copy / Share / Correct** — share answers with your team, or correct the AI when it's wrong

---

## See how knowledge connects

OK automatically extracts people, projects, decisions, and events from your documents and maps the relationships between them.

<p align="center">
  <img src="docs/images/knowledge-graph.png" alt="Interactive knowledge graph showing entities and relationships" width="800" />
</p>

- **31 entities, 76 relationships** extracted automatically from team documents
- Filter by type — Person, Project, Decision, Event
- Search and explore to understand how work connects across your organization

---

## How it works

```
┌─────────────┐     ┌──────────────────┐     ┌─────────────────┐
│   Upload     │     │   AI extracts    │     │   Ask anything  │
│  documents,  │ ──▶ │  entities &      │ ──▶ │  in natural     │
│  notes, logs │     │  relationships   │     │  language        │
└─────────────┘     └──────────────────┘     └─────────────────┘
```

1. **Feed it your team's work** — meeting notes, Slack conversations, daily logs, OKRs, project docs
2. **AI builds the knowledge graph** — extracts people, projects, decisions, and events, then connects them
3. **Ask anything** — the AI traverses the graph and reconstructs a narrative with full source attribution

The more your team contributes, the richer the answers become.

---

## What you can ask

| Question | What OK does |
|----------|-------------|
| "What's the status of the morning brief project?" | Traces project timelines, meeting decisions, and team assignments |
| "Why did we decide to use streaming responses?" | Finds the meeting where it was discussed, who proposed it, and the reasoning |
| "What is Kim working on this week?" | Aggregates work logs, meeting participation, and project assignments |
| "What happened at the CDO meeting?" | Reconstructs the narrative from notes, Slack threads, and follow-up actions |

---

## Key features

### For everyone
- **Natural language Q&A** — no need to learn a query language or browse folders
- **Source attribution** — every claim links back to the original document and author
- **Streaming responses** — answers start appearing immediately via SSE
- **Correction feedback** — flag wrong answers to improve the AI's memory over time

### For admins
- **Knowledge graph explorer** — visualize and search entity relationships
- **Document ingestion** — upload PDFs, DOCX, or connect Slack, Google Drive, Confluence
- **Tenant isolation** — each organization's data is fully separated at the database level
- **GDPR deletion** — full cascade deletion with anonymization

---

## Tech stack

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js 16, React 19, TypeScript, Tailwind CSS, shadcn/ui |
| Backend | Python 3.13+, FastAPI (async), SQLAlchemy 2.0, Pydantic v2 |
| Database | PostgreSQL with pgvector |
| AI | Claude API (narrative reconstruction), OpenAI (embeddings) |
| Auth | Clerk (multi-tenant) |
| Streaming | Vercel AI SDK v6 + SSE |

---

## Development

```bash
# Backend
cd ok/backend
uv sync
uv run uvicorn src.main:app --reload    # localhost:8000

# Frontend
cd ok/frontend
pnpm install
pnpm dev                                # localhost:3000
```

Copy `.env.example` files in both `ok/backend/` and `ok/frontend/` and fill in your API keys.

---

## License

Proprietary. All rights reserved.
