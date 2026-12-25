"""Print the newest trace of a ticket from Jaeger: uv run python -m scripts.show_trace --ticket T-1042"""

import argparse
import base64
import json
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from agent import telemetry

JAEGER = "http://localhost:16686"


def fetch_spans(jaeger: str) -> list[tuple[dict, dict]]:
    """(resource attributes, span) for every span of the last day."""
    now = datetime.now(timezone.utc)
    query = urllib.parse.urlencode(
        {
            "query.service_name": telemetry.SERVICE_NAME,
            "query.start_time_min": (now - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "query.start_time_max": (now + timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "query.search_depth": 100,
        }
    )
    with urllib.request.urlopen(f"{jaeger}/api/v3/traces?{query}", timeout=10) as response:
        text = response.read().decode().strip()
    spans = []
    decoder = json.JSONDecoder()
    while text:  # the answer can be several JSON objects in a row
        document, end = decoder.raw_decode(text)
        text = text[end:].strip()
        for group in document.get("result", document).get("resourceSpans", []):
            resource = attributes(group.get("resource", {}))
            for scope in group.get("scopeSpans", []):
                spans.extend((resource, span) for span in scope.get("spans", []))
    return spans


def attributes(item: dict) -> dict:
    return {a["key"]: next(iter(a["value"].values()), "") for a in item.get("attributes", [])}


def hex_id(value: str) -> str:
    """Trace and span ids come as hex or as base64."""
    try:
        int(value, 16)
        return value
    except ValueError:
        return base64.b64decode(value).hex()


def newest_trace(spans: list[tuple[dict, dict]], ticket_id: str) -> list[dict]:
    traces: dict[str, list[dict]] = {}
    mine = {hex_id(s["traceId"]) for resource, s in spans if resource.get("ledgerly.ticket") == ticket_id}
    for _, span in spans:
        if hex_id(span["traceId"]) in mine:
            traces.setdefault(hex_id(span["traceId"]), []).append(span)
    if not traces:
        return []
    return max(traces.values(), key=lambda trace: min(int(s["startTimeUnixNano"]) for s in trace))


def describe(span: dict) -> str:
    data = attributes(span)
    name = span["name"].removeprefix("claude_code.")
    if name == "llm_request":
        return f"{name} {data.get('model', '')}  input: {data.get('input_tokens', 0)}  output: {data.get('output_tokens', 0)}"
    if name == "tool":
        tool = data.get("tool_name") or data.get("tool_name_safe", "")
        output = "(none)"
        for event in span.get("events", []):
            if event["name"] == "tool.output":
                output = str(attributes(event).get("output", ""))[:150]
        return f"{name} {tool}  tool.output: {output}"
    return name


def print_tree(trace: list[dict]) -> None:
    children: dict[str, list[dict]] = {}
    ids = {hex_id(s["spanId"]) for s in trace}
    for span in trace:
        parent = hex_id(span["parentSpanId"]) if span.get("parentSpanId") else ""
        children.setdefault(parent if parent in ids else "", []).append(span)

    def walk(parent: str, depth: int) -> None:
        for span in sorted(children.get(parent, []), key=lambda s: int(s["startTimeUnixNano"])):
            # the two inner spans of a tool add nothing; the spans of a worker show under the Agent tool
            inner = span["name"].endswith((".blocked_on_user", ".execution"))
            if not inner:
                print("  " * depth + describe(span))
            walk(hex_id(span["spanId"]), depth if inner else depth + 1)

    walk("", 0)


def main() -> int:
    parser = argparse.ArgumentParser(description="Print the newest trace of a ticket.")
    parser.add_argument("--ticket", required=True)
    parser.add_argument("--jaeger", default=JAEGER)
    args = parser.parse_args()
    try:
        trace = newest_trace(fetch_spans(args.jaeger), args.ticket)
    except OSError as error:
        print(f"no answer from Jaeger ({error}); start it with: docker compose up -d --wait")
        return 1
    if not trace:
        print(f"no trace for {args.ticket}")
        return 1
    print_tree(trace)
    print(f"{args.jaeger}/trace/{hex_id(trace[0]['traceId'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
