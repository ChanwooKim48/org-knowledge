# Knowledge Graph Architecture — Gap Analysis & Improvement Proposals

**Author:** Hanwha
**Date:** 2026-03-24
**Classification:** Internal — Engineering Strategy
**Reference:** Enterprise Knowledge Graph Specification (Glean-Inspired), March 2026

---

## Executive Summary

This document compares OK's current knowledge graph implementation against a production-grade enterprise knowledge graph (EKG) specification modeled after Glean's architecture. It identifies architectural gaps, evaluates strategic advantages, and proposes 10 concrete improvements prioritized by impact-to-effort ratio.

OK and the enterprise EKG solve different problems. OK reconstructs narratives from organizational memory — synthesizing prose with source attribution. The EKG optimizes document retrieval — ranking and returning the right file. OK's LLM-first extraction, narrative synthesis, adaptive depth classification, and conversation threading are genuine product advantages. The EKG's hybrid search, multi-signal ranking, document-level permissions, and feedback loops represent engineering techniques that would make OK significantly better at what it already does.

The 10 proposed improvements target three objectives:
1. **Retrieval quality** — Replace crude keyword matching with scored, ranked hybrid search
2. **Scale readiness** — Fix O(n²) entity resolution before hitting 50K-entity target
3. **Enterprise readiness** — Add source-level permission checking and user feedback collection

---

## Reference Architecture Summary

The enterprise EKG specification describes a system with the following capabilities:

| Layer | Specification |
|---|---|
| **Data model** | Labeled property graph. 10+ entity types (Person, Team, Document, Message, Ticket, Project, Customer, Product, Code Entity, Event). Personal graph per user for work context and expertise. |
| **Ingestion** | 100+ connectors. Real-time CDC/webhooks. Apache Kafka + Flink streaming pipeline. NLP-based NER extraction. ML identity resolution with blocking strategies. |
| **Search** | Three-way hybrid: dense vectors + BM25/SPLADE sparse + graph traversal. Reciprocal Rank Fusion (RRF). Cross-encoder BERT reranking. 20+ ranking signals (PageRank, clickboost, freshness, department affinity, acronym/synonym expansion). |
| **RAG** | Pluggable LLMs. Multi-hop reasoning via query decomposition. Per-claim citation with source links. Agentic workflows. |
| **Security** | ReBAC + RBAC + ABAC. Document-level ACLs synced in real-time from source systems. Per-user permission graph evaluation at query time. SOC 2 / ISO 27001. |
| **Learning** | Click-through, dwell time, query reformulations, thumbs up/down. Monthly embedding fine-tuning. Bi-weekly ranking model retraining. |
| **Scale** | Billions of nodes/edges. <200ms p50 search. 99.9% SLA. Multi-AZ Kubernetes. |

---

## Current State Assessment — OK Knowledge Graph

### Data Model

| Component | Implementation |
|---|---|
| Storage | PostgreSQL adjacency list: `entities` table + `relationships` table + `entity_sources` junction |
| Entity types | 4: `person`, `project`, `decision`, `event` (StrEnum in `src/graph/models.py`) |
| Relationship types | 10: `participated_in`, `decided`, `owns`, `relates_to`, `mentioned_in`, `reported_to`, `collaborated_on`, `approved`, `created`, `assigned_to` |
| Entity properties | name, description, JSONB properties, Vector(1536) embedding, confidence_score (0-1), first_seen_at, last_seen_at, merged_into_id (soft-delete) |
| Relationship properties | source_entity_id, target_entity_id, relationship_type, JSONB properties, confidence_score |
| Provenance | `entity_sources` junction links entities to originating `ingestion_sources` records |
| Deduplication | `pending_resolutions` table for flagged duplicate pairs awaiting admin review |
| Personal graph | None |
| Graph algorithms | None (no PageRank, no centrality, no clustering) |

### Ingestion Pipeline

