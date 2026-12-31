"""Checks PostgreSQL connectivity and idempotently creates all KIM service databases."""
import os
from pathlib import Path

from dotenv import load_dotenv
import psycopg

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env", override=False)

SERVICE_DBS = [
    "kim_identity",
    "kim_inventory",
    "kim_recipe",
    "kim_billing",
    "kim_forecasting",
    "kim_expiry_promo",
    "kim_vendor",
    "kim_procurement",
]


def main() -> None:
    host = os.getenv("POSTGRES_HOST", "localhost")
    port = int(os.getenv("POSTGRES_PORT", "5432"))
    user = os.getenv("POSTGRES_USER", "postgres")
    password = os.getenv("POSTGRES_PASSWORD", "postgres")
    admin_db = os.getenv("POSTGRES_ADMIN_DB", "postgres")

    dsn = f"postgresql://{user}:{password}@{host}:{port}/{admin_db}"
    try:
        conn = psycopg.connect(dsn, autocommit=True, connect_timeout=5)
    except psycopg.Error as exc:
        raise SystemExit(
            f"[ERROR] Cannot connect to PostgreSQL at {host}:{port} (db={admin_db}): {exc}"
        ) from exc

    with conn:
        with conn.cursor() as cur:
            for db_name in SERVICE_DBS:
                cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db_name,))
                exists = cur.fetchone() is not None
                if not exists:
                    cur.execute(f'CREATE DATABASE "{db_name}"')
                    print(f"[CREATED] database {db_name}")
                else:
                    print(f"[OK] database {db_name} already exists")


if __name__ == "__main__":
    main()
