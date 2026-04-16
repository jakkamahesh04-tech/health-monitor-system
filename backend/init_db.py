"""
Initialize PostgreSQL database and load schema.

Run:
    python init_db.py
"""
import os
from pathlib import Path

import psycopg
from psycopg import sql


ROOT_DIR = Path(__file__).resolve().parents[1]
SCHEMA_PATH = ROOT_DIR / "db" / "schema.sql"

DB = {
    "host": os.getenv("DB_HOST", "localhost"),
    "port": int(os.getenv("DB_PORT", "5432")),
    "dbname": os.getenv("DB_NAME", "health_monitor"),
    "user": os.getenv("DB_USER", "postgres"),
    "password": os.getenv("DB_PASS", "postgres"),
}
ADMIN_DB_NAME = os.getenv("DB_ADMIN_NAME", "postgres")


def read_schema_without_db_switch() -> str:
    sql_text = SCHEMA_PATH.read_text(encoding="utf-8")
    cleaned_lines = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        upper = stripped.upper()
        if upper.startswith("CREATE DATABASE "):
            continue
        if stripped.startswith("\\c "):
            continue
        cleaned_lines.append(line)
    return "\n".join(cleaned_lines)


def create_database_if_missing() -> None:
    admin_cfg = dict(DB)
    admin_cfg["dbname"] = ADMIN_DB_NAME
    with psycopg.connect(**admin_cfg, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM pg_database WHERE datname = %s", (DB["dbname"],))
            exists = cur.fetchone() is not None
            if not exists:
                cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(DB["dbname"])))


def apply_schema(schema_sql: str) -> None:
    statements = [part.strip() for part in schema_sql.split(";") if part.strip()]
    with psycopg.connect(**DB) as conn:
        with conn.cursor() as cur:
            for statement in statements:
                cur.execute(statement)
        conn.commit()


def main() -> None:
    if not SCHEMA_PATH.exists():
        raise FileNotFoundError(f"Schema file not found: {SCHEMA_PATH}")
    create_database_if_missing()
    schema_sql = read_schema_without_db_switch()
    apply_schema(schema_sql)
    print(f"Database '{DB['dbname']}' initialized successfully.")


if __name__ == "__main__":
    main()
