"""Application configuration for VERIJOB AI."""

from __future__ import annotations

import os
import secrets
import tempfile
from datetime import timedelta
from pathlib import Path
from urllib.parse import quote_plus

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

IS_SERVERLESS = (
    os.environ.get("VERCEL") == "1"
    or os.environ.get("AWS_LAMBDA_FUNCTION_NAME") is not None
    or not os.access(BASE_DIR, os.W_OK)
)
RUNTIME_WRITABLE_ROOT = (
    Path(tempfile.gettempdir()) / "verijob_ai" if IS_SERVERLESS else BASE_DIR
)


def _load_or_create_secret_key(instance_dir: Path) -> str:
    """Return environment SECRET_KEY or persist a strong local dev secret safely."""
    env_secret = os.environ.get("SECRET_KEY", "").strip()
    if env_secret:
        return env_secret
    try:
        instance_dir.mkdir(parents=True, exist_ok=True)
        secret_file = instance_dir / ".secret_key"
        if secret_file.exists():
            stored = secret_file.read_text(encoding="utf-8").strip()
            if len(stored) >= 32:
                return stored
        generated = secrets.token_hex(32)
        secret_file.write_text(generated, encoding="utf-8")
        return generated
    except OSError:
        return secrets.token_hex(32)


def build_database_uri() -> str:
    """Build SQLAlchemy database connection string (Supabase/PostgreSQL or MySQL)."""
    explicit_url = (
        os.environ.get("DATABASE_URL", "").strip()
        or os.environ.get("SUPABASE_DB_URL", "").strip()
    )
    if explicit_url:
        if explicit_url.startswith("postgres://"):
            explicit_url = "postgresql+psycopg2://" + explicit_url[len("postgres://"):]
        elif explicit_url.startswith("postgresql://"):
            explicit_url = "postgresql+psycopg2://" + explicit_url[len("postgresql://"):]
        if ("supabase.co" in explicit_url or "supabase.com" in explicit_url) and "sslmode=" not in explicit_url:
            sep = "&" if "?" in explicit_url else "?"
            explicit_url = f"{explicit_url}{sep}sslmode=require"
        return explicit_url

    host = os.environ.get("MYSQL_HOST", "127.0.0.1").strip()
    port = os.environ.get("MYSQL_PORT", "3306").strip()
    user = os.environ.get("MYSQL_USER", "root").strip()
    password = os.environ.get("MYSQL_PASSWORD", "")
    database = os.environ.get("MYSQL_DATABASE", "verijob_ai").strip()

    encoded_user = quote_plus(user)
    encoded_pass = quote_plus(password)
    auth = f"{encoded_user}:{encoded_pass}" if password else encoded_user
    return f"mysql+pymysql://{auth}@{host}:{port}/{database}?charset=utf8mb4"


build_mysql_uri = build_database_uri


class Config:
    """Base configuration shared across environments."""

    APP_NAME = "VERIJOB AI"
    APP_TAGLINE = "Verify Before You Apply."
    BASE_DIR = BASE_DIR
    IS_SERVERLESS = IS_SERVERLESS
    INSTANCE_DIR = RUNTIME_WRITABLE_ROOT / "instance"
    UPLOAD_FOLDER = RUNTIME_WRITABLE_ROOT / "uploads"
    SCAN_UPLOAD_FOLDER = UPLOAD_FOLDER / "scans"
    REPORT_UPLOAD_FOLDER = UPLOAD_FOLDER / "reports"
    DATASET_PATH = BASE_DIR / "dataset" / "job_fraud_dataset.csv"
    MODEL_ARTIFACT_PATH = BASE_DIR / "ai_engine" / "artifacts" / "fraud_model.joblib"
    METRICS_ARTIFACT_PATH = BASE_DIR / "dataset" / "model_metrics.json"

    SECRET_KEY = _load_or_create_secret_key(INSTANCE_DIR)
    SQLALCHEMY_DATABASE_URI = build_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 280,
    }

    # Supabase Project Credentials (REST / PostgreSQL metadata)
    SUPABASE_PROJECT_ID = os.environ.get("SUPABASE_PROJECT_ID", "").strip()
    SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip() or (
        f"https://{SUPABASE_PROJECT_ID}.supabase.co" if SUPABASE_PROJECT_ID else ""
    )
    SUPABASE_PUBLISHABLE_KEY = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "").strip()
    SUPABASE_SECRET_KEY = os.environ.get("SUPABASE_SECRET_KEY", "").strip()

    # Security & Session Cookie Settings
    SESSION_COOKIE_NAME = "verijob_session"
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("VERIJOB_HTTPS", "0") == "1"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)

    # Upload Limits & Image Security
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB strict ceiling
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

    # URL Fetching & SSRF Safeguards
    URL_FETCH_TIMEOUT = 6
    URL_FETCH_MAX_BYTES = 512 * 1024  # 512 KB
    URL_MAX_REDIRECTS = 3

    # Rate Limiting
    RATE_LIMIT_ENABLED = True


class TestingConfig(Config):
    """Isolated configuration used by automated pytest suite."""

    TESTING = True
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "VERIJOB_TEST_DATABASE_URI", "sqlite:///:memory:"
    )
    SQLALCHEMY_ENGINE_OPTIONS = {}
    RATE_LIMIT_ENABLED = False
    WTF_CSRF_ENABLED = False
