"""Starts all 8 KIM microservices and API Gateway using the single root .env file."""
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env", override=False)


def _port(env_key: str, default: int) -> int:
    raw = os.getenv(env_key, str(default))
    val = int(raw)
    if not (1 <= val <= 65535):
        raise SystemExit(f"[ERROR] Invalid port {env_key}={raw}")
    return val


PROCESS_SPECS: list[tuple[str, Path, int]] = [
    ("identity-service", ROOT / "services" / "identity-service", _port("IDENTITY_SERVICE_PORT", 8001)),
    ("inventory-service", ROOT / "services" / "inventory-service", _port("INVENTORY_SERVICE_PORT", 8002)),
    ("recipe-service", ROOT / "services" / "recipe-service", _port("RECIPE_SERVICE_PORT", 8003)),
    ("billing-integration-service", ROOT / "services" / "billing-integration-service", _port("BILLING_SERVICE_PORT", 8004)),
    ("forecasting-service", ROOT / "services" / "forecasting-service", _port("FORECASTING_SERVICE_PORT", 8005)),
    ("expiry-promotion-service", ROOT / "services" / "expiry-promotion-service", _port("EXPIRY_SERVICE_PORT", 8006)),
    ("vendor-service", ROOT / "services" / "vendor-service", _port("VENDOR_SERVICE_PORT", 8007)),
    ("procurement-service", ROOT / "services" / "procurement-service", _port("PROCUREMENT_SERVICE_PORT", 8008)),
    ("api-gateway", ROOT / "gateway", _port("GATEWAY_PORT", 8000)),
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
        print(f"[STARTING] {name:<28} -> http://127.0.0.1:{port}")
        proc = subprocess.Popen(cmd, cwd=str(cwd), env=env)
        procs.append((name, proc))
        if name == "identity-service":
            time.sleep(0.8)

    if not procs:
        print("No runnable services found.")
        return

    print("\nAll KIM services started. Press Ctrl+C to shut down cleanly.")
    try:
        while True:
            for name, proc in procs:
                ret = proc.poll()
                if ret is not None:
                    print(f"[EXITED] {name} exited with code {ret}")
            time.sleep(2)
    except KeyboardInterrupt:
        print("\nShutting down KIM services...")
        for _, proc in procs:
            if proc.poll() is None:
                proc.send_signal(signal.SIGTERM)
        for _, proc in procs:
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    main()
