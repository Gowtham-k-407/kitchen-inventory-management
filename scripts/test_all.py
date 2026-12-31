"""Runs Pytest suites across shared libraries, gateway, and all microservices."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    targets: list[Path] = [
        ROOT / "shared" / "common-utilities",
        ROOT / "gateway",
    ]
    services_dir = ROOT / "services"
    if services_dir.exists():
        for svc in sorted(services_dir.iterdir()):
            if svc.is_dir() and (svc / "tests").exists():
                targets.append(svc)

    for target in targets:
        if not (target / "tests").exists():
            continue
        print(f"\n=== Running tests in {target.relative_to(ROOT)} ===")
        env = os.environ.copy()
        env["PYTHONPATH"] = str(target)
        res = subprocess.run([sys.executable, "-m", "pytest", "-v"], cwd=str(target), env=env, check=False)
        if res.returncode != 0:
            raise SystemExit(f"Tests failed in {target.relative_to(ROOT)}")
    print("\nAll available test suites passed.")


if __name__ == "__main__":
    main()
