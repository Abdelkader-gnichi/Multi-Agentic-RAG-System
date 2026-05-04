# Plan: Enterprise Agentic RAG System — Phases 3–7

## Status: Implementation in Progress (Phases 1–2 complete, continuing Phases 3–7)

---

## Context

Phases 1 (Infrastructure) and 2 (Core RAG Pipeline) are complete. The system has a working FastAPI backend, LangGraph supervisor, hybrid retrieval, RRF fusion, cross-encoder reranking, context optimisation, self-reflection, citation building, semantic cache, and document ingestion. What remains:

- **Phase 3**: Advanced RAG refinements (query decomposition, multi-criteria reflection)
- **Phase 4**: Real LangGraph specialist subgraphs per domain
- **Phase 5**: Action layer completion (audit logging, tool definitions, maintenance executor)
- **Phase 6**: Production hardening (rate limiting, structured logging, error middleware, DB conversation history)
- **Phase 7**: Integration + E2E tests

Implementation order: **6 → 5 → 4 → 3 → 7** (production-readiness first, then capability, then tests).

---

## Confirmed Technology Decisions

| Concern | Decision |
|---|---|
| LLM routing | OpenRouter (multi-provider, single API key) |
| Generation model | `openai/gpt-4o` (default), `anthropic/claude-sonnet-4-5` (safety urgent) |
| Fallback model | `openai/gpt-3.5-turbo` |
| Embeddings | Pluggable interface — configurable via `EMBEDDING_PROVIDER` + `EMBEDDING_MODEL` env vars |
| Dense vector store | PostgreSQL 16 + pgvector (HNSW index) |
| Sparse retrieval | Elasticsearch 8.x (BM25, English + technical synonyms analyzer) |
| Semantic cache | Redis 7 (redis-stack with RedisSearch vector similarity) |
| Deployment | Docker Compose (single server) |
| Auth | JWT + role-based (roles: `employee`, `moderator`, `admin`) |
| Employee actions | SMTP (real email) + mock REST APIs (booking, meetings) |
| Knowledge base mgmt | Automatic (watchdog folder watcher) + manual (REST API upload) |
| Task queue | Celery 5 with Redis as broker |
| Python version | **3.12** in `pyproject.toml` (3.14 has wheel gaps for sentence-transformers, pdfplumber, celery — `.python-version` file updated) |

---

## Remaining Phases Summary

| Phase | Sub-Project | Status |
|---|---|---|
| 1 | Infrastructure | ✅ COMPLETE |
| 2 | Core RAG Pipeline | ✅ COMPLETE |
| 3 | Advanced RAG Refinements | ⬜ TODO |
| 4 | Multi-Agent Specialist Subgraphs | ⬜ TODO |
| 5 | Action Layer Completion | ⬜ TODO |
| 6 | FastAPI Production Hardening | ⬜ TODO |
| 7 | Integration + E2E Tests | ⬜ TODO |

---

## Phase 6: FastAPI Production Hardening

**Goal:** Make the running API production-ready before adding more features.

### What to build

#### 6.1 Rate Limiting Middleware
- File: `src/app/api/middleware.py` (update existing)
- Use `slowapi` (integrates with FastAPI, Redis-backed sliding window)
- Limits:
  - `/api/v1/chat` — 20 req/min per user
  - `/api/v1/kb/ingest` — 10 req/min per moderator
  - `/api/v1/actions/*` — 30 req/min per user
  - All other endpoints — 60 req/min per user
- 429 response with `Retry-After` header
- Add `RATE_LIMIT_ENABLED=true` to `settings.py` (`RateLimitSettings` sub-config)

#### 6.2 Structured Logging
- File: `src/app/monitoring/logger.py` (new)
- Configure `structlog` (already in deps) for JSON output in prod, pretty in dev
- Bind `request_id`, `user_id`, `session_id` to each log record via context vars
- Replace all `logging.getLogger()` calls with `structlog.get_logger()`
- Add `LOG_LEVEL` and `LOG_FORMAT=json|pretty` to settings

#### 6.3 Error Handling Middleware
- File: `src/app/api/error_handlers.py` (new)
- RFC 7807 Problem Details JSON for all 4xx/5xx errors
- Custom handlers: `RequestValidationError`, `HTTPException`, unhandled `Exception`
- Every error response includes: `type`, `title`, `status`, `detail`, `request_id`
- Register in `main.py` with `app.add_exception_handler(...)`

#### 6.4 Request ID Middleware
- In `src/app/api/middleware.py`
- Generate UUID per request, set as `X-Request-ID` response header
- Bind to structlog context so every log line has it

#### 6.5 DB Conversation History
- File: `src/app/db/repositories/conversation_repo.py` (new)
- Persist conversation turns to `conversation_turns` table after each chat
- Current Redis session store stays as the hot cache (recent turns for LLM context)
- New: `GET /api/v1/conversations/{session_id}` endpoint in `chat.py` reads from DB
- New: `DELETE /api/v1/conversations/{session_id}` clears both Redis + DB

