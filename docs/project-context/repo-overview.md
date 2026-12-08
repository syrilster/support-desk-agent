# Repository Overview

## Repository Type

Single-package Python application (a local learning project for agentic AI architecture, per `README.md`): an OpenAI-based customer support agent with an MCP tool server, a multi-agent ticket pipeline, a Postgres store, a Chroma/sentence-transformers knowledge base, and a Chainlit chat UI. The only manifest is `requirements.txt` (no `pyproject.toml`/`setup.py`); the code is not installed as a package and is run from the repo root with `PYTHONPATH=src python -m support_desk.<module>`. Python 3.12 per the README.

## Directory Structure

```
requirements.txt        Dependencies (the only manifest)
README.md               Setup, run commands, day-by-day walkthrough, Chainlit launch commands
LICENSE                 License file
CLAUDE.md               Project instructions importing docs/project-context/*
.env / .env.example     Runtime config (OPENAI_API_KEY, DATABASE_URL, model vars); .env is git-ignored
chainlit.md             Chainlit welcome screen
.chainlit/              Chainlit config (config.toml) and translations (only en-US.json is tracked)
.files/                 Chainlit runtime files; git-ignored
logs/                   Runtime output (e.g. audit.jsonl); git-ignored
docs/project-context/   Scanned project-context docs
src/
  support_desk/         Main package (agent, pipeline, MCP server/client, tools, KB, guardrails, tracing, UI)
  evals/                Eval dataset and runner (dataset.py, run_eval.py; no __init__.py)
  db/                   SQL: seed.sql (schema + sample data), traces.sql
  kb_docs/              Knowledge-base policy documents (POL-NNN-*.md)
  KB_NOTES.md           Notes on the knowledge base
  view_embeddings.py    Helper script for inspecting embeddings
```

Entry points (all launched from the repo root with `PYTHONPATH=src`):
- `support_desk.agent`: single-agent loop with direct tools (interactive or one-shot)
- `support_desk.agent_mcp`: single agent acting as MCP client (starts `mcp_server` itself)
- `support_desk.pipeline_cli`: multi-agent pipeline (triage, parallel MCP workers, brief, drafter)
- `src/support_desk/chat_ui.py`: Chainlit UI over the pipeline, launched with `PYTHONPATH=src chainlit run src/support_desk/chat_ui.py -w` (documented in the README; add `PIPELINE_VERBOSE=1` to show step detail in the UI). It is run via the `chainlit` CLI, not `python -m`.
- `support_desk.review`: human reviewer CLI for the `pending_approval` refund queue (has a `__main__` block)
- `support_desk.mcp_server`: stdio MCP server; launched by its clients, not run by hand
- `support_desk.day1_hello`, `support_desk.day1_tool`: early learning scripts
- `evals.run_eval` (`src/evals/run_eval.py`): evaluation runner

Tests: no test directory or `test_*` files; the eval harness in `src/evals/` serves as the quality gate. CI config (`.github/`), linting config and a Dockerfile are absent; Postgres is run manually via `docker run` per the README. Chainlit is imported by `chat_ui.py` but is not listed in `requirements.txt`.

## Package/Module Categories

| Category | Description |
|----------|-------------|
| Agents | `src/support_desk/agent.py` (direct-tool agent loop), `agent_mcp.py` (MCP-client agent), `pipeline.py` (multi-agent ticket-to-draft pipeline) |
| Entry/UI | `pipeline_cli.py` (CLI), `chat_ui.py` (Chainlit UI, configured by `.chainlit/` and `chainlit.md`), `review.py` (human refund-approval CLI), `day1_*.py` (learning scripts) |
| Tools and MCP | `tools.py` (tool functions, schemas, dispatcher for the direct agent), `mcp_server.py` (MCP tools incl. `issue_refund`, per-ticket verification), `refunds.py` (refund decision logic against `guardrails.py`, plus human-only `decide`) |
| Knowledge base | `kb.py`, `embed.py`, with source docs in `src/kb_docs/` and notes in `src/KB_NOTES.md` |
| Data access | `db.py` (Postgres connection), schema and seed in `src/db/` |
| Safety and observability | `guardrails.py`, `redact.py`, `audit.py` (writes to `logs/`), `tracing.py` (schema in `src/db/traces.sql`) |
| Config | `config.py` (model name, OpenAI client, env loading) |
| Evals | `src/evals/` (dataset and runner) |
