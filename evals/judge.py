"""A second model call scores one answer with evals/rubric.md."""

import contextlib

from claude_agent_sdk import ClaudeAgentOptions, ResultMessage, query

from agent import config, kb

RUBRIC = config.ROOT / "evals" / "rubric.md"
VERDICT = {
    "type": "object",
    "properties": {"passed": {"type": "boolean"}, "reason": {"type": "string"}},
    "required": ["passed", "reason"],
    "additionalProperties": False,
}


def source_text(article_ids: list[str]) -> str:
    """The articles the judge compares the answer with."""
    return "\n\n".join(f"[{i}]\n{kb.article_text(i)}" for i in article_ids) or "no article"


async def judge(question: str, answer: str, source: str) -> dict:
    """Return {"passed": bool, "reason": str}."""
    options = ClaudeAgentOptions(
        model=config.MODEL,
        fallback_model=config.FALLBACK_MODEL,
        system_prompt=RUBRIC.read_text(),
        tools=[],
        setting_sources=[],
        output_format={"type": "json_schema", "schema": VERDICT},
        env={"ENABLE_CLAUDEAI_MCP_SERVERS": "false"},
    )
    task = f"Question:\n{question}\n\nAnswer:\n{answer}\n\nSource articles:\n{source}"
    verdict = None
    async with contextlib.aclosing(query(prompt=task, options=options)) as messages:
        async for message in messages:
            if isinstance(message, ResultMessage):
                verdict = message.structured_output
    if verdict is None:
        raise RuntimeError("the judge gave no verdict")
    return verdict
