"""Interactive Supabase PostgreSQL connection & schema initializer for VERIJOB AI."""

from __future__ import annotations

import getpass
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))


def update_env_with_supabase(env_path: Path, database_url: str) -> None:
    """Insert or update DATABASE_URL inside verijob_ai/.env cleanly."""
    lines = env_path.read_text(encoding="utf-8").splitlines() if env_path.exists() else []
    updated_lines: list[str] = []
    found_db = False
    found_strict = False
    for line in lines:
        if line.startswith("DATABASE_URL="):
            updated_lines.append(f"DATABASE_URL={database_url}")
            found_db = True
        elif line.startswith("VERIJOB_STRICT_MYSQL="):
            updated_lines.append("VERIJOB_STRICT_MYSQL=0")
            found_strict = True
        else:
            updated_lines.append(line)

    if not found_db:
        updated_lines.append(f"DATABASE_URL={database_url}")
    if not found_strict:
        updated_lines.append("VERIJOB_STRICT_MYSQL=0")

    env_path.write_text("\n".join(updated_lines) + "\n", encoding="utf-8")


def main() -> int:
    print("============================================================")
    print("  VERIJOB AI — Supabase PostgreSQL Connection Setup")
    print("============================================================\n")
    print(
        "Tip: Copy your Postgres URI from Supabase Dashboard -> Connect -> Session Pooler\n"
        "Example: postgresql://postgres.umjlirrvxfyjkvzxlgjd:[YOUR-PASSWORD]@aws-0-ap-south-1.pooler.supabase.com:5432/postgres\n"
    )

    raw_uri = input("Paste Supabase PostgreSQL URI (or press Enter to enter host & password separately): ").strip()
    if not raw_uri:
        project_id = os.environ.get("SUPABASE_PROJECT_ID", "umjlirrvxfyjkvzxlgjd")
        host = input(f"Supabase DB Host [db.{project_id}.supabase.co]: ").strip() or f"db.{project_id}.supabase.co"
        port = input("Port [5432]: ").strip() or "5432"
        user = input(f"Username [postgres or postgres.{project_id}]: ").strip() or "postgres"
        pw = getpass.getpass("Supabase Database Password (hidden): ")
        raw_uri = f"postgresql+psycopg2://{user}:{pw}@{host}:{port}/postgres?sslmode=require"

    if raw_uri.startswith("postgres://"):
        raw_uri = "postgresql+psycopg2://" + raw_uri[len("postgres://"):]
    elif raw_uri.startswith("postgresql://"):
        raw_uri = "postgresql+psycopg2://" + raw_uri[len("postgresql://"):]

    if "sslmode=" not in raw_uri:
        sep = "&" if "?" in raw_uri else "?"
        raw_uri = f"{raw_uri}{sep}sslmode=require"

    print("\nTesting connection to Supabase PostgreSQL...")
    from sqlalchemy import create_engine, text

    try:
        engine = create_engine(raw_uri, connect_args={"connect_timeout": 6})
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        engine.dispose()
    except Exception as exc:
        print(f"\n[ERROR] Could not connect to Supabase PostgreSQL: {exc}")
        return 1

    env_path = BASE_DIR / ".env"
    update_env_with_supabase(env_path, raw_uri)
    os.environ["DATABASE_URL"] = raw_uri
    os.environ["VERIJOB_STRICT_MYSQL"] = "0"
    print(f"Saved DATABASE_URL to {env_path}")

    import config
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
        db,
    )
    from utils.seed import seed_initial_data

    config.Config.SQLALCHEMY_DATABASE_URI = config.build_database_uri()
    app = create_app(check_db=True)
    with app.app_context():
        db.create_all()
        seed_out = seed_initial_data()
        print("Schema & Seed Result:", seed_out)
        print(
            "Supabase Table Counts ->",
            {
                "users": User.query.count(),
                "admin": AdminRecord.query.count(),
                "companies": Company.query.count(),
                "job_listings": JobListing.query.count(),
                "scan_results": ScanResult.query.count(),
                "risk_indicators": RiskIndicator.query.count(),
                "community_reports": CommunityReport.query.count(),
                "scan_history": ScanHistory.query.count(),
            },
        )
    print("\n[SUCCESS] VERIJOB AI schema created & connected to Supabase PostgreSQL!")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