#### 6.6 SSE Streaming Progress Events
- Update `src/app/api/v1/chat.py`
- Add progress events before the token stream:
  - `{"event": "status", "stage": "retrieving"}` — before hybrid_retrieve
  - `{"event": "status", "stage": "generating"}` — before stream_generate
  - `{"event": "metadata", "citations": [...], "cache_hit": bool}` — after done
- These inform the UI without changing the token stream

### Critical files
| Action | File |
|--------|------|
| Update | `src/app/api/middleware.py` |
| Create | `src/app/api/error_handlers.py` |
| Create | `src/app/monitoring/logger.py` |
| Create | `src/app/db/repositories/conversation_repo.py` |
| Update | `src/app/api/v1/chat.py` |
| Update | `src/app/main.py` |
| Update | `src/app/config/settings.py` |

---

## Phase 5: Action Layer Completion

**Goal:** Complete the action layer with audit logging, tool definitions, and a maintenance failure report executor.

### What to build

#### 5.1 Action Audit Logging
- File: `src/app/actions/audit_logger.py` (new)
- Write every action execution to the `action_log` table (model already exists at `src/app/db/models/action_log.py`)
- Fields: `user_id`, `session_id`, `action_type`, `action_payload`, `result_summary`, `status`, `error_detail`, `latency_ms`, `ip_address`
- Called from `action_agent` in `supervisor.py` after each action execution
- Add `GET /api/v1/actions/history` endpoint for moderators (last 50 actions per user)

#### 5.2 LangGraph Tool Definitions
- File: `src/app/actions/tool_definitions.py` (new)
- Define `@tool` decorated functions for each action using `langchain_core.tools`
- Tools: `send_email_tool`, `book_leave_tool`, `schedule_meeting_tool`, `report_machine_failure_tool`
- Each tool validates its input schema before calling the executor
- `action_agent` in `supervisor.py` switches to using these tools via LLM tool calling

#### 5.3 Maintenance Failure Report Executor
- File: `src/app/actions/maintenance_executor.py` (new)
- Mock REST call to `settings.mock_api.maintenance_report_url`
- Payload: `{machine_id, failure_description, severity, reporter_id, location}`
- Returns: `ActionResult(success, reference_id=ticket_number)`
- Integrated with retry queue on failure

#### 5.4 Action Validation
- File: `src/app/actions/validator.py` (new)
- Pre-execution checks:
  - Leave booking: employee can only book for themselves (role check)
  - Email: no external addresses (domain check against allow-list from settings)
  - Meeting: attendees must be valid user IDs
- Called before any executor, raises `HTTPException(403)` on violation

### Critical files
| Action | File |
|--------|------|
| Create | `src/app/actions/audit_logger.py` |
| Create | `src/app/actions/tool_definitions.py` |
| Create | `src/app/actions/maintenance_executor.py` |
| Create | `src/app/actions/validator.py` |
| Update | `src/app/agents/supervisor.py` (action_agent) |
| Update | `src/app/api/v1/actions.py` (history endpoint) |
| Update | `src/app/config/settings.py` (email allow-list, maintenance URL) |

---

## Phase 4: Multi-Agent Specialist Subgraphs

**Goal:** Replace the flat specialist agent functions with actual LangGraph subgraphs, each with domain-specific pre/post-processing around the shared RAG pipeline.

### Architecture decision
Keep the shared `run_rag_pipeline()` as the core. Each subgraph wraps it with:
1. **Pre-processing node**: domain-specific query augmentation, urgency detection
2. **RAG pipeline call**
3. **Post-processing node**: domain-specific response formatting, action routing

This avoids duplicating the retrieval stack while giving each specialist real orchestration logic.

### What to build

#### 4.1 Base Subgraph Builder
- File: `src/app/agents/base_subgraph.py` (new)
- `build_specialist_subgraph(domain, pre_node_fn, post_node_fn)` → compiled LangGraph
- All specialists use this, passing domain-specific pre/post functions
- Graph: `pre_process → rag_pipeline → post_process`

#### 4.2 HR Subgraph (`hr_subgraph.py`)
- Pre-process: detect if query is about leave balance/booking → set `action_required=True` if it's an action intent
- Post-process: if answer mentions booking, suggest using the booking action

#### 4.3 Safety Subgraph (`safety_subgraph.py`)
- Pre-process: if `intent.is_urgent=True` → prepend safety header to query; switch LLM model to `anthropic/claude-sonnet-4-5` (configured for safety-critical responses)
- Post-process: append emergency contact numbers from KB if urgency detected

#### 4.4 Maintenance Subgraph (`maintenance_subgraph.py`)
- Pre-process: extract machine IDs / error codes from query using regex patterns; enrich AgentState with `machine_context`
- Post-process: if failure detected → set `action_required=True`, pre-fill maintenance report payload

#### 4.5 Onboarding Subgraph (`onboarding_subgraph.py`)
- Pre-process: inject user's department into query for dept-specific onboarding docs
- Post-process: include a "next steps" checklist if answer is about onboarding steps

#### 4.6 Update Supervisor
- `supervisor.py`: replace direct `run_rag_pipeline()` calls with subgraph invocations
- Each specialist's compiled subgraph is built once and cached at module load

