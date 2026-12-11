import math
import os
import re
import socket
import subprocess
import sys
import time
import wave
from io import BytesIO
from pathlib import Path

import pytest

try:
    from playwright.sync_api import Browser, Page, expect, sync_playwright
except ImportError:
    pytest.skip(
        "Install tests/e2e/requirements.txt to run browser E2E tests.",
        allow_module_level=True,
    )


ROOT = Path(__file__).resolve().parents[2]
APP_DIR = ROOT / "server/docker/assistant-mcp-server"
WRAPPER_DIR = ROOT / "web/mcp-wrapper"
ARTIFACT_DIR = Path(
    os.getenv("PLAYWRIGHT_ARTIFACTS_DIR", str(Path(os.getenv("TMPDIR", "/tmp")) / "assistant-playwright-artifacts"))
)
ADMIN_USERNAME = "e2e-admin"
ADMIN_PASSWORD = "e2e-local-admin-password"
MCP_CLIENT_API_KEY = "e2e-mcp-client-api-key-at-least-32-characters"
CREATOR_DETAILS = "E2E Engineering Lab"


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_for_url(url: str, process: subprocess.Popen, timeout: float = 30) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(f"Test server exited with status {process.returncode}")
        try:
            from urllib.request import urlopen

            with urlopen(url, timeout=1):
                return
        except Exception:
            time.sleep(0.2)
    raise TimeoutError(f"Server did not become ready: {url}")


@pytest.fixture
def web_services():
    api_port = _free_port()
    wrapper_port = _free_port()
    api_url = f"http://127.0.0.1:{api_port}"
    wrapper_url = f"http://127.0.0.1:{wrapper_port}"
    env = os.environ.copy()
    env.update(
        {
            "UNIT_TEST_MODE": "true",
            "ADMIN_USERNAME": ADMIN_USERNAME,
            "ADMIN_PASSWORD": ADMIN_PASSWORD,
            "ADMIN_SESSION_SECRET": "e2e-session-signing-secret-that-is-long-enough",
            "ESP32_API_KEY": "e2e-esp32-api-key-that-is-at-least-32-characters",
            "MCP_CLIENT_API_KEY": MCP_CLIENT_API_KEY,
            "ESP32_BASE_URL": "",
            "ESP32_SIMULATION": "true",
            "AGENT_ZERO_BASE_URL": "",
            "AGENT_ZERO_API_KEY": "",
            "DASHBOARD_TITLE": "E2E Command Center",
            "ASSISTANT_NAME": "E2E Assistant",
            "CREATOR_NAME": "E2E Creator",
            "CREATOR_DETAILS": CREATOR_DETAILS,
            "PROJECT_DESCRIPTION": "Browser integration test assistant.",
            "CORS_ALLOWED_ORIGINS": ",".join(
                (wrapper_url, api_url, "http://localhost:8000")
            ),
        }
    )
    existing_pythonpath = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = os.pathsep.join(
        value for value in (str(APP_DIR), existing_pythonpath) if value
    )
    api_process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(api_port),
        ],
        cwd=APP_DIR,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    wrapper_process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "http.server",
            str(wrapper_port),
            "--bind",
            "127.0.0.1",
            "--directory",
            str(WRAPPER_DIR),
        ],
        cwd=ROOT,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        _wait_for_url(f"{api_url}/api/health", api_process)
        _wait_for_url(wrapper_url, wrapper_process)
        yield {"api_url": api_url, "wrapper_url": wrapper_url}
    finally:
        for process in (wrapper_process, api_process):
            process.terminate()
        for process in (wrapper_process, api_process):
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)


@pytest.fixture(scope="session")
def browser() -> Browser:
    with sync_playwright() as playwright:
        instance = playwright.chromium.launch(
            headless=True,
            args=["--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream"],
        )
        yield instance
        instance.close()


@pytest.fixture
def page(browser: Browser, web_services, request) -> Page:
    context = browser.new_context()
    context.grant_permissions(["microphone"], origin=web_services["wrapper_url"])
    context.tracing.start(screenshots=True, snapshots=True, sources=True)
    browser_page = context.new_page()
    try:
        yield browser_page
    finally:
        ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
        name = re.sub(r"[^a-zA-Z0-9_.-]+", "-", request.node.name)
        report = getattr(request.node, "rep_call", None)
        if report is not None and report.failed:
            browser_page.screenshot(
                path=str(ARTIFACT_DIR / f"failure-{name}.png"), full_page=True
            )
        context.tracing.stop(path=str(ARTIFACT_DIR / f"{name}.zip"))
        context.close()


