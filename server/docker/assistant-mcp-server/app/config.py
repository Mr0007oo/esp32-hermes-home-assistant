import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    dashboard_title: str
    assistant_name: str
    agent_persona_name: str
    agent_persona_prompt: str
    creator_name: str
    creator_details: str
    project_description: str
    esp32_base_url: str
    device_id: str
    heartbeat_timeout: int
    simulation: bool
    whisper_base_url: str
    kokoro_base_url: str
    tts_language: str
    tts_gender: str
    admin_username: str
    admin_password: str
    admin_session_secret: str
    admin_cookie_secure: bool
    esp32_api_key: str
    mcp_client_api_key: str
    require_command_approval: bool
    approval_timeout_sec: int
    cors_allowed_origins: tuple[str, ...]
    unit_test_mode: bool
    agent_zero_base_url: str
    agent_zero_api_key: str
    agent_zero_api_path: str
    agent_zero_timeout_sec: int
    home_assistant_base_url: str
    home_assistant_token: str
    home_assistant_timeout_sec: int
    home_assistant_verify_attempts: int
    searxng_base_url: str

    @classmethod
    def from_env(cls) -> "Settings":
        settings = cls(
            dashboard_title=os.getenv("DASHBOARD_TITLE", "Smart Home Command Center"),
            assistant_name=os.getenv("ASSISTANT_NAME", "ESP32 Home Assistant"),
            agent_persona_name=os.getenv("AGENT_PERSONA_NAME", "JARVIS"),
            agent_persona_prompt=os.getenv(
                "AGENT_PERSONA_PROMPT",
                "Be a concise, capable home assistant. Match your tone to the configured persona "
                "while answering identity and capability questions only from the live manifest.",
            ),
            creator_name=os.getenv("CREATOR_NAME", "Achin Sahu"),
            creator_details=os.getenv("CREATOR_DETAILS", "Class 11, D.A.V. School - Ramanujan House"),
            project_description=os.getenv(
                "PROJECT_DESCRIPTION", "An ESP32 smart-home voice assistant for a school project."
            ),
            esp32_base_url=os.getenv("ESP32_BASE_URL", "").rstrip("/"),
            device_id=os.getenv("DEVICE_ID", "esp32-home-1"),
            heartbeat_timeout=max(1, int(os.getenv("ESP32_HEARTBEAT_TIMEOUT_SECONDS", "45"))),
            simulation=os.getenv("ESP32_SIMULATION", "true").lower() in {"1", "true", "yes"},
            whisper_base_url=os.getenv("WHISPER_BASE_URL", "http://127.0.0.1:8001").rstrip("/"),
            kokoro_base_url=os.getenv("KOKORO_BASE_URL", "http://127.0.0.1:8002").rstrip("/"),
            tts_language=os.getenv("TTS_LANGUAGE", "en-US"),
            tts_gender=os.getenv("TTS_GENDER", "female").lower(),
            admin_username=os.getenv("ADMIN_USERNAME", ""),
            admin_password=os.getenv("ADMIN_PASSWORD", ""),
            admin_session_secret=os.getenv("ADMIN_SESSION_SECRET", ""),
            admin_cookie_secure=os.getenv("ADMIN_COOKIE_SECURE", "false").lower() in {"1", "true", "yes"},
            esp32_api_key=os.getenv("ESP32_API_KEY", ""),
            mcp_client_api_key=os.getenv("MCP_CLIENT_API_KEY", ""),
            require_command_approval=os.getenv("REQUIRE_COMMAND_APPROVAL", "true").lower() in {
                "1", "true", "yes"
            },
            approval_timeout_sec=max(1, int(os.getenv("APPROVAL_TIMEOUT_SEC", "120"))),
            cors_allowed_origins=tuple(
                origin.strip()
                for origin in os.getenv(
                    "CORS_ALLOWED_ORIGINS",
                    "http://localhost:5173,http://127.0.0.1:5173,"
                    "http://localhost:8080,http://127.0.0.1:8080,"
                    "http://localhost:8000,http://127.0.0.1:8000,"
                    "http://localhost:5500,http://127.0.0.1:5500",
                ).split(",")
                if origin.strip()
            ),
            unit_test_mode=os.getenv("UNIT_TEST_MODE", "false").lower() in {"1", "true", "yes"},
            agent_zero_base_url=os.getenv("AGENT_ZERO_BASE_URL", "").rstrip("/"),
            agent_zero_api_key=(
                cls._read_secret_file(os.getenv("AGENT_ZERO_API_KEY_FILE", ""))
                if os.getenv("AGENT_ZERO_API_KEY_FILE")
                else os.getenv("AGENT_ZERO_API_KEY", "")
            ),
            agent_zero_api_path=os.getenv("AGENT_ZERO_API_PATH", "/api/api_message"),
            agent_zero_timeout_sec=max(1, int(os.getenv("AGENT_ZERO_TIMEOUT_SECONDS", "300"))),
            home_assistant_base_url=os.getenv("HOME_ASSISTANT_BASE_URL", "").rstrip("/"),
            home_assistant_token=os.getenv("HOME_ASSISTANT_TOKEN", ""),
            home_assistant_timeout_sec=max(1, int(os.getenv("HOME_ASSISTANT_TIMEOUT_SECONDS", "20"))),
            home_assistant_verify_attempts=max(1, int(os.getenv("HOME_ASSISTANT_VERIFY_ATTEMPTS", "5"))),
            searxng_base_url=os.getenv("SEARXNG_BASE_URL", "").rstrip("/"),
        )
        settings.validate_secrets()
        return settings

    @staticmethod
    def _read_secret_file(path: str) -> str:
        if not path:
            return ""
        try:
            with open(path, "r", encoding="utf-8") as secret_file:
                return secret_file.read().strip()
        except OSError:
            return ""

    def validate_secrets(self) -> None:
        if self.unit_test_mode:
            return
        if not self.admin_username.strip():
            raise ValueError("ADMIN_USERNAME must be configured")
        required_secrets = (
            ("ADMIN_PASSWORD", self.admin_password, None),
            ("ADMIN_SESSION_SECRET", self.admin_session_secret, 32),
            ("ESP32_API_KEY", self.esp32_api_key, 32),
            ("MCP_CLIENT_API_KEY", self.mcp_client_api_key, 32),
        )
        weak_markers = (
            "replace-with", "change-me", "changeme", "your-", "example", "test-",
        )
        for name, value, minimum in required_secrets:
            if not value:
                raise ValueError(f"{name} must be configured")
            if minimum is not None and len(value.encode()) < minimum:
                raise ValueError(f"{name} must be at least {minimum} characters")
            if value.lower().startswith(weak_markers):
                raise ValueError(f"{name} contains a weak example/default value")

    @property
    def brain_mode(self) -> str:
        return "agent_zero" if self.agent_zero_base_url and self.agent_zero_api_key else "simulation"

    @property
    def admin_auth_configured(self) -> bool:
        return bool(
            self.admin_username
            and self.admin_password
            and len(self.admin_session_secret.encode()) >= 32
        )

    @property
    def esp32_auth_configured(self) -> bool:
        return len(self.esp32_api_key.encode()) >= 32

    @property
    def mcp_auth_configured(self) -> bool:
        return len(self.mcp_client_api_key.encode()) >= 32
