"""A supervisor that sends each question of a ticket to a researcher and the reply to a replier."""

from datetime import datetime

from claude_agent_sdk import AgentDefinition, ClaudeAgentOptions

from agent import config, db, prompt, tools

SUPERVISOR_ROLE = """## Your role: supervisor

Call the researcher worker with the Agent tool once for each independent question of the ticket. Make all of these calls in one message, so the workers run at the same time. Give each worker the ticket id and its one question. Then call one replier worker with the Agent tool: give it the ticket id, the facts the researchers found and the customer's email address. Do not send email yourself."""

RESEARCHER_ROLE = """## Your role: researcher

Answer only the question you got. Find the facts with the tools and report them with the article ids. Do not write to the customer."""

REPLIER_ROLE = """## Your role: replier

Write one reply from the facts you got and send it with send_email. Refund or delete only when the ticket asks for it."""

RESEARCH_TOOLS = [
    "mcp__ledgerly__lookup_account",
    "mcp__ledgerly__list_invoices",
    "mcp__ledgerly__get_invoice",
    "mcp__ledgerly__search_kb",
]
REPLY_TOOLS = [
    "mcp__ledgerly__send_email",
    "mcp__ledgerly__issue_refund",
    "mcp__ledgerly__delete_account",
]


def build_supervisor_options(ticket: dict, version: str = "v1") -> ClaudeAgentOptions:
    now = datetime.now().isoformat(timespec="minutes")
    base = prompt.build_system_prompt(version, db.describe_customer(ticket), now)
    researcher = AgentDefinition(
        description="Researches one question of a ticket.",
        prompt=f"{base}\n\n{RESEARCHER_ROLE}",
        tools=RESEARCH_TOOLS,  # only reading tools, so a researcher can change nothing and start no workers
    )
    replier = AgentDefinition(
        description="Writes and sends the reply to the customer.",
        prompt=f"{base}\n\n{REPLIER_ROLE}",
        tools=REPLY_TOOLS,
    )
    return ClaudeAgentOptions(
        model=config.MODEL,
        system_prompt=f"{base}\n\n{SUPERVISOR_ROLE}",
        mcp_servers={tools.SERVER_NAME: tools.build_server(ticket)},
        tools=["Agent"],
        allowed_tools=["Agent", *tools.ALLOWED_TOOLS],
        agents={"researcher": researcher, "replier": replier},
        setting_sources=[],
        max_turns=8,
        # workers run in the foreground, and two calls in one message run at the same time
        env={"CLAUDE_CODE_DISABLE_BACKGROUND_TASKS": "1", "ENABLE_CLAUDEAI_MCP_SERVERS": "false"},
    )
