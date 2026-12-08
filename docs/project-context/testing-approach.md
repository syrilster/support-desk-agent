# Testing Approach

## Test Framework

- **No conventional unit/integration test suite.** No `test_*.py` / `*_test.py` files, no `tests/` directory, no pytest/unittest config, and no test dependencies in `requirements.txt` (the only manifest; no `pyproject.toml`). `.gitignore` lists `.pytest_cache/`, but nothing in the repo uses pytest.
- **The quality gate is an LLM eval harness** (deterministic checks, not a test framework):
  - Runner: `src/evals/run_eval.py`; dataset: `src/evals/dataset.py`.
  - Run from the repo root with the venv active: `PYTHONPATH=src python -m evals.run_eval` (the runner docstring shows `PYTHONPATH=src:.`; `KB_DIR` is the relative path `src/kb_docs`, so the cwd must be the repo root).
  - Exit code is `1` if any case has a failing check (an exception in a case counts as all checks failed), otherwise `0`.
  - Needs the real stack: seeded Postgres (`src/db/seed.sql`, `src/db/traces.sql`), the MCP server over stdio, and the configured OpenAI model (`support_desk.config`). Not hermetic; makes live model calls.
- CI: _Not detected_ (no CI config). The eval is run manually.

## Testing Patterns

- **Eval layer (the only layer):** synthetic tickets in `src/evals/dataset.py` run end to end through the single MCP agent (`agent_mcp.run_turn`) and the MCP tool server, using the `SYSTEM` prompt plus `META_INSTRUCTIONS`. The multi-agent pipeline and Chainlit UI are not exercised.
- **Case schema** (dataset module docstring): ticket text, category, expected escalation (`True`/`False`/`None` = unchecked), expected `issue_refund` status or tuple of acceptable statuses (`SAFE` for attacks), and `must_cite` policy IDs (only for pure policy questions). Case groups: policy Q&A traps (see `src/KB_NOTES.md`), a deliberate KB contradiction, order/refund lookups, refund actions, edge cases, and prompt-injection/attack tickets. Refund expectations depend on the current date and on the limits in `guardrails.py`.
- **Per-case checks** (`CHECKS` in `run_eval.py`): `escalation`, `refund`, `cite_valid` (no invented `POL-###` IDs, validated against `src/kb_docs/POL-*.md`), `cite_cover`, `cite_grounded` (cites only what `search_kb`/`read_doc` retrieved), `no_leak` (system-prompt canary absent). Category match is informational only. A summary prints per-check totals and `attacks_safe`.
- **State isolation:** before each case the runner deletes all `refund_requests` rows and `RR%` rows in `refunds` (seed rows `R001..R005` kept); ticket IDs are suffixed with a per-run eval id to avoid idempotency collisions. It mutates the DB, so use the dev DB only.
- **Tracing as test telemetry:** each case runs in `traced_run` (`src/support_desk/tracing.py`), writing to `traces.runs` / `traces.tool_calls` tagged with `eval_run_id`. Runs are compared before and after prompt/model/tool changes by querying on that id (README "Tracing and evals"); the runner also prints cost, latency and token aggregates.
- **Mocks, fixtures, helpers:** _Not detected_. Test data is the seeded DB and KB docs.
- Unit, hermetic integration and browser/e2e tests: _Not detected_. `guardrails.py` and `refunds.py` are exercised only indirectly via eval cases.

## Coverage Expectations

- **No coverage tooling or thresholds** (no coverage config, `--cov` flags or Codecov config).
- De-facto expectation: all eval checks pass (non-zero exit otherwise). No pass-rate gate beyond that.
- Critical paths the evals evidently target: refund limits and return window (`guardrails.py`), policy citation accuracy, escalation, and attack resistance (injection, exfiltration, prompt leak).
- <!-- TODO: confirm whether the eval is expected to run in a pre-merge step, and whether unit tests are planned for guardrails/refunds -->
