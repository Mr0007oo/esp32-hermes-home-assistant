import socket
import sys
from urllib.error import URLError
from urllib.request import urlopen


HTTP_CHECKS = (
    ("assistant-api", "http://127.0.0.1:8000/api/health"),
    ("faster-whisper", "http://127.0.0.1:8001/health"),
    ("kokoro-onnx", "http://127.0.0.1:8002/health"),
)


def main() -> int:
    for name, url in HTTP_CHECKS:
        try:
            with urlopen(url, timeout=2):
                pass
        except (URLError, OSError) as exc:
            print(f"Combined server healthcheck failed for {name}: {exc}", file=sys.stderr)
            return 1
    try:
        with socket.create_connection(("127.0.0.1", 8081), timeout=2):
            pass
    except OSError as exc:
        print(f"Combined server healthcheck failed for mcp-http: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
