# Development Standards

## Naming Conventions

**Files:** Python modules use `snake_case.py`, one concern per module (`agent_mcp.py`, `pipeline_cli.py`, `chat_ui.py`, `redact.py`, `run_eval.py`). Packages are `src/support_desk/` and `src/evals/`; `src/support_desk/__init__.py` is empty (no barrel exports) and `src/evals/` has no `__init__.py` (implicit namespace package). Some modules are tutorial-stage scripts prefixed `dayN_` (`day1_hello.py`, `day1_tool.py`). Knowledge-base docs are `POL-NNN-kebab-case-title.md` in `src/kb_docs/`. There are no unit-test files (no `test_*.py`); `src/evals/` is the eval harness.

**Code:** Functions and variables are `snake_case` (`lookup_customer`, `run_turn`, `reset_refunds`); private helpers and module-private regexes take a leading underscore (`_require_key`, `_notify`, `_CARD`). Classes are `PascalCase` (`Triage`, `WorkerReport`, `StageUsage`), as are type aliases (`Category`, `StageHook`). Module-level constants are `SCREAMING_SNAKE_CASE`, including compiled regexes with an `_RE` suffix (`POL_RE`, `CITE_RE`) and model/limit settings (`TRIAGE_MODEL`, `MAX_ITERATIONS`, `AUTO_APPROVE_LIMIT`). Chainlit hook functions in `chat_ui.py` are plain snake_case names under a decorator (`start`, `on_message`, `no_persistence`). Agent tool names are `snake_case` and usually match their Python function names (`get_refund_status`); the KB search tools are the exception (`search_kb` maps to `search_kb_tool`, `search_kb_keyword` to `search_kb_keyword_tool`). The direct-tool registry is `TOOL_FUNCS` (name to callable) next to `TOOLS` (OpenAI function schemas) in `tools.py`; the MCP server declares its own `Tool` schemas in `mcp_server.py`.

## Frameworks & Libraries

Declared in `requirements.txt` (version specifiers verbatim):

| Technology | Purpose |
|------------|---------|
| `openai>=1.50.0` | OpenAI SDK (sync and async clients, built in `src/support_desk/config.py`) for the agent loop, triage, workers and drafter |
| `mcp>=1.30,<2` | Model Context Protocol SDK: `mcp_server.py` exposes tools over stdio; `agent_mcp.py`, the pipeline and the UI are MCP clients |
| `pydantic>=2.0` | Validated structured output (e.g. the `Triage` model in the pipeline) |
| `psycopg[binary]>=3.1` | PostgreSQL access (`db.py`, tracing, refunds) |
| `chromadb>=0.4.0` | Vector store for KB embedding search (`embed.py`) |
| `sentence-transformers>=2.2.0` | Local embeddings with `all-MiniLM-L6-v2` |
| `python-dotenv>=1.0.0` | Loads config from `.env` (see `.env.example`) |
| Chainlit (imported by `src/support_desk/chat_ui.py`; **not in requirements.txt**, 2.12.0 installed in `.venv`) | Chat UI over the pipeline. `chat_ui.py` registers a `@cl.data_layer` hook returning no data layer, because Chainlit otherwise auto-enables persistence when `DATABASE_URL` is set (here it is the support DB) |
| `opentelemetry-sdk` (**not in requirements.txt**; 1.45.3 installed in `.venv`) | Transitive via Chainlit (`literalai` -> `traceloop-sdk`). Must stay below 1.46: `opentelemetry-sdk` 1.46.0 removed `LogExporter`, which `traceloop-sdk` imports, so Chainlit fails to import. Pin `opentelemetry-sdk<1.46` when installing Chainlit |

Infrastructure: PostgreSQL 16 in Docker (`postgres:16`, container `support-db`, port 5432); schema in `src/db/seed.sql` and `src/db/traces.sql`.

## Build System

**Package manager:** pip with a venv (`python -m pip install -r requirements.txt`); no lockfile and no `pyproject.toml` — **Runtime:** Python 3.12 (README prerequisite; `.venv` is 3.12.3; no `.python-version`)

No build step: the project is run from source with `PYTHONPATH=src`.