| Component | Implementation |
|---|---|
| Connectors | 5: Slack, Google Drive, Gmail, Microsoft Email, Confluence |
| Pipeline architecture | Batch: ARQ cron jobs (Slack 5min, Drive/Confluence 15min, Email 10min) |
| Extraction | LLM-based: Claude 3.5 Haiku via Anthropic `tool_use` with structured JSON schema |
| Sanitization | Two-layer: regex injection stripping + XML escaping (Layer 1), `<user_content>` tag isolation (Layer 2) |
| Identity resolution | Exact case-insensitive name match + embedding cosine similarity. Combined score: 0.5×name + 0.5×vector. Auto-merge >0.9, flag 0.7-0.9, skip <0.7 |
| Resolution scalability | O(n²) pairwise comparison within each entity type — loads all entities into memory |
| Content limits | 100K chars per extraction call, 50MB per upload, 10MB Drive files, 5MB emails |

### Retrieval

| Component | Implementation |
|---|---|
| Vector search | pgvector cosine distance on `entities.embedding` (1536-dim, OpenAI text-embedding-3-small) |
| Keyword search | `ILIKE` substring matching on `Entity.name` only. No stemming, no ranking, no description/content search |
| Result fusion | Set union with entity ID deduplication. No scoring. Vector results first, keyword results appended |
| Graph traversal | Iterative BFS (hop-by-hop SQL queries) + single recursive CTE (`traverse_neighbors_adaptive`) |
| Reranking | None |
| Ranking signals | None (no PageRank, no popularity, no freshness, no personalization) |
| Query expansion | None |
| Temporal reasoning | Stores timestamps, never queries them |

### RAG / Narrative Generation

| Component | Implementation |
|---|---|
| LLM | Claude Sonnet 4 (`claude-sonnet-4-20250514`) |
| Output | Synthesized narrative prose with inline citations [1], [2], [3] |
| Depth modes | 3: quick (top_k=10, 1 hop, 512 tokens), standard (25, 2, 2048), deep (50, 3, 4096) |
| Classification | Heuristic regex — keyword patterns + word count. No LLM call |
| Conversation | Thread support with 5-exchange history carry-forward. Deep mode expands entity context from prior responses |
| Streaming | SSE via Vercel AI SDK UI Message Stream v1 protocol |
| Caching | Redis SHA256(query+entity_ids), 1hr TTL. Skipped for threaded follow-ups |
| Rate limiting | 10 req/min per org, Redis sliding window |

### Security

| Component | Implementation |
|---|---|
| Tenant isolation | PostgreSQL RLS via `SET app.current_org_id` per session. All models inherit `OrgScopedBase` with org_id FK |
| Authentication | Clerk JWT (RS256 via JWKS endpoint). Dev mode auto-creates org/user |
| Authorization | RBAC: owner (3) > admin (2) > member (1). Database role is authoritative, not JWT |
| Document ACLs | None — org-level isolation only. All members see everything |
| Token storage | Fernet AES-256 encryption at rest |
| Audit | Structured logging with org_id, user_id, request_id via structlog |

### Learning & Improvement

| Component | Implementation |
|---|---|
| User feedback | None collected |
| Click tracking | None |
| Model retraining | None |
| Graph refinement | Entity resolution only (on-demand or cron) |

---

## Gap Analysis

### Dimension 1: Data Model

| Aspect | OK | Enterprise EKG | Gap Severity |
|---|---|---|---|
| Entity types | 4 | 10+ | **MEDIUM** — missing team, document, ticket, customer |
| Relationship richness | 10 typed strings | 12+ with weighted edges and property maps | LOW |
| Personal graph | None | Per-user layer with expertise, recency, task inference | MEDIUM |
| Graph algorithms | None | PageRank, centrality, community detection | MEDIUM |
| Graph storage | PostgreSQL adjacency list | Dedicated graph DB (Neo4j/Neptune) | **LOW at 50K scale** — PostgreSQL adequate |

**Assessment:** The 4 entity types are the main limitation. "Team/department" and "document/artifact" are among the most commonly referenced organizational concepts. PostgreSQL adjacency list is adequate at target scale.

### Dimension 2: Ingestion

| Aspect | OK | Enterprise EKG | Gap Severity |
|---|---|---|---|
| Connector count | 5 | 100+ | Expected for stage |
| Pipeline model | Batch (ARQ cron) | Streaming (Kafka + Flink) | LOW — batch acceptable at scale |
| Extraction method | LLM tool_use (Haiku) | Fine-tuned NER + separate relation extraction | **OK is superior** — see Advantages |
| Identity resolution | O(n²) within type | ML blocking + ANN indices | **HIGH at scale** — breaks at 50K |
| Freshness | 5-60 min (polling) | <5 min (webhooks + CDC) | LOW-MEDIUM |

