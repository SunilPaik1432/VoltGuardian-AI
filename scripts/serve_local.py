"""Launch only the extracted project's native demo processes."""
from pathlib import Path
import socket
import subprocess
import sys
import time
import urllib.request

root = Path(__file__).resolve().parents[1]
host = "127.0.0.1"
ui = f"http://{host}:3017"
health = f"http://{host}:8017/health"


def serve():
    for port in (3017, 8017):
        with socket.socket() as probe:
            try:
                probe.bind((host, port))
            except OSError:
                raise SystemExit(f"Port {port} is in use. Stop the existing server before relaunching.")
    children = []
    try:
        for cmd, cwd in [
            ([sys.executable, "-m", "uvicorn", "app:app", "--env-file", ".env",
              "--host", host, "--port", "8017"], root),
            (["node", "node_modules/next/dist/bin/next", "start", "--hostname", host,
              "--port", "3017"], root / "web"),
        ]:
            children.append(subprocess.Popen(cmd, cwd=cwd))
        pending = {health, ui}
        deadline = time.monotonic() + 600
        while all(p.poll() is None for p in children):
            if pending:
                if time.monotonic() > deadline:
                    raise SystemExit("Local server readiness timed out.")
                for url in pending.copy():
                    try:
                        with urllib.request.urlopen(url, timeout=5) as response:
                            if response.status == 200:
                                pending.remove(url)
                    except OSError:
                        continue
                if not pending:
                    print(f"Ready. Open {ui} in your browser. Press Ctrl+C here to stop.", flush=True)
            time.sleep(1)
        raise SystemExit("A local server stopped. See the log above.")
    except KeyboardInterrupt:
        pass
    finally:
        for process in children:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=15)


if __name__ == "__main__":
    serve()