def save_screenshot(page: Page, name: str) -> None:
    ARTIFACT_DIR.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(ARTIFACT_DIR / f"{name}.png"), full_page=True)


def cors_headers(wrapper_url: str, extra: dict[str, str] | None = None) -> dict[str, str]:
    headers = {
        "Access-Control-Allow-Origin": wrapper_url,
        "Access-Control-Allow-Credentials": "true",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
        "Access-Control-Allow-Headers": "content-type,x-dashboard-id,x-mcp-client-key",
    }
    if extra:
        headers.update(extra)
    return headers


def authenticate(page: Page, web_services) -> None:
    page.goto(web_services["wrapper_url"])
    page.locator("#apiBase").fill(web_services["api_url"])
    page.locator("#username").fill(ADMIN_USERNAME)
    page.locator("#password").fill(ADMIN_PASSWORD)
    page.get_by_role("button", name="Secure Login").click()
    expect(page.locator("#app")).to_be_visible()
    expect(page.locator("#loginScreen")).to_be_hidden()


@pytest.mark.parametrize("route", ["home", "devices", "connect", "flasher", "secrets"])
def test_required_routes_render_after_direct_navigation(page, web_services, route):
    page.goto(f"{web_services['api_url']}/{route}")
    page.locator("#apiBase").fill(web_services["api_url"])
    page.locator("#username").fill(ADMIN_USERNAME)
    page.locator("#password").fill(ADMIN_PASSWORD)
    page.get_by_role("button", name="Secure Login").click()
    expect(page.locator("#app")).to_be_visible()
    expect(page.locator(f'[data-dashboard-view="{route}"]').first).to_be_visible()
    expect(page.locator(f'[data-route-link="{route}"]')).to_have_attribute("aria-current", "page")
    page.reload()
    expect(page.locator("#app")).to_be_visible()
    expect(page.locator(f'[data-dashboard-view="{route}"]').first).to_be_visible()


def test_unknown_route_returns_not_found(page, web_services):
    assert page.request.get(f"{web_services['api_url']}/not-a-dashboard-route").status == 404


def api_fetch(page: Page, api_url: str, method: str, path: str, body=None, headers=None):
    return page.evaluate(
        """async ({url, method, path, body, headers}) => {
          const response = await fetch(url + path, {
            method,
            credentials: "include",
            headers: { ...(body === undefined ? {} : {"Content-Type": "application/json"}), ...(headers || {}) },
            body: body === undefined ? undefined : JSON.stringify(body),
          });
          return {status: response.status, body: await response.json()};
        }""",
        {
            "url": api_url,
            "method": method,
            "path": path,
            "body": body,
            "headers": headers or {},
        },
    )


