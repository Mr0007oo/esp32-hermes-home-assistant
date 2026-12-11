#!/usr/bin/env python3
from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import sys
from pathlib import Path
from urllib.parse import urlparse


USR = Path("/a0/usr")
ENV_FILE = USR / ".env"
KEY_FILE = USR / ".mission12-agent-zero-api-key"
PRESETS_FILE = USR / "plugins" / "_model_config" / "presets.yaml"
PLUGIN_CONFIG_FILE = USR / "plugins" / "_model_config" / "config.json"
PROVIDER_CONFIG_FILE = USR / ".mission12-provider.json"


def fail(message: str) -> None:
    print(f"Agent Zero provisioning failed: {message}", file=sys.stderr)
    raise SystemExit(1)


def env_value(name: str) -> str:
    return os.environ.get(name, "").strip()


def read_env() -> dict[str, str]:
    values: dict[str, str] = {}
    if not ENV_FILE.exists():
        return values
    for raw_line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def quote(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


def write_env(values: dict[str, str]) -> None:
    existing = read_env()
    existing.update(values)
    lines = [f"{key}={quote(value)}" for key, value in sorted(existing.items())]
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    ENV_FILE.chmod(0o600)


def yaml_quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=True)


def write_presets(name: str, base_url: str, model: str) -> None:
    PRESETS_FILE.parent.mkdir(parents=True, exist_ok=True)
    presets = f'''- name: Default
  chat:
    provider: other
    name: {yaml_quote(model)}
    api_base: {yaml_quote(base_url)}
    ctx_length: 128000
    ctx_history: 0.7
    vision: false
    max_embeds: 10
    rl_requests: 0
    rl_input: 0
    rl_output: 0
    kwargs:
      custom_llm_provider: openai
      a0_api_mode: chat
'''
    PRESETS_FILE.write_text(presets, encoding="utf-8")
    PRESETS_FILE.chmod(0o600)

    PLUGIN_CONFIG_FILE.write_text(
        json.dumps({"model_preset": name}, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    PLUGIN_CONFIG_FILE.chmod(0o600)

    PROVIDER_CONFIG_FILE.write_text(
        json.dumps({
            "provider": "other",
            "litellm_provider": "openai",
            "mode": "chat",
            "model": model,
            "api_base": base_url,
        }, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )
    PROVIDER_CONFIG_FILE.chmod(0o600)


def main() -> int:
    login = env_value("AGENT_ZERO_AUTH_LOGIN")
    password = env_value("AGENT_ZERO_AUTH_PASSWORD")
    base_url = env_value("AGENT_ZERO_OTHER_BASE_URL")
    model = env_value("AGENT_ZERO_OTHER_MODEL")
    provider_key = env_value("AGENT_ZERO_OTHER_API_KEY")

    if not login:
        fail("AGENT_ZERO_AUTH_LOGIN is missing")
    if not password:
        fail("AGENT_ZERO_AUTH_PASSWORD is missing")
    if not base_url:
        fail("AGENT_ZERO_OTHER_BASE_URL is missing")
    parsed = urlparse(base_url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        fail("AGENT_ZERO_OTHER_BASE_URL is invalid")
    if not model:
        fail("AGENT_ZERO_OTHER_MODEL is missing")
    if not provider_key:
        fail("AGENT_ZERO_OTHER_API_KEY is missing")

    USR.mkdir(parents=True, exist_ok=True)
    existing = read_env()
    runtime_id = existing.get("A0_PERSISTENT_RUNTIME_ID") or secrets.token_hex(16)

    write_env({
        "A0_PERSISTENT_RUNTIME_ID": runtime_id,
        "AUTH_LOGIN": login,
        "AUTH_PASSWORD": password,
        "API_KEY_OTHER": provider_key,
    })

    token_bytes = hashlib.sha256(f"{runtime_id}:{login}:{password}".encode()).digest()
    effective_token = base64.urlsafe_b64encode(token_bytes).decode().replace("=", "")[:16]
    KEY_FILE.write_text(effective_token + "\n", encoding="utf-8")
    KEY_FILE.chmod(0o600)

    write_presets("Default", base_url, model)
    print("Agent Zero provisioning completed without exposing secrets.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
