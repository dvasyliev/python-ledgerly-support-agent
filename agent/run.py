"""Run the agent on one ticket: python -m agent.run --ticket T-1042"""

import argparse
import asyncio
import contextlib
import json
import time
from datetime import datetime

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultError,
    ResultMessage,
    SystemMessage,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
    UserMessage,
    query,
)

from agent import config, db, prompt, state, supervisor, tools

# the step that is done when a worker of this kind returns
STEPS = {"researcher": "research", "replier": "reply"}


def task_prompt(ticket: dict) -> str:
    return f"Ticket {ticket['id']}.\nSubject: {ticket['subject']}\n\n{ticket['body']}"


def build_options(ticket: dict) -> ClaudeAgentOptions:
    now = datetime.now().isoformat(timespec="minutes")
    return ClaudeAgentOptions(
        model=config.MODEL,
        system_prompt=prompt.build_system_prompt("v1", db.describe_customer(ticket), now),
        mcp_servers={tools.SERVER_NAME: tools.build_server(ticket)},
        tools=[],
        allowed_tools=tools.ALLOWED_TOOLS,
        setting_sources=[],
        max_turns=8,
        env={"ENABLE_CLAUDEAI_MCP_SERVERS": "false"},
    )


def short(name: str) -> str:
    return name.removeprefix(f"mcp__{tools.SERVER_NAME}__")


def result_text(content) -> str:
    if isinstance(content, list):
        return " ".join(part.get("text", "") for part in content if isinstance(part, dict))
    return str(content or "")


def show(message, names: dict[str, str], workers: dict[str, str], top: str) -> None:
    """Print one message with the label of the agent that sent it.

    `names` maps a tool call id to the tool name; `workers` maps the id of an Agent call to the worker's label.
    """
    label = workers.get(getattr(message, "parent_tool_use_id", None), top)
    if isinstance(message, AssistantMessage):
        for block in message.content:
            if isinstance(block, TextBlock) and block.text.strip():
                print(f"[{label}] {block.text.strip()}")
            elif isinstance(block, ToolUseBlock):
                names[block.id] = short(block.name)
                if block.name == "Agent":
                    kind = block.input.get("subagent_type", "worker")
                    number = 1 + sum(w.startswith(f"{kind} ") for w in workers.values())
                    workers[block.id] = f"{kind} {number}"
                print(f"[{label}] call {names[block.id]} {json.dumps(block.input)}")
    elif isinstance(message, UserMessage) and isinstance(message.content, list):
        for block in message.content:
            if isinstance(block, ToolResultBlock):
                text = result_text(block.content)
                if block.is_error:
                    print(f"[{label}] tool error: {text[:300]}")
                else:
                    print(f"[{label}] result of {names.get(block.tool_use_id, '?')}: {text[:300]}")
    elif isinstance(message, ResultMessage):
        usage = message.usage or {}
        print(
            f"cost: ${message.total_cost_usd or 0.0:.4f}  input: {usage.get('input_tokens', 0)}"
            f"  output: {usage.get('output_tokens', 0)}"
        )


def save_progress(saved: dict, message, workers: dict[str, str]) -> None:
    """Keep the session id and every finished worker step on disk. Call it after `show`."""
    if isinstance(message, SystemMessage) and message.subtype == "init":
        saved["session_id"] = message.data["session_id"]
        state.save(saved)
    elif isinstance(message, UserMessage) and isinstance(message.content, list):
        for block in message.content:
            if isinstance(block, ToolResultBlock) and block.tool_use_id in workers and not block.is_error:
                kind = workers[block.tool_use_id].split()[0]
                if kind in STEPS:
                    state.finish_step(saved, STEPS[kind])


async def run(ticket_id: str, solo: bool = False, resume: bool = False) -> int:
    ticket = db.get_ticket(ticket_id)
    if ticket is None:
        print(f"unknown ticket {ticket_id} (run: uv run python -m agent.seed)")
        return 1
    print(f"ticket: {ticket['id']} {ticket['subject']}")
    if solo:
        options, top = build_options(ticket), "agent"
    else:
        options, top = supervisor.build_supervisor_options(ticket), "supervisor"
    task = task_prompt(ticket)
    if resume:
        saved = state.load(ticket_id)
        if not saved["session_id"]:
            print(f"nothing to resume for {ticket_id}: no saved session")
            return 1
        options.resume = saved["session_id"]
        done = ", ".join(saved["done"]) or "none"
        task = f"Continue ticket {ticket_id}. Steps already done: {done}. Do not repeat them."
        print(f"resume: session {saved['session_id']} (done: {done})")
    else:
        saved = state.new(ticket_id)
        state.save(saved)
    names: dict[str, str] = {}
    workers: dict[str, str] = {}
    started = time.monotonic()
    try:
        async with contextlib.aclosing(query(prompt=task, options=options)) as messages:
            async for message in messages:
                show(message, names, workers, top)
                save_progress(saved, message, workers)
    except state.SimulatedCrash as crash:
        print(crash)
        return 1
    except ResultError as error:
        print(f"run failed: {error}")
        db.set_ticket_status(ticket_id, "failed")
        return 1
    finally:
        print(f"time: {time.monotonic() - started:.1f}s")
    db.set_ticket_status(ticket_id, "answered")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the support agent on one ticket.")
    parser.add_argument("--ticket", required=True)
    parser.add_argument("--solo", action="store_true", help="one agent, without workers")
    parser.add_argument("--resume", action="store_true", help="continue the saved session of the ticket")
    args = parser.parse_args()
    return asyncio.run(run(args.ticket, args.solo, args.resume))


if __name__ == "__main__":
    raise SystemExit(main())