**Assessment:** LLM-based extraction is a strategic advantage. O(n²) resolution is the critical scaling risk.

### Dimension 3: Retrieval — THE BIGGEST GAP

| Aspect | OK | Enterprise EKG | Gap Severity |
|---|---|---|---|
| Lexical search | ILIKE substring on name only | BM25/SPLADE with stemming, stop-words, term frequency | **CRITICAL** |
| Result fusion | Set union, no scoring | RRF with learned weights | **HIGH** |
| Reranking | None | Cross-encoder BERT | **HIGH** |
| Ranking signals | 0 signals | 20+ signals | HIGH |
| Query expansion | None | Acronym/synonym expansion | MEDIUM |
| Temporal filtering | None | Date-aware queries with freshness decay | MEDIUM |

**Assessment:** Retrieval is the weakest layer. ILIKE substring matching has no relevance ranking, no stemming, searches only entity names (not descriptions or content), and returns binary match/no-match. The set-union fusion loses vector ordering when keyword results are appended. The LLM receives context in effectively random order, wasting tokens on irrelevant entities.

### Dimension 4: RAG / Generation

| Aspect | OK | Enterprise EKG | Gap Severity |
|---|---|---|---|
| Output quality | Narrative synthesis with citations | Document links + AI summary | **OK is superior** |
| Adaptive depth | 3 modes with heuristic classification | Single mode | **OK is superior** |
| Conversation | Thread support with context carry-forward | Typically stateless | **OK is superior** |
| Multi-hop reasoning | Graph traversal expands context | Query decomposition + chain-of-thought | LOW |
| Source filtering | All linked sources included | Relevance-filtered top-K | HIGH — context pollution risk |

**Assessment:** OK's RAG layer is a product strength. Source relevance filtering is the main gap.

### Dimension 5: Security

| Aspect | OK | Enterprise EKG | Gap Severity |
|---|---|---|---|
| Tenant isolation | PostgreSQL RLS | Dedicated VPC | LOW — RLS adequate |
| Access control | Org-level RBAC | Document-level ReBAC + RBAC + ABAC | **HIGH for enterprise sales** |
| Permission sync | None | Real-time from source ACLs | HIGH |
| Audit | structlog | Full audit trail + compliance reporting | MEDIUM |

**Assessment:** Org-level isolation works for small transparent teams. The moment HR documents, executive Slack channels, or confidential project docs are ingested, absence of source-level permissions creates data leakage risk.

### Dimension 6: Learning

| Aspect | OK | Enterprise EKG | Gap Severity |
|---|---|---|---|
| Feedback collection | None | Click-through, dwell time, thumbs up/down | **MEDIUM** |
| Model retraining | None | Monthly embeddings, bi-weekly ranking | LOW at stage |
| Graph refinement | Entity resolution only | Continuous importance scoring, transitive inference | MEDIUM |

**Assessment:** Not collecting any signals means no data flywheel. Start collecting now; act on data later.

---

## Strategic Advantages — What OK Does Better

### 1. LLM Extraction > Custom NER

Claude Haiku `tool_use` extraction vs. fine-tuned SpaCy/transformer NER:

| Dimension | OK (LLM) | Enterprise (NER) |
|---|---|---|
| Training cost | Zero | Weeks of annotation + training per deployment |
| New entity types | Update JSON schema | Retrain model |
| Relationship extraction | Included in same call | Separate model required |
| Messy text (Slack, email) | Handles natively | Struggles with informal grammar |
| Cost per extraction | ~$0.0004 | Free (self-hosted inference) |
| Latency | ~2s | ~50ms |

**Verdict:** At startup scale, LLM extraction is objectively superior. The cost/latency trade-off is negligible at <500 documents/day. Retain this approach.

### 2. Narrative Synthesis > Document Ranking

The enterprise EKG returns ranked document links. OK synthesizes understanding. For "Why did we restructure the engineering team?", a narrative tracing 5 Slack threads, 2 emails, and a decision doc over 3 months is dramatically more useful than a ranked list of those 8 documents. Retain and refine.

