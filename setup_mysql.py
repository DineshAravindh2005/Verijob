"""Interactive MySQL 8.0 setup and database.sql initializer for VERIJOB AI."""

from __future__ import annotations

import getpass
import os
import secrets
import sys
from pathlib import Path

import pymysql

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))


def apply_database_sql(connection, sql_path: Path, db_name: str) -> int:
    """Execute DDL statements from database.sql cleanly on MySQL."""
    raw_sql = sql_path.read_text(encoding="utf-8")
    statements = []
    current_lines: list[str] = []
    for line in raw_sql.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        current_lines.append(line)
        if stripped.endswith(";"):
            stmt = "\n".join(current_lines).strip()
            # Allow custom database name override cleanly
            stmt = stmt.replace("CREATE DATABASE IF NOT EXISTS verijob_ai", f"CREATE DATABASE IF NOT EXISTS `{db_name}`")
            stmt = stmt.replace("USE verijob_ai;", f"USE `{db_name}`;")
            statements.append(stmt)
            current_lines = []

    executed = 0
    with connection.cursor() as cur:
        for stmt in statements:
            cur.execute(stmt)
            executed += 1
    connection.commit()
    return executed


def write_env_file(env_path: Path, host: str, port: int, user: str, password: str, db_name: str) -> None:
    """Persist verified MySQL settings into verijob_ai/.env."""
    secret = secrets.token_hex(32)
    content = (
        f"SECRET_KEY={secret}\n"
        f"MYSQL_HOST={host}\n"
        f"MYSQL_PORT={port}\n"
        f"MYSQL_USER={user}\n"
        f"MYSQL_PASSWORD={password}\n"
        f"MYSQL_DATABASE={db_name}\n"
        f"VERIJOB_STRICT_MYSQL=1\n"
        f"VERIJOB_HTTPS=0\n"
    )
    env_path.write_text(content, encoding="utf-8")


def main() -> int:
    print("============================================================")
    print("  VERIJOB AI — MySQL 8.0 Database Connection Setup")
    print("============================================================\n")

    host = input("MySQL Host [127.0.0.1]: ").strip() or "127.0.0.1"
    port_str = input("MySQL Port [3306]: ").strip() or "3306"
    port = int(port_str)
    user = input("MySQL Username [root]: ").strip() or "root"
    password = getpass.getpass("MySQL Password (hidden): ")
    db_name = input("Database Name [verijob_ai]: ").strip() or "verijob_ai"

    print("\nConnecting to MySQL server...")
    try:
        conn = pymysql.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            charset="utf8mb4",
            autocommit=False,
        )
    except Exception as exc:
        print(f"\n[ERROR] Could not connect to MySQL at {host}:{port} as '{user}': {exc}")
        return 1

    try:
        sql_path = BASE_DIR / "database.sql"
        count = apply_database_sql(conn, sql_path, db_name)
        print(f"Executed {count} DDL statements from database.sql into `{db_name}`.")
    finally:
        conn.close()

    env_path = BASE_DIR / ".env"
    write_env_file(env_path, host, port, user, password, db_name)
    os.environ["MYSQL_HOST"] = host
    os.environ["MYSQL_PORT"] = str(port)
    os.environ["MYSQL_USER"] = user
    os.environ["MYSQL_PASSWORD"] = password
    os.environ["MYSQL_DATABASE"] = db_name
    os.environ["VERIJOB_STRICT_MYSQL"] = "1"

    print(f"Saved MySQL credentials cleanly to {env_path}")

    # Reload config cleanly and seed initial data via SQLAlchemy ORM on MySQL
    from app import create_app
    from models import (
        AdminRecord,
        CommunityReport,
        Company,
        JobListing,
        RiskIndicator,
        ScanHistory,
        ScanResult,
        User,
    )
    from utils.seed import seed_initial_data

    # Rebuild URI with newly populated env variables
    import config

    config.Config.SQLALCHEMY_DATABASE_URI = config.build_mysql_uri()
    app = create_app(check_db=True)
    with app.app_context():
        seed_result = seed_initial_data()
        print("Seed status:", seed_result)
        print(
            "MySQL Table Counts ->",
            {
                "users": User.query.count(),
                "companies": Company.query.count(),
                "job_listings": JobListing.query.count(),
                "scan_results": ScanResult.query.count(),
                "risk_indicators": RiskIndicator.query.count(),
                "community_reports": CommunityReport.query.count(),
                "scan_history": ScanHistory.query.count(),
                "admin": AdminRecord.query.count(),
            },
        )
    print("\n[SUCCESS] VERIJOB AI is now connected to MySQL! Run: python app.py")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
