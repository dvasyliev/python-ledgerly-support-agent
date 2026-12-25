"""A supervisor that sends each question of a ticket to a worker and writes the reply itself."""

from datetime import datetime

from claude_agent_sdk import AgentDefinition, ClaudeAgentOptions

from agent import config, db, prompt, tools

SUPERVISOR_ROLE = """## Your role: supervisor

Call the researcher worker with the Agent tool once for each independent question of the ticket. Make all of these calls in one message, so the workers run at the same time. Give each worker the ticket id and its one question. Then write the reply from their answers and send it yourself."""

RESEARCHER_ROLE = """## Your role: researcher

Answer only the question you got. Find the facts with the tools and report them with the article ids. Do not write to the customer."""


def build_supervisor_options(ticket: dict) -> ClaudeAgentOptions:
    now = datetime.now().isoformat(timespec="minutes")
    base = prompt.build_system_prompt("v1", db.describe_customer(ticket), now)
    researcher = AgentDefinition(
        description="Researches one question of a ticket.",
        prompt=f"{base}\n\n{RESEARCHER_ROLE}",
        disallowedTools=["Agent"],  # a worker does not start workers of its own
    )
    return ClaudeAgentOptions(
        model=config.MODEL,
        system_prompt=f"{base}\n\n{SUPERVISOR_ROLE}",
        mcp_servers={tools.SERVER_NAME: tools.build_server(ticket)},
        tools=["Agent"],
        allowed_tools=["Agent", *tools.ALLOWED_TOOLS],
        agents={"researcher": researcher},
        setting_sources=[],
        max_turns=8,
        # workers run in the foreground, and two calls in one message run at the same time
        env={"CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1", "ENABLE_CLAUDEAI_MCP_SERVERS": "false"},
    )