### 3. Adaptive Depth Classification

Three modes (quick/standard/deep) with zero-cost heuristic regex classification. "Who owns Claims?" → 3-second concise answer. "Trace the history of our risk models" → comprehensive multi-paragraph analysis. Enterprise search treats every query identically. Retain.

### 4. PostgreSQL-Only Simplicity

Single datastore for relational data + vectors + graph traversal:
- One backup target, one connection pool
- Transactional consistency across entities, relationships, and sources in one commit
- No sync lag between graph DB and relational store
- pgvector is production-quality for <1M vectors
- Recursive CTEs handle 2-3 hop traversals at 50K nodes

Adding Neo4j/Neptune would increase operational complexity without proportional benefit at target scale. Retain.

### 5. Conversation Threading

Multi-turn Q&A with 5-exchange history. Deep mode on existing threads includes entities from prior responses as additional traversal seeds. Most enterprise search is stateless. Retain.

---

## Improvement Proposals

### Proposal 1: PostgreSQL Full-Text Search (Replace ILIKE)

**Problem:** `find_entities_by_name()` in `src/graph/traversal.py` uses `ILIKE` substring matching on `Entity.name` only. No relevance ranking. No stemming. No stop-word removal. Does not search descriptions or source content. "Infrastructure" matches "infrastructure-team" and "infrastructure" equally with no ordering.

**Proposed Solution:** Replace ILIKE with PostgreSQL native `tsvector` full-text search.

**Implementation Scope:**
1. Add `search_vector` generated column to `entities` table combining `name` and `description`
2. Create GIN index on `search_vector`
3. Replace `find_entities_by_name()` ILIKE queries with `ts_query` matching + `ts_rank` scoring
4. Return relevance scores alongside entity data
5. Consider adding `tsvector` to `ingestion_sources.raw_content` for source-level search

**Affected Files:**
- `ok/backend/src/graph/models.py` — add `search_vector` column
- `ok/backend/src/graph/traversal.py` — rewrite `find_entities_by_name()`
- New Alembic migration in `ok/backend/alembic/versions/`

**Effort:** 2-3 days

**Success Criteria:**
- Keyword search returns results ranked by relevance (ts_rank scores)
- Stemming works: "deciding" matches entity type "decision"
- Search covers both name and description fields
- Query latency ≤ current ILIKE latency (GIN index ensures this)

**Dependencies:** None. Purely additive.

---

### Proposal 2: Scored Retrieval Fusion

**Problem:** In `src/narrative/service.py`, vector search and keyword search results are merged via set union with entity ID deduplication. No scoring. No ordering. When an entity appears in both result sets, it receives no boost. The LLM context window fills in insertion order, not relevance order.

**Proposed Solution:** Assign normalized relevance scores to all retrieved entities and sort by combined score before context assembly.

**Implementation Scope:**
1. Vector results: score = 1.0 - cosine_distance (pgvector already computes this)
2. FTS results: score = normalized ts_rank (from Proposal 1)
3. Fusion: when entity appears in both, take max(vector_score, fts_score) × 1.2 (overlap boost)
4. Sort final entity list by combined score descending
5. Pass sorted entities to context assembly — most relevant entities occupy top of LLM context

**Affected Files:**
- `ok/backend/src/graph/traversal.py` — return scores from both search methods
- `ok/backend/src/narrative/service.py` — implement fusion scoring in `process_query()`

**Effort:** 2-3 days

**Success Criteria:**
- Entities appearing in both vector and keyword results rank higher than single-method hits
- The top-10 entities by combined score are consistently more relevant to the query than the current unscored list (qualitative evaluation on 20 test queries)
- No increase in query latency (scoring is O(n) on result set)

**Dependencies:** Proposal 1 (for FTS scores). Can be partially implemented with vector scores alone.

---

### Proposal 3: User Feedback Signal Collection

**Problem:** OK collects zero user signals. No click-through, no thumbs up/down, no copy tracking, no query reformulations. Without feedback data, OK cannot improve over time and has no data flywheel.

**Proposed Solution:** Add lightweight feedback collection infrastructure. Do not act on data yet — establish the pipeline for future use.