### Critical files
| Action | File |
|--------|------|
| Create | `src/app/agents/base_subgraph.py` |
| Create | `src/app/agents/hr_subgraph.py` |
| Create | `src/app/agents/safety_subgraph.py` |
| Create | `src/app/agents/maintenance_subgraph.py` |
| Create | `src/app/agents/onboarding_subgraph.py` |
| Update | `src/app/agents/supervisor.py` |
| Update | `src/app/agents/state.py` (add `machine_context`, urgency fields) |

---

## Phase 3: Advanced RAG Refinements

**Goal:** Add query decomposition for complex multi-hop questions and multi-criteria reflection.

### What to build

#### 3.1 Query Decomposer
- File: `src/app/rag/query_decomposer.py` (new)
- Detects if a query requires multiple retrieval steps: e.g. "How do I book leave AND report the machine I was operating?"
- Splits into atomic sub-queries, runs RAG pipeline per sub-query, merges answers
- Only triggered when query contains conjunctions + multiple distinct intents (LLM classifier)
- Integrate as an optional node at the START of `run_rag_pipeline()` — if `is_decomposed=True`, run sub-pipeline loop instead

#### 3.2 Multi-Criteria Reflection
- Update `src/app/rag/self_reflector.py`
- Current reflection scores only overall quality. Extend to score:
  - `correctness` — factually consistent with context
  - `relevance` — answers the actual question
  - `safety` — no harmful content (critical for safety domain)
  - `citation_quality` — answer uses available citations
- Final score = weighted average. Safety violations → immediate retry regardless of score
- Add domain-specific weights: safety domain weights safety 3×

#### 3.3 Adaptive Retrieval Fallback
- Update `src/app/rag/hybrid_retriever.py`
- If `dense_chunks` is empty after fallback, widen search: remove department filter and retry once
- If still empty: log and return gracefully with "no relevant documents" message

### Critical files
| Action | File |
|--------|------|
| Create | `src/app/rag/query_decomposer.py` |
| Update | `src/app/rag/self_reflector.py` |
| Update | `src/app/rag/hybrid_retriever.py` |
| Update | `src/app/rag/pipeline.py` (wire query_decomposer) |

---

## Phase 7: Integration + E2E Tests

**Goal:** Provide test coverage for the full system using testcontainers (real services, no mocks for infra).

### What to build

#### 7.1 Test Infrastructure
- Update `tests/conftest.py`
- Add `@pytest.fixture(scope="session")` for:
  - `postgres_container` — testcontainers PostgreSQL 16 + pgvector
  - `elasticsearch_container` — testcontainers Elasticsearch 8
  - `redis_container` — testcontainers Redis
  - `async_client` — httpx AsyncClient against the test FastAPI app
- Mock LLM calls with `pytest-mock` to avoid real API costs in tests

#### 7.2 RAG Pipeline Integration Tests
- File: `tests/integration/test_rag_pipeline.py`
- Insert 3 test chunks into PG + ES
- Call `run_rag_pipeline()` with a query that matches them
- Assert: `final_context` contains expected chunk IDs, `generated_answer` is non-empty, `citations` is non-empty

#### 7.3 API E2E Tests
- File: `tests/e2e/test_chat_endpoint.py`
- `POST /api/v1/auth/login` → get token
- `POST /api/v1/chat` (blocking) → assert 200, answer field present
- `POST /api/v1/chat` (streaming) → assert SSE event stream, `done` event received
- `GET /api/v1/health` → assert all services healthy

#### 7.4 KB Ingestion Integration Tests
- File: `tests/integration/test_kb_ingestion.py`
- Upload a `.txt` fixture via `POST /api/v1/kb/ingest`
- Poll `/api/v1/kb/status` until completed
- Assert: document appears in `GET /api/v1/kb/documents`
- Assert: vector search finds a chunk from that document
- Delete document, assert chunks gone

#### 7.5 Action Tests
- File: `tests/integration/test_actions.py`
- Test `send_email` with SMTP mock server (aiosmtpd in test)
- Test `book_leave` with httpx respx mock
- Test audit log written to DB after each action

### Critical files
| Action | File |
|--------|------|
| Update | `tests/conftest.py` |
| Create | `tests/integration/test_rag_pipeline.py` |
| Create | `tests/integration/test_kb_ingestion.py` |
| Create | `tests/integration/test_actions.py` |
| Create | `tests/e2e/test_chat_endpoint.py` |
| Add dep | `testcontainers[postgres,elasticsearch,redis]` to `pyproject.toml` |

---

## Verification

After all phases:
1. `docker compose up --build` — all 7 services healthy
2. `pytest tests/unit/` — all unit tests pass
3. `pytest tests/integration/` — all integration tests pass with testcontainers
4. `pytest tests/e2e/` — chat SSE streaming works end-to-end
5. `curl -X POST /api/v1/chat` with a query → answer with `[1]` citations in response
6. Drop a file into `KB_WATCH_DIR` → it's indexed within 10s
7. `curl /api/v1/health` → all services green
8. Hammer `/api/v1/chat` at 25 req/min → 429s returned for excess requests
9. Check logs → JSON structured output with `request_id` on every line

---

