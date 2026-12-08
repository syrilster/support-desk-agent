import uuid

import chainlit as cl
from chainlit.utils import utc_now
from mcp import ClientSession
from mcp.client.stdio import stdio_client

from support_desk.agent_mcp import SERVER
from support_desk.config import get_async_client
from support_desk.pipeline import VERBOSE, run_pipeline

client = get_async_client()

# Normal runs show only a "working" indicator and the reply.
# PIPELINE_VERBOSE=1 also shows each stage's output and token usage.
SHOW_DETAILS = VERBOSE
PROGRESS_LABEL = "Looking into your request"

STAGE_NAMES = {
    "triage": "Triage",
    "research": "Policy research",
    "account": "Account lookup",
    "drafter": "Drafting reply",
}


@cl.data_layer
def no_persistence():
    # Our DATABASE_URL is the support DB, not a Chainlit history store.
    # Without this hook Chainlit sees DATABASE_URL and tries to persist threads there.
    return None


@cl.on_chat_start
async def start():
    cl.user_session.set("ticket_id", f"ui-{uuid.uuid4().hex[:8]}")
    cl.user_session.set("history", [])
    await cl.Message("Hi, I'm the support desk assistant. Include your email and ask away.").send()


@cl.on_message
async def on_message(msg: cl.Message):
    ticket_id = cl.user_session.get("ticket_id")
    history = cl.user_session.get("history")

    # The progress step shimmers from the moment the message arrives, so the user
    # sees activity while the MCP server starts and each stage runs.
    progress = cl.Step(name=PROGRESS_LABEL, default_open=SHOW_DETAILS)
    progress.start = utc_now()
    await progress.send()
    open_steps: dict[str, cl.Step] = {}

    async def on_stage(stage: str, event: str, output: str) -> None:
        if event == "start":
            step = cl.Step(name=STAGE_NAMES.get(stage, stage), parent_id=progress.id)
            step.start = utc_now()
            open_steps[stage] = step
            await step.send()
        elif step := open_steps.pop(stage, None):
            step.output = output
            step.end = utc_now()
            await step.update()

    try:
        # One MCP session per message: simple and safe, a bit slower.
        async with stdio_client(SERVER) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                tools = (await session.list_tools()).tools
                result = await run_pipeline(
                    client, session, msg.content, tools, ticket_id, history,
                    on_stage=on_stage if SHOW_DETAILS else None,
                )
    except Exception:
        # Stop any spinners still running and leave a visible failure marker.
        for step in open_steps.values():
            step.output, step.is_error, step.end = "failed", True, utc_now()
            await step.update()
        progress.output = "Sorry, something went wrong. Please try again."
        progress.is_error, progress.end = True, utc_now()
        await progress.update()
        raise

    if SHOW_DETAILS:
        async with cl.Step(name="Usage", parent_id=progress.id) as s:
            s.output = "\n".join(
                f"{u.stage:<9} {u.model:<12} {u.in_tok}+{u.out_tok} tok  {u.ms:.0f} ms"
                for u in result.stages
            )
        progress.output = f"Done in {result.latency_ms / 1000:.1f} s"
        progress.end = utc_now()
        await progress.update()
    else:
        await progress.remove()   # the indicator disappears once the reply is ready

    history.append(msg.content)

    d = result.draft
    flag = "\n\n⚠️ **Escalate to a human**" if d.escalate else ""
    await cl.Message(f"**{d.subject}**\n\n{d.body}{flag}").send()