**Implementation Scope:**
1. Create `narrative_feedback` table: `id` (CUID2), `org_id`, `narrative_response_id` (FK), `user_id`, `signal_type` (enum: thumbs_up, thumbs_down, copy, share, flag_wrong, flag_outdated), `comment` (nullable text), `created_at`
2. Add `POST /api/v1/narratives/{narrative_id}/feedback` endpoint
3. Add `GET /api/v1/admin/feedback` endpoint for admin dashboard (paginated, filterable)
4. Frontend: add thumbs up/down buttons to `NarrativeActionBar` component

**Affected Files:**
- New: `ok/backend/src/narrative/feedback_models.py`
- `ok/backend/src/narrative/router.py` — add feedback endpoint
- `ok/backend/src/narrative/schemas.py` — add feedback schemas
- New Alembic migration
- `ok/frontend/src/features/canvas/components/narrative-action-bar.tsx` — add feedback buttons

**Effort:** 3-4 days

**Success Criteria:**
- Feedback signals stored with full context (narrative_id, user_id, signal_type)
- Admin can view aggregated feedback per org
- >5% of narrative responses receive feedback within 30 days of launch (baseline for future improvement)

**Dependencies:** None. Independent feature.

---

### Proposal 4: Source Relevance Filtering

**Problem:** `fetch_source_context()` in `src/graph/traversal.py` returns ALL ingestion sources linked to retrieved entities. A frequently-mentioned entity like "John Smith" could link to 50+ sources. All 50 snippets are included in the LLM context, wasting tokens and diluting relevance.

**Proposed Solution:** Filter sources by relevance to the query before including in LLM context.

**Implementation Scope:**
1. After retrieving all candidate sources, embed the query text (already done in pipeline)
2. For each source, compute cosine similarity between query embedding and a cached source embedding
3. Rank sources by similarity, take top-N (configurable, default 15)
4. Fallback: if no source embeddings exist, sort by created_at descending and take top-N

For embedding sources:
- Option A: Add `embedding` column to `ingestion_sources` table, populate during ingestion (compute on first 512 tokens of raw_content)
- Option B: Compute at query time using the first 200 chars (already extracted as snippet) — cheaper but less accurate

**Affected Files:**
- `ok/backend/src/graph/traversal.py` — modify `fetch_source_context()` or add filtering wrapper
- `ok/backend/src/narrative/service.py` — integrate source filtering step
- `ok/backend/src/ingestion/models.py` — add embedding column (Option A)
- New Alembic migration (Option A)

**Effort:** 4-5 days (Option A) or 2-3 days (Option B)

**Success Criteria:**
- Maximum 15 sources per query (configurable)
- Source relevance to query is measurably higher (cosine similarity of included sources vs. excluded sources)
- Narrative quality improves on queries about common entities (qualitative evaluation)
- Token usage per narrative generation decreases by 20-40%

**Dependencies:** None. Independent feature.

---

### Proposal 5: LLM-Based Reranking

**Problem:** Retrieved entities go directly to context assembly with no relevance filtering. At 50 entities (deep mode), many are topologically close in the graph but semantically irrelevant to the query. The LLM must do all relevance filtering itself, wasting tokens and degrading output.

**Proposed Solution:** Use Claude Haiku as a cheap cross-encoder reranker. Pragmatic alternative to deploying a BERT cross-encoder model.

**Implementation Scope:**
1. After retrieval + fusion (Proposal 2), take top-30 entities with descriptions
2. Send to Haiku via `tool_use`: "Rate each entity's relevance to this query on a scale of 1-5"
3. Tool schema returns `[{entity_id, relevance_score}]`
4. Reorder entities by relevance_score descending
5. Take top-K (mode-dependent: 8/15/30) for context assembly
6. Cache reranking results (entity set + query hash → scores, 1hr TTL)

**Affected Files:**
- New: `ok/backend/src/narrative/reranker.py`
- `ok/backend/src/narrative/service.py` — integrate reranking step after retrieval

**Effort:** 4-5 days

**Success Criteria:**
- LLM context contains measurably more relevant entities (qualitative evaluation on 20 test queries)
- Reranking latency < 800ms (Haiku is fast)
- Cost per reranking call < $0.0003 (30 entities × ~100 tokens each)
- Narrative quality improvement measurable via user feedback (Proposal 3)

