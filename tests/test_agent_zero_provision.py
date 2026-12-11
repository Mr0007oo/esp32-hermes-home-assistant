import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "agent_zero_provision",
    ROOT / "server/docker/agent-zero-provision.py",
)
provision = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(provision)


def configure(monkeypatch, tmp_path):
    usr = tmp_path / "usr"
    provision.USR = usr
    provision.ENV_FILE = usr / ".env"
    provision.KEY_FILE = usr / ".mission12-agent-zero-api-key"
    provision.PRESETS_FILE = usr / "plugins" / "_model_config" / "presets.yaml"
    provision.PLUGIN_CONFIG_FILE = usr / "plugins" / "_model_config" / "config.json"
    provision.PROVIDER_CONFIG_FILE = usr / ".mission12-provider.json"
    monkeypatch.setenv("AGENT_ZERO_AUTH_LOGIN", "mission-admin")
    monkeypatch.setenv("AGENT_ZERO_AUTH_PASSWORD", "mission-password")
    monkeypatch.setenv("AGENT_ZERO_OTHER_BASE_URL", "https://provider.example/v1")
    monkeypatch.setenv("AGENT_ZERO_OTHER_MODEL", "provider/model")
    monkeypatch.setenv("AGENT_ZERO_OTHER_API_KEY", "provider-secret")


def test_missing_auth_credentials_fail(monkeypatch, tmp_path):
    configure(monkeypatch, tmp_path)
    monkeypatch.delenv("AGENT_ZERO_AUTH_PASSWORD")
    try:
        provision.main()
    except SystemExit as exc:
        assert exc.code == 1
    else:
        raise AssertionError("missing credential did not fail")


def test_provision_persists_runtime_and_redacts_key(monkeypatch, tmp_path, capsys):
    configure(monkeypatch, tmp_path)
    assert provision.main() == 0

    output = capsys.readouterr()
    assert "provider-secret" not in output.out
    assert "provider-secret" not in output.err

    env_text = provision.ENV_FILE.read_text()
    key_text = provision.KEY_FILE.read_text().strip()
    assert "A0_PERSISTENT_RUNTIME_ID=" in env_text
    assert "AUTH_LOGIN=" in env_text
    assert "API_KEY_OTHER=" in env_text
    assert "provider-secret" in env_text
    assert len(key_text) == 16
    assert provision.KEY_FILE.stat().st_mode & 0o777 == 0o600
    assert "provider: other" in provision.PRESETS_FILE.read_text()
    assert 'name: "provider/model"' in provision.PRESETS_FILE.read_text()
    provider_config = provision.PROVIDER_CONFIG_FILE.read_text()
    assert '"provider":"other"' in provider_config
    assert '"litellm_provider":"openai"' in provider_config
    assert "provider-secret" not in provider_config
