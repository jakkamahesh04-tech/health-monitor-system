"""
One-command project health check.

Run:
    python check_all.py
"""
import os
import sys

import psycopg

from app import app


DB = dict(
    host=os.getenv("DB_HOST", "localhost"),
    port=int(os.getenv("DB_PORT", "5432")),
    dbname=os.getenv("DB_NAME", "health_monitor"),
    user=os.getenv("DB_USER", "postgres"),
    password=os.getenv("DB_PASS", "postgres"),
)


def print_result(ok: bool, name: str, detail: str = "") -> None:
    status = "PASS" if ok else "FAIL"
    msg = f"{status:4} | {name}"
    if detail:
        msg += f" | {detail}"
    print(msg)


def check_database() -> tuple[bool, str]:
    try:
        with psycopg.connect(**DB) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) FROM users")
                cur.fetchone()
                cur.execute("SELECT COUNT(*) FROM patients")
                cur.fetchone()
        return True, ""
    except Exception as exc:
        return False, str(exc)


def check_app() -> list[tuple[bool, str, str]]:
    results: list[tuple[bool, str, str]] = []
    client = app.test_client()

    def add(ok: bool, name: str, detail: str = "") -> None:
        results.append((ok, name, detail))

    r = client.get("/login")
    add(r.status_code == 200, "GET /login == 200", f"status={r.status_code}")

    r = client.get("/dashboard")
    add(r.status_code in (301, 302), "GET /dashboard unauth redirects", f"status={r.status_code}")

    r = client.get("/api/dashboard/stats")
    add(r.status_code == 401, "GET /api/dashboard/stats unauth == 401", f"status={r.status_code}")

    r = client.post("/api/login", json={"username": "admin", "password": "admin123"})
    add(r.status_code == 200, "POST /api/login admin creds == 200", f"status={r.status_code}")

    endpoints = [
        ("get", "/dashboard"),
        ("get", "/patients"),
        ("get", "/alerts"),
        ("get", "/api/dashboard/stats"),
        ("get", "/api/dashboard/latest_vitals"),
        ("get", "/api/patients"),
        ("get", "/api/patients/1"),
        ("get", "/api/vitals/1?hours=24&limit=10"),
        ("post", "/api/vitals/1/simulate"),
        ("get", "/api/alerts?unread=true"),
        ("patch", "/api/alerts/read_all"),
        ("get", "/api/users"),
    ]
    for method, path in endpoints:
        resp = getattr(client, method)(path)
        add(resp.status_code < 400, f"{method.upper()} {path} < 400", f"status={resp.status_code}")

    client.post("/api/logout")
    r = client.get("/api/dashboard/stats")
    add(r.status_code == 401, "GET /api/dashboard/stats after logout == 401", f"status={r.status_code}")
    return results


def main() -> int:
    all_results: list[tuple[bool, str, str]] = []

    db_ok, db_detail = check_database()
    all_results.append((db_ok, "PostgreSQL connectivity + core tables", db_detail))
    if db_ok:
        all_results.extend(check_app())

    for ok, name, detail in all_results:
        print_result(ok, name, "" if ok else detail)

    failures = [row for row in all_results if not row[0]]
    print(f"\nTOTAL: {len(all_results)} checks, FAILURES: {len(failures)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