**Dependencies:** Proposal 2 (scored fusion provides initial ordering). Can work without it using vector-score ordering.

---

### Proposal 6: Entity Importance Scoring

**Problem:** All entities are treated equally in retrieval. An entity mentioned in 30 sources (e.g., a major project) has no advantage over an entity mentioned once (e.g., a one-time meeting). No PageRank, no centrality, no popularity signal.

**Proposed Solution:** Compute a lightweight importance score per entity based on source count and relationship count. Use as a boost signal in retrieval scoring.

**Implementation Scope:**
1. Add `importance_score` column (float) to `entities` table
2. Compute: `importance = 0.6 × log(1 + source_count) + 0.4 × log(1 + relationship_count)`
3. Update via periodic ARQ job (daily) or trigger after each extraction batch
4. Incorporate as a multiplier in retrieval scoring (Proposal 2): `final_score = relevance_score × (1 + 0.2 × importance_score)`

**Affected Files:**
- `ok/backend/src/graph/models.py` — add `importance_score` column
- New: `ok/backend/src/graph/importance.py` — computation logic
- `ok/backend/src/narrative/service.py` — use score in fusion
- `ok/backend/worker.py` — add cron job
- New Alembic migration

**Effort:** 2-3 days

**Success Criteria:**
- High-mention entities (>10 sources) rank higher than single-mention entities for ambiguous queries
- Importance scores update within 24 hours of new extractions
- No measurable impact on query latency

**Dependencies:** Proposal 2 (for integration into scored fusion). Can be computed independently.

---

### Proposal 7: Entity Resolution Scalability (HNSW Blocking)

**Problem:** `_find_vector_similarity_candidates()` in `src/graph/resolution.py` loads ALL entities of a type into memory and computes pairwise cosine similarity. This is O(n²) per entity type. At 50K entities with 4 types (~12,500 per type), this means ~78 million pairwise comparisons. Estimated execution time: minutes to hours. Memory usage: unbounded.

**Proposed Solution:** Replace all-pairs comparison with approximate nearest neighbor (ANN) search using pgvector's HNSW index.

**Implementation Scope:**
1. Create HNSW index on `entities.embedding` column
2. Rewrite `_find_vector_similarity_candidates()`:
   - For each entity, query HNSW index for top-5 nearest neighbors (single SQL query per entity)
   - Only compute detailed similarity for those 5 candidates (not all entities)
   - Complexity: O(n × k) where k=5, down from O(n²)
3. Add incremental resolution: only compare entities created since last resolution run

**Affected Files:**
- `ok/backend/src/graph/resolution.py` — rewrite candidate finding
- New Alembic migration for HNSW index: `CREATE INDEX ON entities USING hnsw (embedding vector_cosine_ops) WHERE merged_into_id IS NULL`

**Effort:** 3-4 days

**Success Criteria:**
- Resolution at 50K entities completes in < 5 minutes (currently would take hours)
- Memory usage stays under 500MB during resolution (currently unbounded)
- No regression in merge quality — same entities identified as candidates
- HNSW index build time < 30 seconds at 50K entities

**Dependencies:** None. Critical for reaching scale target.

---

### Proposal 8: Temporal Awareness in Retrieval

**Problem:** Entities store `first_seen_at` and `last_seen_at`. Sources store `created_at` and temporal metadata. None of this is used during retrieval. "What happened last week?" and "What happened in 2020?" receive identical treatment — no date filtering, no freshness bias.

**Proposed Solution:** Add date extraction from queries and temporal filtering/boosting to retrieval.

**Implementation Scope:**
1. Date extraction from queries (regex-based):
   - Relative: "last week", "yesterday", "this month", "past 3 months"
   - Absolute: "in March", "Q3 2025", "November 12"
   - Convert to UTC date range
2. When date range detected:
   - Filter entities by `last_seen_at` within range (with 30-day buffer)
   - Filter sources by `created_at` within range
3. Freshness boost (always applied):
   - Entities with `last_seen_at` in past 30 days: +10% score boost
   - Entities not seen in 6+ months: -10% score penalty
4. Surface temporal context in narrative prompt: "Focus on events and decisions within [date range]"

