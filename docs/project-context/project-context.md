# Project Context

## Repository Purpose

A local learning project for agentic AI architecture, built as an e-commerce customer support desk assistant (README: "Local learning project for agentic AI architecture"). It answers customer tickets about orders, refunds and store policy using an OpenAI model, a Postgres database of customers/orders/refunds, and a markdown policy knowledge base. Audience: the developer(s) learning and experimenting with agents, plus whoever runs the CLIs, the Chainlit chat UI or the eval runner. It is an application, not a published library.

Three entry points exist side by side: a single tool-using agent (`agent.py`, direct tools; `agent_mcp.py`, MCP client), a multi-agent ticket-to-draft pipeline (`pipeline.py`, `pipeline_cli.py`), and a Chainlit chat UI over the pipeline (`chat_ui.py`).

## Design Principles

**Architecture:**
- Python 3.12 app under `src/support_desk/`; run with `PYTHONPATH=src`. Infrastructure: Postgres (Docker), OpenAI API, Chroma + sentence-transformers embeddings for KB search.
- MCP is the tool boundary for the MCP agent (`agent_mcp.py`), the pipeline workers and the chat UI: `mcp_server.py` (stdio) executes their tool calls, and pipeline workers share one `ClientSession`. The pipeline never calls `tools.py` directly. The exception is the Day 2 direct-tool agent (`agent.py`), which calls `tools.py` via `run_tool` in-process.
- Pipeline shape: triage (structured pydantic output, one retry; also sees the last few earlier customer messages of the conversation) -> routing in code (`attack`/`out_of_scope` skip both workers, `unknown`/`multi_intent` run both, otherwise the triage `needs_policy`/`needs_account` flags decide) -> research and account workers run in parallel -> code-assembled, redacted brief (no model) -> drafter with no tools that sees only the brief. Workers and drafter receive the ticket, triage summary and brief, never the conversation history.
- Progress hook: `run_pipeline(..., on_stage=None)` accepts an optional async `StageHook(stage, event, output)` called with `start`/`end` events for `triage`, `research`, `account` and `drafter`. Hook calls are best effort (`_notify` swallows hook exceptions) so a UI failure never breaks the pipeline.
- Verbosity: `PIPELINE_VERBOSE=1` (read once as `VERBOSE` in `pipeline.py`) switches on internals. In `pipeline_cli.py` it chooses `result.render()` (full internals) over `reply_text` (subject, body and an escalation flag only); in `pipeline.py` it prints redacted per-tool-call lines. In `chat_ui.py` it (`SHOW_DETAILS`) decides whether `on_stage` is passed, so per-stage steps and a usage summary appear; otherwise a transient "Looking into your request" indicator is removed and only the reply is shown.
- Chat UI: `chat_ui.py` (Chainlit) keeps a per-session `ticket_id` (`ui-<hex>`) and customer-message `history`, opens one MCP stdio session per message, and renders the draft as subject, body and an escalation warning. It disables Chainlit's data layer (`@cl.data_layer` returning None) because `DATABASE_URL` is the support DB, not a Chainlit history store.
- Least privilege and read-only pipeline: per-worker tool allowlists (`search_kb` for research; `lookup_customer`, `list_orders`, `get_refund_status` for account), so `issue_refund` is never offered to the pipeline. Customer verification is enforced server-side per `ticket_id` (server ignores model-supplied customer ids; a host-supplied `customer_id` in `_meta` is trusted first).
- Deterministic guardrails around the model: refund limits and return window live in `guardrails.py`/`refunds.py` (auto-approve, hard cap, pending human approval via `review.py`), not in prompts.
- Privacy and safety: `redact.py` masks cards, emails and phones (plus caller-supplied `known_names`, though no current caller passes any) before storing traces, audit logs and building briefs; the drafter's citations are checked against retrieved sources; customer/model text is treated as untrusted.
- Failure handling: tool errors are returned to the model as `{"error": ...}` data; loops are capped (`MAX_ITERATIONS`, `PIPELINE_MAX_ITER`); failed trace saves never break the agent.
- Observability and evaluation: `tracing.py` records runs and tool calls to Postgres (`traces` schema); `src/evals/` runs synthetic tickets through the single MCP agent (not the pipeline), graded by deterministic checks (escalation, refund status, citation validity/coverage/grounding, no prompt leak) to compare prompt/model/tool changes.
- Configuration via environment (`.env`, see `.env.example`): `OPENAI_API_KEY` (required), `COPILOT_MODEL`, `TRIAGE_MODEL`, `WORKER_MODEL`, `DRAFTER_MODEL`, `PIPELINE_MAX_ITER`, `PIPELINE_VERBOSE` (`1` shows pipeline internals in the CLI and chat UI), `CHROMA_DIR`, `KB_DIR`, `DATABASE_URL` (required).

