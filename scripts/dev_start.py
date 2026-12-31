"""Starts available KIM microservices and API Gateway locally without Docker."""
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

PROCESS_SPECS: list[tuple[str, Path, int]] = [
    ("identity-service", ROOT / "services" / "identity-service", 8001),
    ("inventory-service", ROOT / "services" / "inventory-service", 8002),
    ("recipe-service", ROOT / "services" / "recipe-service", 8003),
    ("billing-integration-service", ROOT / "services" / "billing-integration-service", 8004),
    ("forecasting-service", ROOT / "services" / "forecasting-service", 8005),
    ("expiry-promotion-service", ROOT / "services" / "expiry-promotion-service", 8006),
    ("vendor-service", ROOT / "services" / "vendor-service", 8007),
    ("procurement-service", ROOT / "services" / "procurement-service", 8008),
    ("api-gateway", ROOT / "gateway", 8000),
]


def main() -> None:
    procs: list[tuple[str, subprocess.Popen[bytes]]] = []
    for name, cwd, port in PROCESS_SPECS:
        if not (cwd / "app" / "main.py").exists():
            continue
        env = os.environ.copy()
        env["PYTHONPATH"] = str(cwd)
        cmd = [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ]
        print(f"[STARTING] {name} on http://127.0.0.1:{port}")
        proc = subprocess.Popen(cmd, cwd=str(cwd), env=env)
        procs.append((name, proc))

    if not procs:
        print("No runnable services found.")
        return

    try:
        while True:
            for name, proc in procs:
                ret = proc.poll()
                if ret is not None:
                    print(f"[EXITED] {name} exited with code {ret}")
            time.sleep(2)
    except KeyboardInterrupt:
        print("\nShutting down KIM services...")
        for name, proc in procs:
            if proc.poll() is None:
                proc.send_signal(signal.SIGTERM)
        for _, proc in procs:
            proc.wait(timeout=5)


if __name__ == "__main__":
    main()
