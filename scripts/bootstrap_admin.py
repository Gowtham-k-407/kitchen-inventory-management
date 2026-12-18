"""Protected CLI to bootstrap the initial PLATFORM_ADMIN account."""
import argparse
import getpass
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IDENTITY_DIR = ROOT / "services" / "identity-service"
sys.path.insert(0, str(IDENTITY_DIR))

from app.db import SessionLocal  # noqa: E402
from app.rbac_seed import seed_permissions_and_roles  # noqa: E402
from app.services.auth_service import bootstrap_platform_admin  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Bootstrap initial KIM PLATFORM_ADMIN user")
    parser.add_argument("--email", required=True, help="Platform admin email")
    parser.add_argument("--name", required=True, help="Platform admin full name")
    parser.add_argument("--password", required=False, help="Password (prompted securely if omitted)")
    args = parser.parse_args()

    password = args.password or getpass.getpass("Platform Admin Password (min 8 chars): ")
    if len(password) < 8:
        raise SystemExit("Password must be at least 8 characters.")

    with SessionLocal() as db:
        seed_permissions_and_roles(db)
        user = bootstrap_platform_admin(
            db,
            email=args.email,
            full_name=args.name,
            password=password,
        )
        print(f"Bootstrapped PLATFORM_ADMIN user: {user.email} (id={user.id})")


if __name__ == "__main__":
    main()
