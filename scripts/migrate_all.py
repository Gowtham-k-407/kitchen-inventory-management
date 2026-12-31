"""Runs Alembic migrations (`upgrade head`) across all KIM microservices."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVICES_DIR = ROOT / "services"


def main() -> None:
    service_dirs = sorted(
        p for p in SERVICES_DIR.iterdir() if p.is_dir() and (p / "alembic.ini").exists()
    )
    if not service_dirs:
        print("No services with alembic.ini found.")
        return

    for svc in service_dirs:
        print(f"=== Migrating {svc.name} ===")
        env = os.environ.copy()
        env["PYTHONPATH"] = str(svc)
        res = subprocess.run(
            [sys.executable, "-m", "alembic", "upgrade", "head"],
            cwd=str(svc),
            env=env,
            check=False,
        )
        if res.returncode != 0:
            raise SystemExit(f"Migration failed for {svc.name} with exit code {res.returncode}")
    print("All service migrations completed.")


if __name__ == "__main__":
    main()