**Affected Files:**
- `ok/backend/src/narrative/classifier.py` — add date extraction function
- `ok/backend/src/graph/traversal.py` — add temporal filter parameters to search methods
- `ok/backend/src/narrative/service.py` — integrate temporal context
- `ok/backend/src/narrative/prompts.py` — add temporal instruction to system prompt

**Effort:** 4-5 days

**Success Criteria:**
- "What happened last week?" returns only entities/sources from the past 7 days
- "Why did we restructure in Q3?" filters to July-September date range
- Freshness boost measurably improves recency-weighted queries
- No impact on non-temporal queries (boost is minor)

**Dependencies:** Proposal 2 (for score integration). Date extraction is independent.

---

### Proposal 9: Source-Level Permission Checking

**Problem:** All org members see all ingested content. Private Slack channels, restricted Google Drive files, executive emails, and confidential Confluence spaces are visible to everyone in the org. This is a data leakage risk and the primary blocker for enterprise adoption.

**Proposed Solution:** Store source-level visibility metadata during ingestion and filter sources at query time based on the querying user's access.

**Implementation Scope:**
1. Extend connectors to capture permission metadata during sync:
   - **Slack:** Channel member list (public channels: all org members; private channels: explicit member list)
   - **Google Drive:** File permission list (owner, editors, viewers)
   - **Gmail/MS Email:** Sender + recipient list
   - **Confluence:** Space permission groups
2. Store in `ingestion_sources.metadata_` under `"access_list"` key: list of user IDs/emails with access
3. Create `source_permissions` table for efficient lookup: `source_id`, `user_identifier`, `access_level`
4. Add filter step in `fetch_source_context()`: exclude sources where querying user is not in access list
5. Public sources (public Slack channels, org-wide Drive folders) accessible to all members

**Affected Files:**
- `ok/backend/src/integrations/connectors/slack.py` — fetch channel members
- `ok/backend/src/integrations/connectors/google_drive.py` — fetch file permissions
- `ok/backend/src/integrations/connectors/email_google.py` — store sender/recipients
- `ok/backend/src/integrations/connectors/email_microsoft.py` — store sender/recipients
- `ok/backend/src/integrations/connectors/confluence.py` — fetch space permissions
- New: `ok/backend/src/ingestion/permissions.py` — permission checking service
- `ok/backend/src/graph/traversal.py` — add user_id parameter to `fetch_source_context()`
- New Alembic migration for `source_permissions` table

**Effort:** 8-10 days

**Success Criteria:**
- Private Slack channel content invisible to non-members in Q&A results
- Restricted Drive files excluded from narratives for unauthorized users
- Email content only visible to sender/recipients
- Public sources remain accessible to all org members
- No measurable impact on query latency (indexed permission lookups)
- Zero false negatives: users never blocked from content they can access in source system

**Dependencies:** None, but highest effort item. Recommend after Proposals 1-7 are stable.

---

### Proposal 10: Expanded Entity Types

**Problem:** OK's 4 entity types (person, project, decision, event) miss important organizational concepts. "Team/department" is referenced constantly but not captured. "Document/artifact" is a natural entity type for a knowledge system. The extraction prompt only looks for 4 types, so team references are either lost or forced into "project."

**Proposed Solution:** Add `team` and `document` entity types. Extend extraction schema.

**Implementation Scope:**
1. Add to `EntityType` enum: `team`, `document`
2. Update extraction tool schema in `src/graph/extraction.py`:
   - `team`: departments, groups, organizational units, committees
   - `document`: named documents, reports, specs, policies, plans
3. Update extraction system prompt in `src/ingestion/sanitizer.py`:
   - Add type descriptions and examples
   - Clarify: "team" = organizational unit (not a project), "document" = named artifact (not generic content)
4. Add relationship types: `belongs_to` (Person → Team), `produced` (Team → Document), `references` (Document → Document)
5. Update frontend entity type badges and colors in `src/features/canvas/` and `src/features/graph/`

**Affected Files:**
- `ok/backend/src/graph/models.py` — extend `EntityType` enum
- `ok/backend/src/graph/extraction.py` — update tool schema and valid types
- `ok/backend/src/ingestion/sanitizer.py` — update extraction system prompt
- `ok/frontend/src/features/graph/components/force-graph.tsx` — add colors for new types
- `ok/frontend/src/features/graph/components/graph-viewer.tsx` — add legend entries
- `ok/frontend/src/components/shared/entity-type-badge.tsx` — add badge variants

