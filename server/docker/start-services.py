import os
import signal
import subprocess
import sys
import time


SERVICES = {
    "faster-whisper": [
        sys.executable,
        "-m",
        "uvicorn",
        "faster_whisper_app:app",
        "--host",
        "0.0.0.0",
        "--port",
        "8001",
    ],
    "kokoro-onnx": [
        sys.executable,
        "-m",
        "uvicorn",
        "kokoro_app:app",
        "--host",
        "0.0.0.0",
        "--port",
        "8002",
    ],
    "assistant-api": [
        sys.executable,
        "-m",
        "uvicorn",
        "app.main:app",
        "--host",
        "0.0.0.0",
        "--port",
        "8000",
    ],
    "mcp-http": [sys.executable, "-m", "app.mcp_server"],
}


def stop_services(processes: dict[str, subprocess.Popen]) -> None:
    for process in processes.values():
        if process.poll() is None:
            process.terminate()
    deadline = time.monotonic() + 10
    for process in processes.values():
        if process.poll() is None:
            remaining = max(0.0, deadline - time.monotonic())
            try:
                process.wait(timeout=remaining)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def main() -> int:
    stopping = False

    def request_shutdown(_signum, _frame):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, request_shutdown)
    signal.signal(signal.SIGINT, request_shutdown)
    processes: dict[str, subprocess.Popen] = {}
    try:
        for name, command in SERVICES.items():
            print(f"Starting {name}: {' '.join(command)}", flush=True)
            processes[name] = subprocess.Popen(command, env=os.environ.copy())

        while not stopping:
            for name, process in processes.items():
                exit_code = process.poll()
                if exit_code is not None:
                    print(
                        f"Service {name} exited unexpectedly with status {exit_code}.",
                        file=sys.stderr,
                        flush=True,
                    )
                    return exit_code or 1
            time.sleep(0.5)
        return 0
    except OSError as exc:
        print(f"Could not start combined server services: {exc}", file=sys.stderr, flush=True)
        return 1
    finally:
        stop_services(processes)


if __name__ == "__main__":
    raise SystemExit(main())
