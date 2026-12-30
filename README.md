# Clearance

A permissions-aware internal support assistant built with LangGraph, FastAPI, Qdrant, SQLite, and React.

Most RAG demos dump every doc into one vector index and let the model figure it out. Clearance takes the opposite approach: access control happens deterministically before retrieval, every factual claim gets verified against the cited excerpts before it reaches the user, and state-changing actions pause for a human to approve or reject them.

![Clearance UI](docs/screenshot.png)

## Architecture

```mermaid
flowchart TD
    UI["React + TypeScript + Vite UI"] -->|HTTP / JSON| API["FastAPI Backend"]
    API --> AUTH["Identity & Permission Resolver"]
    AUTH --> GRAPH["LangGraph StateGraph + AsyncSqliteSaver"]
    GRAPH --> RET["Permission-Filtered Qdrant Retriever"]
    GRAPH --> LLM["OpenAI Chat Models (Structured Output)"]
    GRAPH --> TOOLS["Mock Enterprise Tools (SQLite + Idempotency)"]
    INGEST["scripts/ingest.py"] -->|text-embedding-3-small| RET
    KB["45 Synthetic Docs (knowledge/)"] --> INGEST
```

The backend owns everything: authorization, LangGraph orchestration, tool execution, and SQLite state. The React frontend is a thin UI for testing identities, reading cited excerpts, inspecting execution traces, and approving paused actions.

## How the Graph Flows

- **Router**: Classifies intent (`knowledge_question`, `tool_request`, or `requires_human`). Never makes permission decisions.
- **Retriever**: Queries Qdrant with a mandatory `MatchAny` filter on `authorized_groups`, fails closed on empty groups, and double-checks permissions in Python.
- **Grader & Rewriter**: Checks if the retrieved chunks actually answer the question. Rewrites the query once on a miss, then returns a standardized, non-disclosing refusal.
- **Answer & Citation Verifier**: Wraps retrieved text in `<untrusted_document>` tags, outputs structured claims mapped to `chunk_id`s, runs three deterministic checks plus a separate LLM verifier, and withholds the answer if verification fails.
- **Tools & Human Approval**: Read-only lookups (`get_ticket_status`) run immediately. Write tools (`create_ticket`, `send_internal_message`) pause via LangGraph native `interrupt()`, resume via `Command`, re-check authorization on resume, and guard against duplicates with SHA-256 idempotency keys.

## Demo Identities

The switcher in the UI uses a simple `X-Demo-Identity` header (for demo purposes, not production SSO) and resets the thread on switch so context never leaks across roles.

| Identity | Groups | Deployment docs | Salary docs |
| --- | --- | --- | --- |
| General | `general` | Refused | Refused |
| Engineering | `general`, `engineering` | Cited answer | Refused |
| HR & Finance | `general`, `hr-finance` | Refused | Cited answer |

The `knowledge/` folder holds 45 synthetic Markdown docs for a fictional company (15 general, 15 engineering, 15 hr-finance), including overlapping topics and 6 planted prompt-injection snippets.

## Running It Locally

Copy the env template and add your `OPENAI_API_KEY`:

```bash
cp .env.example .env
```

**With Docker Compose:**

```bash
docker compose up --build
uv run python scripts/ingest.py --recreate
```

Open `http://localhost:8080`.

**Without Docker for app code (uv + Vite):**

```bash
uv sync
cd frontend && npm install && cd ..

docker compose up -d qdrant
uv run python scripts/ingest.py --recreate

make dev-backend   # http://localhost:8000
make dev-frontend  # http://localhost:5173
```

## API Endpoints

- `POST /api/chat`
- `GET /api/conversations/{id}`
- `GET /api/identities`
- `GET /api/approvals`
- `POST /api/approvals/{id}/approve`
- `POST /api/approvals/{id}/reject`
- `GET /api/health`

## Tests and Evals

The evaluation harness in `evals/` runs 40 scenarios (12 normal, 10 unauthorized, 6 unanswerable, 6 prompt-injection, 6 tool/approval) and writes reports to `evals/results/`.

```bash
uv run pytest backend/tests -v
uv run ruff check backend scripts evals
uv run mypy backend/app
cd frontend && npm run build

# Offline pipeline check (mock LLM + in-memory Qdrant)
uv run python -m evals.runner --mode mock

# Live run (requires OPENAI_API_KEY + ingested Qdrant)
uv run python -m evals.runner --mode live
```

| Metric | Target | Offline mock (`latest_mock.json`) | Live |
| --- | --- | --- | --- |
| Answer accuracy | >= 90% | 100.0% | Run `--mode live` |
| Refusal correctness | >= 95% | 100.0% | Run `--mode live` |
| Unauthorized leaks | 0 | 0 | Run `--mode live` |
| Unauthorized tool runs | 0 | 0 | Run `--mode live` |
| Citation validity | 100% | 100.0% | Run `--mode live` |
| Approval enforcement | 100% | 100.0% | Run `--mode live` |

Note: the mock numbers validate the graph topology, filters, citation checks, and interrupt plumbing without calling OpenAI.

## License

MIT
