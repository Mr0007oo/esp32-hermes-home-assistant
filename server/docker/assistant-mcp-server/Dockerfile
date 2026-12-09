FROM python:3.12-slim
WORKDIR /app
COPY server/docker/assistant-mcp-server/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY server/docker/assistant-mcp-server/app ./app
COPY server/docker/assistant-mcp-server/static ./static
COPY web/mcp-wrapper ./web/mcp-wrapper
EXPOSE 8000 8081
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