**Effort:** 3-4 days

**Success Criteria:**
- Claude Haiku reliably extracts team and document entities from test corpus (>80% precision)
- Existing entity types not degraded (no false reclassification)
- Graph visualization correctly displays new types with distinct colors
- Entity resolution handles new types without regression

**Dependencies:** None. Can be implemented anytime. Recommend after Proposals 1-2 to evaluate impact with better retrieval.

---

## Implementation Roadmap

### Phase 1: Retrieval Quality (Weeks 1-3)

| Week | Proposal | Effort | Impact |
|---|---|---|---|
| 1 | **P1:** PostgreSQL tsvector FTS | 2-3 days | Replaces the weakest component (ILIKE) |
| 1-2 | **P2:** Scored retrieval fusion | 2-3 days | Ensures LLM receives context in relevance order |
| 2 | **P3:** User feedback collection | 3-4 days | Establishes measurement baseline |
| 3 | **P6:** Entity importance scoring | 2-3 days | Adds first graph-derived ranking signal |

**Phase 1 outcome:** Retrieval goes from unranked set-union to scored, stemmed, relevance-ordered results. Feedback pipeline enables quality measurement.

### Phase 2: Context Quality (Weeks 4-6)

| Week | Proposal | Effort | Impact |
|---|---|---|---|
| 4 | **P4:** Source relevance filtering | 4-5 days | Reduces context pollution, saves tokens |
| 5 | **P5:** LLM-based reranking | 4-5 days | Ensures only relevant entities reach the LLM |
| 6 | **P8:** Temporal awareness | 4-5 days | Enables date-scoped queries |

**Phase 2 outcome:** The LLM generates narratives from precisely relevant, temporally appropriate context. Token efficiency improves 20-40%.

### Phase 3: Scale & Safety (Weeks 7-10)

| Week | Proposal | Effort | Impact |
|---|---|---|---|
| 7-8 | **P7:** HNSW entity resolution | 3-4 days | Unlocks 50K entity target |
| 8-10 | **P9:** Source-level permissions | 8-10 days | Unlocks enterprise adoption |

**Phase 3 outcome:** System can scale to target and is safe for organizations with mixed-visibility content.

### Phase 4: Expand (Ongoing)

| Proposal | Effort | Trigger |
|---|---|---|
| **P10:** Expanded entity types | 3-4 days | After Phase 1 retrieval improvements are validated |

---

## Success Metrics

### Retrieval Quality (Proposals 1, 2, 5, 6)

| Metric | Baseline (Current) | Target (Post-Phase 2) | Measurement |
|---|---|---|---|
| Keyword search recall | Substring match only, name-only | Stemmed FTS on name + description | Manual evaluation on 50 test queries |
| Top-10 entity relevance | Unranked | >70% of top-10 are query-relevant | Human judgment on 20 sample queries |
| Context token efficiency | ~4000 tokens average | <2500 tokens average | Measure tokens sent to LLM per query |

### Narrative Quality (Proposals 4, 5, 8)

| Metric | Baseline | Target | Measurement |
|---|---|---|---|
| User thumbs-up rate | Not measured | >60% of rated responses | Feedback collection (Proposal 3) |
| Source citation precision | Not measured | >80% of citations relevant to the claim | Spot-check 20 narratives |
| Temporal query accuracy | No date handling | Correct date range in >90% of temporal queries | Test with 10 date-scoped queries |

### Scale (Proposal 7)

| Metric | Baseline | Target | Measurement |
|---|---|---|---|
| Entity resolution at 50K | Hours (estimated) | <5 minutes | Timer on resolution job |
| Resolution memory usage | Unbounded | <500MB | Monitor RSS during job |

### Security (Proposal 9)

| Metric | Baseline | Target | Measurement |
|---|---|---|---|
| Cross-permission data leakage | Not tested | 0 leaked sources in 100 test queries | Automated test with known-restricted sources |
| False negative rate | N/A | 0% (no legitimate access blocked) | Test with known-accessible sources |