**Key commands:**
- `python3 -m venv .venv && source .venv/bin/activate && python -m pip install -r requirements.txt` — set up the environment
- `cp .env.example .env` — create config; set `OPENAI_API_KEY`
- `docker start support-db` / `docker stop support-db` — start/stop Postgres (first-time `docker run` is in README)
- `docker exec -i support-db psql -U support -d support -v ON_ERROR_STOP=1 < src/db/seed.sql` — load schema and sample data (drops and recreates tables)
- `docker exec -i support-db psql -U support -d support -v ON_ERROR_STOP=1 < src/db/traces.sql` — create the traces schema
- `PYTHONPATH=src python -m support_desk.agent_mcp ["ticket text"]` — single agent as MCP client (starts the server itself; do not start it separately)
- `PYTHONPATH=src python -m support_desk.pipeline_cli ["ticket text"]` — multi-agent pipeline CLI
- `PYTHONPATH=src python -m support_desk.agent ["ticket text"]` — direct-tool agent (Day 2)
- `PYTHONPATH=src python -m evals.run_eval` — eval runner (acts as the test suite; exit code 1 on any failing case; resets refund tables, dev DB only)
- `PYTHONPATH=src npx @modelcontextprotocol/inspector python -m support_desk.mcp_server` — inspect the MCP server (requires Node)
- `PYTHONPATH=src chainlit run src/support_desk/chat_ui.py -w` — Chainlit chat UI over the pipeline (from repo root; `-w` auto-reloads; open http://localhost:8000; command from README). Prefix `PIPELINE_VERBOSE=1` to show triage, worker, citation and per-stage usage steps in the UI
- <!-- TODO: no unit-test, lint, format or typecheck commands/config found in the repo -->

## Code Style

**Linting:** No linter detected. There is no ruff, flake8, pylint, black or mypy configuration, no `pyproject.toml`, `setup.cfg`, `.editorconfig`, pre-commit config or Makefile.

**Formatting:** No formatter configured; style follows the conventions above. Observed habits: 4-space indent, double-quoted strings, trailing commas in multi-line literals and calls, long lines tolerated (well past 100 characters in places), PEP 8 grouping of imports (stdlib, third-party, then `support_desk.*`/`evals.*` absolute imports, blank line between groups). Spacing is not fully consistent (blank lines between top-level defs, inline-comment spacing and `except(...)` vary), which reflects the absence of a formatter.

**Idioms:**
- Type hints on function signatures with built-in generics and `X | None` (`list[str]`, `str | None`); `from __future__ import annotations` in `pipeline.py` and `kb.py`. Structured LLM output is modelled with pydantic `BaseModel`/`Field(description=...)`, internal records with `@dataclass`.
- Tool functions return plain dicts and never raise to the model: failures are `{"error": "..."}`, and `run_tool` wraps calls in try/except (`TypeError` for bad args, then a generic `Exception`). Tool schemas are hand-written OpenAI function dicts in `tools.py`; system prompts are module-level triple-quoted constants (e.g. `SYSTEM` in `agent.py`).
- Async pipeline code uses `async`/`await` with `asyncio` and an `AsyncOpenAI` client. Progress is reported through an optional callback alias, `StageHook = Callable[[str, str, str], Awaitable[None]]` (`stage, event, output`), passed as `on_stage: StageHook | None = None` and invoked via the `_notify` helper; `chat_ui.py` supplies it only when `PIPELINE_VERBOSE` is on.
- `chat_ui.py` is a Chainlit app: handlers are registered with decorators (`@cl.on_chat_start`, `@cl.on_message`, `@cl.data_layer`), per-session state lives in `cl.user_session`, and one MCP stdio session is opened per message. It is launched with `chainlit run`, not `python -m`.
- Configuration comes from environment variables read via `os.getenv("NAME", default)`, mostly at module top, in the module that uses them (`config.py`, `pipeline.py`, `embed.py`, `kb.py`, `db.py`); `load_dotenv()` is called in `config.py` and `db.py`. Missing `OPENAI_API_KEY` / `DATABASE_URL` exit via `SystemExit` with a message. Output uses `print` for CLIs and `audit()` (JSONL, redacted) / `tracing.py` for records; the `logging` module is not used. Module docstrings, where present, are one-line summaries (several modules have none); function docstrings are sparse and one-line; explanatory `#` comments focus on why.
- Other entry points are run as modules (`python -m support_desk.<module>`) with `PYTHONPATH=src`, using absolute imports throughout.