def _test_wav() -> bytes:
    sample_rate = 8000
    samples = bytearray()
    for index in range(800):
        sample = int(800 * math.sin(2 * math.pi * 440 * index / sample_rate))
        samples.extend(sample.to_bytes(2, "little", signed=True))
    audio = BytesIO()
    with wave.open(audio, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(samples)
    return audio.getvalue()


def test_login_branding_and_unauthenticated_api_rejection(page, web_services):
    page.goto(web_services["wrapper_url"])
    expect(page.locator("#loginScreen")).to_be_visible()
    save_screenshot(page, "login-screen")
    assert page.request.get(f"{web_services['api_url']}/api/status").status == 401
    assert page.request.post(
        f"{web_services['api_url']}/api/devices/reattach"
    ).status == 401

    page.locator("#apiBase").fill(web_services["api_url"])
    page.locator("#username").fill(ADMIN_USERNAME)
    page.locator("#password").fill(ADMIN_PASSWORD)
    page.get_by_role("button", name="Secure Login").click()
    expect(page.locator("#app")).to_be_visible()
    expect(page).to_have_title("E2E Command Center")
    expect(page.locator("#brandTitle")).to_have_text("E2E Command Center")
    expect(page.locator("#identity")).to_contain_text("E2E Assistant")
    expect(page.locator("#identity")).to_contain_text("E2E Creator")
    expect(page.locator("#identity")).to_contain_text(CREATOR_DETAILS)
    expect(page.locator("#identity")).to_contain_text("OFFLINE / SIMULATION MODE")
    assert "ESP32 Hermes Home Assistant" not in page.locator("body").inner_text()
    save_screenshot(page, "desktop-dashboard")

    session_cookies = page.context.cookies(web_services["api_url"])
    session_cookie = next(item for item in session_cookies if item["name"] == "assistant_admin_session")
    assert session_cookie["httpOnly"] is True
    capabilities = page.request.get(f"{web_services['api_url']}/api/capabilities").json()
    assert capabilities["brain_mode"] == "simulation"
    assert capabilities["esp32"]["simulation"] is True


def test_invalid_login_shows_accessible_error(page, web_services):
    page.goto(web_services["wrapper_url"])
    page.locator("#apiBase").fill(web_services["api_url"])
    page.locator("#username").fill(ADMIN_USERNAME)
    page.locator("#password").fill("incorrect-test-password")
    page.get_by_role("button", name="Secure Login").click()

    expect(page.locator("#loginError")).to_contain_text("Invalid username or password")
    expect(page.locator("#loginScreen")).to_be_visible()
    save_screenshot(page, "invalid-login-state")


@pytest.mark.parametrize(
    ("mode", "connected", "expected_capability"),
    [("agent_zero", True, "web page browsing")],
)
def test_brain_mode_and_hardware_capabilities_render_from_manifest(
    page, web_services, mode, connected, expected_capability
):
    manifest = page.request.get(f"{web_services['api_url']}/api/capabilities").json()
    manifest["brain_mode"] = mode
    manifest["integrations"] = {
        "agent_zero_configured": mode == "agent_zero",
    }
    manifest["allowed_capabilities"] = (
        ["autonomous multi-step agent", "web page browsing", "ESP32 and PCA9685 control"]
    )
    manifest["inactive_capabilities"] = (
        []
    )
    manifest["esp32"]["connected"] = connected
    manifest["esp32"]["simulation"] = not connected
    manifest["esp32"]["hardware_state"] = (
        "ONLINE" if connected else "OFFLINE / SIMULATION MODE"
    )
    manifest["esp32"]["active_hardware_tools"] = (
        ["ultrasonic sensor", "LED lights", "DC fan", "PCA9685"]
        if connected
        else []
    )
    page.route(
        f"{web_services['api_url']}/api/capabilities",
        lambda route: route.fulfill(
            status=200,
            json=manifest,
            headers=cors_headers(web_services["wrapper_url"]),
        ),
    )
    authenticate(page, web_services)

    expect(page.locator("#brain")).to_contain_text(mode)
    expect(page.locator("#identity")).to_contain_text(expected_capability)
    expect(page.locator("#identity")).to_contain_text(
        "ONLINE" if connected else "OFFLINE / SIMULATION MODE"
    )


def test_browser_voice_text_and_curated_voice_fallback(page, web_services):
    wrapper_url = web_services["wrapper_url"]
    api_url = web_services["api_url"]
    page.route(
        "**/api/audio/stt/raw",
        lambda route: route.fulfill(
            status=200,
            json={"text": "What can you do?"},
            headers=cors_headers(wrapper_url),
        )
        if route.request.method != "OPTIONS"
        else route.fulfill(status=204, headers=cors_headers(wrapper_url)),
    )
    page.route(
        "**/api/audio/tts",
        lambda route: route.fulfill(
            status=200,
            body=_test_wav(),
            content_type="audio/wav",
            headers=cors_headers(
                wrapper_url,
                {
                    "X-Voice-Id": "af_heart",
                    "X-Voice-Fallback": "true",
                    "Access-Control-Expose-Headers": "X-Voice-Id, X-Voice-Fallback",
                },
            ),
        )
        if route.request.method != "OPTIONS"
        else route.fulfill(status=204, headers=cors_headers(wrapper_url)),
    )
    authenticate(page, web_services)
    expect(page.locator("#voiceInfo")).to_have_text("Voice: en-US, female")

    page.locator("#language").select_option("ja")
    page.locator('.voice-pill[data-gender="male"]').click()
    page.get_by_role("button", name="Apply voice").click()
    expect(page.locator("#voiceInfo")).to_have_text("Voice: ja, male")
    selected_voice = page.request.get(f"{api_url}/api/voice")
    assert selected_voice.status == 200
    selected = selected_voice.json()
    assert selected["language"] == "ja"
    assert selected["gender"] == "male"
    save_screenshot(page, "voice-console")

    page.get_by_role("button", name="Toggle Mic").click()
    expect(page.locator("#micStatus")).to_have_text("RECORDING")
    page.wait_for_timeout(500)
    page.get_by_role("button", name="Toggle Mic").click()
    expect(page.locator("#transcript")).to_contain_text("What can you do?", timeout=15000)
    expect(page.locator("#chatLog")).to_contain_text("What can")
    expect(page.locator("#voiceInfo")).to_contain_text("fallback voice af_heart")

    page.locator("#command").fill("Who are you?")
    page.get_by_role("button", name="Send").click()
    expect(page.locator("#chatLog")).to_contain_text("E2E Assistant", timeout=10000)


def test_named_pca_devices_reattach_and_approval_actions(page, web_services):
    authenticate(page, web_services)
    devices = api_fetch(
        page,
        web_services["api_url"],
        "POST",
        "/api/devices",
        {"name": "E2E Entry Door", "type": "door_servo", "channel": 0},
    )
    assert devices["status"] == 200
    expect(page.locator("#deviceList")).to_contain_text("E2E Entry Door")
    device_text = page.locator("#deviceList").inner_text()
    for channel in range(16):
        assert f"CH{channel} / I2C GPIO 21/22" in device_text
    expect(page.locator("#deviceList")).to_contain_text("GPIO 25")
    expect(page.locator("#deviceList")).to_contain_text("GPIO 26")
    expect(page.locator("#deviceList")).to_contain_text("GPIO 21")
    expect(page.locator("#deviceList")).to_contain_text("I2C GPIO 21/22")
    expect(page.locator("#deviceList")).to_contain_text("E2E Entry Door")
    save_screenshot(page, "device-management")

    door = page.locator("#deviceList section").filter(has_text="E2E Entry Door")
    door.get_by_role("button", name="OPEN").click()
    approval = page.locator("#approvalList .approval").filter(
        has_text="open device E2E Entry Door"
    )
    expect(approval).to_be_visible()
    approval.get_by_role("button", name="APPROVE").click()
    expect(approval).to_be_hidden()
    expect(page.locator("#deviceList section").filter(has_text="E2E Entry Door")).to_contain_text(
        "Angle: 90"
    )

    requested = api_fetch(
        page,
        web_services["api_url"],
        "POST",
        "/api/approvals/request",
        {
            "task_id": "e2e-reject-task",
            "command": "remove temporary file",
            "working_context": "Browser E2E rejection workflow",
            "risk_level": "high",
        },
        {"X-MCP-Client-Key": MCP_CLIENT_API_KEY},
    )
    assert requested["status"] == 202
    rejection = page.locator("#approvalList .approval").filter(
        has_text="remove temporary file"
    )
    expect(rejection).to_be_visible()
    expect(rejection).to_contain_text("Browser E2E rejection workflow")
    save_screenshot(page, "approval-interface")
    rejection.get_by_role("button", name="REJECT").click()
    expect(rejection).to_be_hidden()

    page.get_by_role("button", name="Re-attach / Re-probe hardware").click()
    expect(page.locator("#probeStatus")).to_contain_text("ULTRASONIC OFFLINE")
    expect(page.locator("#probeStatus")).to_contain_text("PCA9685 OFFLINE")


def test_jarvis_animation_requires_live_dashboard_presence(page, web_services):
    authenticate(page, web_services)
    dashboard_id = page.evaluate("sessionStorage.getItem('dashboard-id')")
    visible = api_fetch(
        page,
        web_services["api_url"],
        "POST",
        "/api/dashboard/presence",
        {"dashboard_id": dashboard_id, "visible": True},
    )
    assert visible["status"] == 200
    speaking = api_fetch(
        page,
        web_services["api_url"],
        "POST",
        "/api/dashboard/speaking",
        {
            "dashboard_id": dashboard_id,
            "is_speaking": True,
            "energy": 0.8,
            "language": "en-US",
            "voice_gender": "female",
        },
    )
    assert speaking["status"] == 200
    expect(page.locator("#jarvisRing")).to_have_class("jarvis-ring active", timeout=5000)

    hidden = api_fetch(
        page,
        web_services["api_url"],
        "POST",
        "/api/dashboard/presence",
        {"dashboard_id": dashboard_id, "visible": False},
    )
    assert hidden["status"] == 200
    expect(page.locator("#jarvisRing")).not_to_have_class(
        "jarvis-ring active", timeout=5000
    )
    expect(page.locator("#speakingState")).to_have_text("VOICE STANDBY")


def test_mobile_dashboard_is_responsive(page, web_services):
    page.set_viewport_size({"width": 390, "height": 844})
    authenticate(page, web_services)
    expect(page.locator("#app")).to_be_visible()
    assert page.evaluate(
        "document.documentElement.scrollWidth <= window.innerWidth + 1"
    )
    expect(page.locator("#deviceList")).to_be_visible()
    expect(page.locator("#voiceInfo")).to_be_visible()
    save_screenshot(page, "mobile-dashboard")