**API conventions:**
- Policy documents are identified `POL-NNN` (markdown with front matter in `src/kb_docs/`) and cited by that ID in answers.
- `<meta>{"category": ..., "escalate": ...}</meta>` reply suffix: requested only when the eval runner appends `META_INSTRUCTIONS` (`agent_mcp.py`) to the system prompt; `run_eval.py` parses it, and `traced_turn` strips it before display. The interactive CLIs do not request it.
- Tool names are snake_case. MCP server (`mcp_server.py`): `lookup_customer`, `list_orders`, `get_refund_status`, `search_kb`, `issue_refund`. Direct-tool agent (`tools.py`): `lookup_customer`, `list_orders`, `get_refund_status`, `search_kb`, `search_kb_keyword`, `read_doc` (no `issue_refund`). The README describes KB docs as MCP resources (`doc://kb/POL-001`), but `mcp_server.py` registers no resource handlers.
- MCP calls carry `meta={"ticket_id": ...}` (`agent_mcp.py`, `pipeline.py`); the pipeline and chat UI derive `ticket_id` per conversation (`cli-<hex>`, `ui-<hex>`).
- The MCP server must never `print()` to stdout (reserved for the protocol); log to stderr.
- `issue_refund` (MCP tool, decided in `refunds.py`) returns one of the statuses `executed`, `pending_approval`, `rejected`.
- Models are priced via the `PRICING` table in `tracing.py`; unknown models cost zero.
- <!-- TODO: confirm any code-style or naming rules the author wants enforced (none are declared in the repo) -->

## Domain Terminology

| Term | Definition |
|------|------------|
| Ticket | A customer support message/conversation, identified by `ticket_id`; the unit of verification and tracing. |
| Triage | First pipeline stage: classifies category, urgency, PII flag and sets `needs_policy` / `needs_account` routing flags (`Triage` pydantic model). |
| Research worker | Pipeline worker that uses `search_kb` to find relevant policy. |
| Account worker | Pipeline worker that uses customer/order/refund tools; must call `lookup_customer` first. |
| Brief | Redacted, code-assembled summary of worker output that is the drafter's only input. |
| Stage / `on_stage` | A pipeline step (`triage`, `research`, `account`, `drafter`); the optional hook receives start/end events with the stage output for progress display. |
| Drafter | Final tool-less model stage that writes the customer reply from the brief. |
| Category | Ticket type such as returns, refund_timeline, shipping, delayed_order, cancellation, damaged_item, warranty, returns_conflict, escalation, data_privacy; also `attack`, `out_of_scope`, `multi_intent`, `unknown`. |
| KB / POL-NNN | Knowledge base of policy markdown docs (`POL-NNN-*.md`, with front matter) in `src/kb_docs/`. |
| Returns conflict | Deliberate contradiction: POL-001 (30-day returns) vs POL-012 (60-day Extended Returns Program); answer key in `src/KB_NOTES.md`. |
| Auto-approve limit / hard cap | Refund thresholds in `guardrails.py` (50.00 auto-approve, 500.00 hard cap); `RETURN_WINDOW_DAYS` is 30. |
| Pending approval | Refund request held in `refund_requests` for a human reviewer (`review.py`); not issued to the customer. |
| Verification | Server-side per-ticket proof of customer identity via `lookup_customer` before order/refund data is returned. |
| MCP | Model Context Protocol; `mcp_server.py` exposes tools over stdio to the agent clients (KB resources are described in the README but not implemented). |
| Trace / run | Flight-recorder rows in `traces.runs` and `traces.tool_calls`, tagged with `eval_run_id` for evals. |
| Eval | Run of synthetic tickets in `src/evals/dataset.py` graded by deterministic checks; attack tickets also get an `attacks_safe` score. |
| Audit log | JSONL event log at `logs/audit.jsonl`, redacted. |
| Redaction | Masking of card/email/phone as `[CARD]`, `[EMAIL]`, `[PHONE]`; caller-supplied known names become `[NAME]` (no current caller passes names). |
