"""Tracing: the CLI sends OpenTelemetry spans, a profile says how much of the content goes into them."""

import os

from agent import config

SERVICE_NAME = "ledgerly-agent"


def profile_env() -> dict[str, str]:
    """The variables of config/telemetry.<LEDGERLY_PROFILE>.env; without a profile, `prod`: no content."""
    path = config.ROOT / "config" / f"telemetry.{os.environ.get('LEDGERLY_PROFILE', 'prod')}.env"
    lines = (line.strip() for line in path.read_text().splitlines())
    return dict(line.split("=", 1) for line in lines if line and not line.startswith("#"))


def apply(options, ticket_id: str) -> None:
    """Add the profile and the ticket id to the variables of the run; what `options.env` already has stays."""
    own = {"OTEL_SERVICE_NAME": SERVICE_NAME, "OTEL_RESOURCE_ATTRIBUTES": f"ledgerly.ticket={ticket_id}"}
    options.env = {**profile_env(), **own, **options.env}
