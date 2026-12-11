from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DOCKER_DIR = ROOT / "server/docker"


def test_combined_image_installs_kokoro_voice_selector_on_python_path():
    dockerfile = (DOCKER_DIR / "Dockerfile").read_text()

    assert "ENV PYTHONPATH=/app" in dockerfile
    assert (
        "COPY server/docker/kokoro-onnx/voice_selector.py ./voice_selector.py"
        in dockerfile
    )
    assert "COPY server/docker/kokoro-onnx/app.py ./kokoro_app.py" in dockerfile
    assert "COPY server/docker/faster-whisper/app.py ./faster_whisper_app.py" in dockerfile


def test_compose_runs_combined_assistant_with_optional_independent_services():
    compose = (DOCKER_DIR / "docker-compose.yml").read_text()

    assert compose.count("    image:") >= 1
    assert "agent-zero:" in compose
    assert "home-assistant:" in compose
    assert "searxng:" in compose
    assert "esp32-hermes-home-assistant:${IMAGE_TAG:-latest}" in compose
    assert "http://127.0.0.1:8001" in compose
    assert "http://127.0.0.1:8002" in compose
    assert '"${ASSISTANT_PORT:-8000}:8000"' in compose
    assert '"${MCP_PORT:-8081}:8081"' in compose
    assert "whisper-models:/models/whisper" in compose
    assert "kokoro-models:/models/kokoro" in compose
    assert "freellm_0007-network" not in compose
    assert '["CMD", "python", "/app/healthcheck.py"]' in compose


def test_image_workflow_builds_architectures_in_parallel_then_merges_and_bundles():
    workflow = (ROOT / ".github/workflows/docker-build.yml").read_text()

    assert "matrix:" in workflow
    assert "platform: linux/amd64" in workflow
    assert "platform: linux/arm64" in workflow
    assert "suffix=-${{ matrix.arch }}" in workflow
    assert "manifest-merge:" in workflow
    assert "docker buildx imagetools create" in workflow
    assert "build-image-bundle.sh" in workflow
    assert "docker save" in (DOCKER_DIR / "build-image-bundle.sh").read_text()


def test_replaced_per_service_dockerfiles_are_removed():
    assert not (DOCKER_DIR / "assistant-mcp-server/Dockerfile").exists()
    assert not (DOCKER_DIR / "faster-whisper/Dockerfile").exists()
    assert not (DOCKER_DIR / "kokoro-onnx/Dockerfile").exists()
