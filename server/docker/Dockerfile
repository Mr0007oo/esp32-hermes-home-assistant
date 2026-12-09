FROM python:3.12-slim

ENV PYTHONPATH=/app \
    WHISPER_MODEL_CACHE=/models/whisper \
    WHISPER_BASE_URL=http://127.0.0.1:8001 \
    KOKORO_BASE_URL=http://127.0.0.1:8002 \
    ASSISTANT_API_BASE_URL=http://127.0.0.1:8000 \
    KOKORO_MODEL_PATH=/models/kokoro/kokoro-v1.0.onnx \
    KOKORO_VOICES_PATH=/models/kokoro/voices-v1.0.bin

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ffmpeg \
    && rm -rf /var/lib/apt/lists/*

COPY server/docker/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY server/docker/assistant-mcp-server/app ./app
COPY server/docker/assistant-mcp-server/static ./static
COPY server/docker/faster-whisper/app.py ./faster_whisper_app.py
COPY server/docker/kokoro-onnx/app.py ./kokoro_app.py
COPY server/docker/kokoro-onnx/voice_selector.py ./voice_selector.py
COPY server/docker/start-services.py ./start-services.py
COPY server/docker/healthcheck.py ./healthcheck.py
COPY web/mcp-wrapper ./web/mcp-wrapper

EXPOSE 8000 8001 8002 8081
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 CMD ["python", "/app/healthcheck.py"]
CMD ["python", "/app/start-services.py"]
