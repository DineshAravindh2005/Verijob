"""Lightweight Supabase REST health, pooling & configuration helper for VERIJOB AI."""

from __future__ import annotations

import os
from urllib.parse import urlsplit

import requests


def get_supabase_settings() -> dict[str, str]:
    """Read Supabase project settings from standard or Vercel-integration env vars."""
    project_id = os.environ.get("SUPABASE_PROJECT_ID", "").strip()
    url = (
        os.environ.get("SUPABASE_URL", "").strip()
        or os.environ.get("NEXT_PUBLIC_SUPABASE_URL", "").strip()
    )
    if not url and project_id:
        url = f"https://{project_id}.supabase.co"
    if not project_id and url:
        project_id = (urlsplit(url).hostname or "").split(".")[0]
    return {
        "project_id": project_id,
        "url": url.rstrip("/"),
        "publishable_key": (
            os.environ.get("SUPABASE_PUBLISHABLE_KEY", "").strip()
            or os.environ.get("SUPABASE_ANON_KEY", "").strip()
            or os.environ.get("NEXT_PUBLIC_SUPABASE_ANON_KEY", "").strip()
        ),
        "secret_key": (
            os.environ.get("SUPABASE_SECRET_KEY", "").strip()
            or os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "").strip()
        ),
    }


def inspect_database_target(uri: str, is_serverless: bool = False) -> dict:
    """Analyze the configured SQLAlchemy URI without exposing credentials."""
    if not uri:
        return {
            "backend": "unconfigured",
            "pooler_mode": "none",
            "serverless_compatible": False,
            "warning": "No database URI configured.",
        }

    if uri.startswith("sqlite"):
        return {
            "backend": "sqlite",
            "pooler_mode": "ephemeral_tmp" if is_serverless else "local_file",
            "serverless_compatible": not is_serverless,
            "warning": (
                "Using ephemeral /tmp SQLite because DATABASE_URL/POSTGRES_URL is not set on Vercel."
                if is_serverless
                else None
            ),
        }

    if uri.startswith("mysql"):
        host = (urlsplit(uri).hostname or "").lower()
        is_local = host in {"127.0.0.1", "localhost"}
        return {
            "backend": "mysql",
            "pooler_mode": "local_mysql" if is_local else "remote_mysql",
            "serverless_compatible": not (is_serverless and is_local),
            "warning": (
                "Localhost MySQL is unreachable from Vercel serverless functions."
                if (is_serverless and is_local)
                else None
            ),
        }

    if uri.startswith("postgresql"):
        parts = urlsplit(uri)
        host = (parts.hostname or "").lower()
        port = parts.port or 5432
        is_supabase = "supabase.co" in host or "supabase.com" in host
        if "pooler.supabase.com" in host:
            mode = "transaction_pooler_6543" if port == 6543 else f"session_pooler_{port}"
            return {
                "backend": "supabase_postgres",
                "pooler_mode": mode,
                "serverless_compatible": True,
                "warning": None,
            }
        if is_supabase and host.startswith("db."):
            return {
                "backend": "supabase_postgres",
                "pooler_mode": f"direct_db_{port}",
                "serverless_compatible": not is_serverless,
                "warning": (
                    "Direct db.<ref>.supabase.co is IPv6-only unless IPv4 add-on is enabled; "
                    "use Supabase Session/Transaction Pooler (*.pooler.supabase.com) for Vercel."
                    if is_serverless
                    else None
                ),
            }
        return {
            "backend": "supabase_postgres" if is_supabase else "postgresql",
            "pooler_mode": f"postgresql_{port}",
            "serverless_compatible": True,
            "warning": None,
        }

    return {
        "backend": "custom",
        "pooler_mode": "custom",
        "serverless_compatible": True,
        "warning": None,
    }


def check_supabase_rest_health(timeout: int = 3) -> dict:
    """Ping Supabase PostgREST schema endpoint cleanly without heavy SDK dependencies."""
    cfg = get_supabase_settings()
    if not cfg["url"] or not (cfg["secret_key"] or cfg["publishable_key"]):
        return {"configured": False, "status": "missing_config"}

    key = cfg["secret_key"] or cfg["publishable_key"]
    try:
        resp = requests.get(
            f"{cfg['url']}/rest/v1/",
            headers={"apikey": key, "Authorization": f"Bearer {key}"},
            timeout=timeout,
        )
        return {
            "configured": True,
            "status": "reachable" if resp.ok else f"http_{resp.status_code}",
            "http_status": resp.status_code,
        }
    except requests.RequestException as exc:
        return {"configured": True, "status": f"error:{type(exc).__name__}"}
