"""Idempotently creates PostgreSQL databases (or schemas) for all KIM microservices."""
import os
from urllib.parse import urlparse

import psycopg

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
    port = os.getenv("POSTGRES_PORT", "5432")
    user = os.getenv("POSTGRES_USER", "postgres")
    password = os.getenv("POSTGRES_PASSWORD", "postgres")
    admin_db = os.getenv("POSTGRES_ADMIN_DB", "postgres")

    dsn = f"postgresql://{user}:{password}@{host}:{port}/{admin_db}"
    with psycopg.connect(dsn, autocommit=True) as conn:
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
