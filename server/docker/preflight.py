#!/usr/bin/env python3
"""Validate local deployment configuration without printing secret values."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from urllib.parse import urlparse


REQUIRED_SECRETS = {
    "ADMIN_PASSWORD": 1,
    "ADMIN_SESSION_SECRET": 32,
    "ESP32_API_KEY": 32,
    "MCP_CLIENT_API_KEY": 32,
}
PLACEHOLDER_MARKERS = ("replace-with", "change-me", "changeme", "your-", "example", "test-")
URL_FIELDS = (
    "AGENT_ZERO_BASE_URL",
    "AGENT_ZERO_OTHER_BASE_URL",
    "HOME_ASSISTANT_BASE_URL",
    "ASSISTANT_API_BASE_URL",
    "SEARXNG_BASE_URL",
)


def load_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for line_number, raw_line in enumerate(path.read_text().splitlines(), 1):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ValueError(f"{path}:{line_number}: expected KEY=VALUE")
        key, value = line.split("=", 1)
        key = key.strip()
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key):
            raise ValueError(f"{path}:{line_number}: invalid variable name")
        values[key] = value.strip().strip("\"'")
    return values


def validate(
    values: dict[str, str],
    require_integrations: bool = False,
    profile: str | None = None,
) -> list[str]:
    """Validate base configuration and the explicitly selected Compose profile.

    ``require_integrations`` is retained for callers from Mission 11. When it
    is used, it preserves the old behavior of requiring both Agent Zero and
    Home Assistant. New callers should select a profile explicitly so an
    Agent Zero-only deployment does not require Home Assistant credentials.
    """
    errors: list[str] = []
    for name, minimum in REQUIRED_SECRETS.items():
        value = values.get(name, "")
        if not value:
            errors.append(f"{name}: missing")
        elif value.lower().startswith(PLACEHOLDER_MARKERS):
            errors.append(f"{name}: placeholder value")
        elif len(value.encode()) < minimum:
            errors.append(f"{name}: shorter than {minimum} bytes")
    if not values.get("ADMIN_USERNAME", "").strip():
        errors.append("ADMIN_USERNAME: missing")
    selected_profile = profile
    if selected_profile is None:
        selected_profile = "all" if require_integrations else "none"
    if selected_profile not in {"none", "agentic", "smarthome", "research", "all"}:
        return [f"profile: unsupported value '{selected_profile}'"]

    require_agentic = selected_profile in {"agentic", "all"}
    require_smarthome = selected_profile in {"smarthome", "all"}
    if require_agentic:
        for name in ("AGENT_ZERO_BASE_URL", "AGENT_ZERO_AUTH_LOGIN", "AGENT_ZERO_AUTH_PASSWORD"):
            value = values.get(name, "")
            if not value:
                errors.append(f"{name}: missing")
            elif value.lower().startswith(PLACEHOLDER_MARKERS):
                errors.append(f"{name}: placeholder value")
        for name in ("AGENT_ZERO_OTHER_BASE_URL", "AGENT_ZERO_OTHER_MODEL", "AGENT_ZERO_OTHER_API_KEY"):
            value = values.get(name, "")
            if not value:
                errors.append(f"{name}: missing")
            elif value.lower().startswith(PLACEHOLDER_MARKERS):
                errors.append(f"{name}: placeholder value")
    if require_smarthome:
        for name in ("HOME_ASSISTANT_BASE_URL", "HOME_ASSISTANT_TOKEN"):
            value = values.get(name, "")
            if not value:
                errors.append(f"{name}: missing")
            elif value.lower().startswith(PLACEHOLDER_MARKERS):
                errors.append(f"{name}: placeholder value")
    if selected_profile in {"research", "all"}:
        searxng_secret = values.get("SEARXNG_SECRET", "")
        if not searxng_secret:
            errors.append("SEARXNG_SECRET: missing")
        elif searxng_secret.lower().startswith(PLACEHOLDER_MARKERS):
            errors.append("SEARXNG_SECRET: placeholder value")
        elif len(searxng_secret.encode()) < 32:
            errors.append("SEARXNG_SECRET: shorter than 32 bytes")
    for name in URL_FIELDS:
        value = values.get(name, "")
        if value:
            parsed = urlparse(value)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                errors.append(f"{name}: invalid URL format")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--env-file", type=Path, default=Path(".env"))
    parser.add_argument(
        "--profile",
        choices=("none", "agentic", "smarthome", "research", "all"),
        default="none",
        help="Compose profile(s) whose credentials must be configured",
    )
    parser.add_argument(
        "--allow-unconfigured-integrations",
        action="store_true",
        help="Deprecated compatibility switch; equivalent to --profile none",
    )
    args = parser.parse_args()
    if not args.env_file.is_file():
        print(f"Configuration preflight failed: {args.env_file} does not exist.", file=sys.stderr)
        print("Copy .env.example to .env locally and replace every placeholder.", file=sys.stderr)
        return 2
    try:
        values = load_env(args.env_file)
    except (OSError, ValueError) as exc:
        print(f"Configuration preflight failed: {exc}", file=sys.stderr)
        return 2
    profile = "none" if args.allow_unconfigured_integrations else args.profile
    errors = validate(values, profile=profile)
    if errors:
        print("Configuration preflight failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    print("Configuration preflight passed: required values are present and valid-format.")
    print("Secret contents were not displayed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
