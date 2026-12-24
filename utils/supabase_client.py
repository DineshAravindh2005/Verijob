"""Lightweight Supabase REST health & configuration helper for VERIJOB AI."""

from __future__ import annotations

import os
import requests


def get_supabase_settings() -> dict[str, str]:
    """Read Supabase project settings from environment variables."""
    project_id = os.environ.get("SUPABASE_PROJECT_ID", "").strip()
    url = os.environ.get("SUPABASE_URL", "").strip()
    if not url and project_id:
        url = f"https://{project_id}.supabase.co"
    return {
        "project_id": project_id,
        "url": url.rstrip("/"),
        "publishable_key": os.environ.get("SUPABASE_PUBLISHABLE_KEY", "").strip(),
        "secret_key": os.environ.get("SUPABASE_SECRET_KEY", "").strip(),
    }


def check_supabase_rest_health(timeout: int = 5) -> dict:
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
