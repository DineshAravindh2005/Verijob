"""VERIJOB AI — Flask Application Entrypoint & Factory."""

from __future__ import annotations

import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from flask import Flask, flash, g, jsonify, redirect, render_template, request, send_from_directory, url_for  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.pool import NullPool  # noqa: E402
from werkzeug.exceptions import RequestEntityTooLarge  # noqa: E402
from werkzeug.middleware.proxy_fix import ProxyFix  # noqa: E402

from config import Config, IS_SERVERLESS, build_engine_options  # noqa: E402
from models import db  # noqa: E402
from routes import register_blueprints  # noqa: E402
from utils.security import (  # noqa: E402
    get_csrf_token,
    load_current_user,
    validate_csrf_request,
    wants_json_response,
)
from utils.seed import seed_initial_data  # noqa: E402
from utils.supabase_client import check_supabase_rest_health, inspect_database_target  # noqa: E402


def _resolve_active_database_uri(app: Flask) -> None:
    """Use configured MySQL DB when reachable; fall back gracefully to local preview DB if unconfigured."""
    if app.config.get("TESTING"):
        app.config["DB_MODE"] = "testing"
        return

    uri = app.config.get("SQLALCHEMY_DATABASE_URI", "")

    if uri.startswith("postgresql"):
        target_info = inspect_database_target(uri, is_serverless=bool(app.config.get("IS_SERVERLESS")))
        try:
            probe_kwargs = {"connect_args": {"connect_timeout": 5}}
            if app.config.get("IS_SERVERLESS"):
                probe_kwargs["poolclass"] = NullPool
            probe_engine = create_engine(uri, **probe_kwargs)
            with probe_engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            probe_engine.dispose()
            app.config["DB_MODE"] = target_info["backend"]
            app.config["DB_POOLER_MODE"] = target_info["pooler_mode"]
            app.config["SQLALCHEMY_ENGINE_OPTIONS"] = build_engine_options(
                uri, bool(app.config.get("IS_SERVERLESS"))
            )
            print(
                f"[VERIJOB AI] Connected to {app.config['DB_MODE']} "
                f"({target_info['pooler_mode']}) successfully."
            )
            return
        except Exception as exc:
            hint = f" Hint: {target_info['warning']}" if target_info.get("warning") else ""
            if os.environ.get("VERIJOB_STRICT_DB") == "1":
                raise RuntimeError(
                    f"Strict DB mode enabled, but PostgreSQL connection failed: {exc}.{hint}"
                ) from exc
            fallback_path = Path(app.config["INSTANCE_DIR"]) / "verijob_local.db"
            app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{fallback_path.as_posix()}"
            app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {}
            app.config["DB_MODE"] = "sqlite_fallback"
            app.config["DB_POOLER_MODE"] = "ephemeral_tmp"
            print(
                f"\n[VERIJOB AI NOTICE] PostgreSQL connection failed ({exc}).{hint} "
                f"Falling back to {fallback_path}.\n"
            )
            return

    if not uri.startswith("mysql"):
        app.config["DB_MODE"] = "custom"
        return

    if app.config.get("IS_SERVERLESS") and ("@127.0.0.1:" in uri or "@localhost:" in uri):
        fallback_path = Path(app.config["INSTANCE_DIR"]) / "verijob_local.db"
        app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{fallback_path.as_posix()}"
        app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {}
        app.config["DB_MODE"] = "sqlite_fallback"
        return

    try:
        probe_engine = create_engine(uri, connect_args={"connect_timeout": 2})
        with probe_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        probe_engine.dispose()
        app.config["DB_MODE"] = "mysql"
        print("[VERIJOB AI] Connected to MySQL database successfully.")
    except Exception as exc:
        err_text = str(exc)
        if "Unknown database" in err_text or "1049" in err_text:
            try:
                import pymysql
                from sqlalchemy.engine import make_url
                from setup_mysql import apply_database_sql

                url_obj = make_url(uri)
                bootstrap_conn = pymysql.connect(
                    host=url_obj.host or "127.0.0.1",
                    port=url_obj.port or 3306,
                    user=url_obj.username or "root",
                    password=url_obj.password or "",
                    charset="utf8mb4",
                    autocommit=False,
                )
                try:
                    apply_database_sql(
                        bootstrap_conn, BASE_DIR / "database.sql", url_obj.database or "verijob_ai"
                    )
                finally:
                    bootstrap_conn.close()
                app.config["DB_MODE"] = "mysql"
                print(
                    f"[VERIJOB AI] Created schema `{url_obj.database}` from database.sql "
                    "and connected to MySQL successfully."
                )
                return
            except Exception as init_exc:
                exc = init_exc

        if os.environ.get("VERIJOB_STRICT_MYSQL") == "1":
            raise RuntimeError(
                f"Strict MySQL mode enabled, but MySQL connection failed: {exc}"
            ) from exc
        fallback_path = Path(app.config["INSTANCE_DIR"]) / "verijob_local.db"
        app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{fallback_path.as_posix()}"
        app.config["SQLALCHEMY_ENGINE_OPTIONS"] = {}
        app.config["DB_MODE"] = "sqlite_fallback"
        print(
            "\n[VERIJOB AI NOTICE] MySQL connection not available yet "
            f"({type(exc).__name__}). Running in Local Preview Storage Mode "
            f"({fallback_path}). Run 'python setup_mysql.py' or configure .env to connect MySQL 8.0.\n"
        )


def create_app(config_object=Config, check_db: bool = False) -> Flask:
    """Create and configure the VERIJOB AI Flask application."""
    app = Flask(
        __name__,
        template_folder=str(BASE_DIR / "templates"),
        static_folder=str(BASE_DIR / "static"),
    )
    app.config.from_object(config_object)

    # Ensure required local runtime directories exist
    for folder_key in ("INSTANCE_DIR", "UPLOAD_FOLDER", "SCAN_UPLOAD_FOLDER", "REPORT_UPLOAD_FOLDER"):
        folder = app.config.get(folder_key)
        if folder:
            Path(folder).mkdir(parents=True, exist_ok=True)

    if check_db:
        _resolve_active_database_uri(app)
    else:
        target_info = inspect_database_target(
            app.config.get("SQLALCHEMY_DATABASE_URI", ""),
            is_serverless=bool(app.config.get("IS_SERVERLESS")),
        )
        app.config.setdefault("DB_MODE", "testing" if app.config.get("TESTING") else target_info["backend"])
        app.config.setdefault("DB_POOLER_MODE", target_info["pooler_mode"])

    if app.config.get("IS_SERVERLESS") or os.environ.get("VERIJOB_TRUST_PROXY") == "1":
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1)

    db.init_app(app)
    register_blueprints(app)

    @app.context_processor
    def inject_globals():
        return {
            "app_name": app.config.get("APP_NAME", "VERIJOB AI"),
            "app_tagline": app.config.get("APP_TAGLINE", "Verify Before You Apply."),
            "current_user": getattr(g, "current_user", None),
            "csrf_token": get_csrf_token,
            "db_mode": app.config.get("DB_MODE", "mysql"),
            "is_serverless": bool(app.config.get("IS_SERVERLESS")),
        }

    @app.before_request
    def security_gate():
        load_current_user()
        if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
            if not validate_csrf_request():
                if wants_json_response():
                    return jsonify({"error": "Invalid or missing CSRF security token. Refresh the page and retry."}), 403
                flash("Security verification expired. Please refresh and submit again.", "warning")
                return redirect(request.referrer or url_for("dashboard.home")), 403
        return None

    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.errorhandler(403)
    def handle_forbidden(_err):
        if wants_json_response():
            return jsonify({"error": "Access denied."}), 403
        return (
            render_template(
                "error.html",
                code=403,
                title="Access Restricted",
                message="You do not have permission to view this resource.",
            ),
            403,
        )

    @app.errorhandler(404)
    def handle_not_found(_err):
        if wants_json_response():
            return jsonify({"error": "Requested resource not found."}), 404
        return (
            render_template(
                "error.html",
                code=404,
                title="Page Not Found",
                message="The page or scan record you requested does not exist.",
            ),
            404,
        )

    @app.errorhandler(RequestEntityTooLarge)
    @app.errorhandler(413)
    def handle_too_large(_err):
        if wants_json_response():
            return jsonify({"error": "Uploaded file exceeds the strict 5 MB maximum limit."}), 413
        flash("Uploaded file exceeds the 5 MB size limit.", "danger")
        return redirect(request.referrer or url_for("analysis.scanner_page")), 413

    @app.errorhandler(500)
    def handle_server_error(_err):
        if wants_json_response():
            return jsonify({"error": "An internal processing error occurred."}), 500
        return (
            render_template(
                "error.html",
                code=500,
                title="Service Interrupted",
                message="An unexpected server error occurred. Please check database connectivity or logs.",
            ),
            500,
        )

    @app.route("/favicon.ico", methods=["GET"])
    def favicon():
        """Serve SVG brand shield cleanly to prevent browser /favicon.ico 404 warnings."""
        return send_from_directory(
            str(BASE_DIR / "static" / "images"),
            "favicon.svg",
            mimetype="image/svg+xml",
        )

    @app.route("/health", methods=["GET"])
    def health_check():
        """Lightweight readiness check reporting runtime, DB pooler, and ML artifact status."""
        model_exists = Path(app.config["MODEL_ARTIFACT_PATH"]).exists()
        target_info = inspect_database_target(
            app.config.get("SQLALCHEMY_DATABASE_URI", ""),
            is_serverless=bool(app.config.get("IS_SERVERLESS")),
        )
        payload = {
            "status": "ok",
            "service": "VERIJOB AI",
            "runtime": "vercel_serverless" if app.config.get("IS_SERVERLESS") else "local",
            "vercel_region": os.environ.get("VERCEL_REGION") or None,
            "ml_model_loaded": model_exists,
            "db_mode": app.config.get("DB_MODE", target_info["backend"]),
            "pooler_mode": app.config.get("DB_POOLER_MODE", target_info["pooler_mode"]),
            "serverless_db_compatible": target_info["serverless_compatible"],
            "db_warning": target_info["warning"],
            "supabase_rest_configured": bool(
                app.config.get("SUPABASE_URL")
                and (app.config.get("SUPABASE_SECRET_KEY") or app.config.get("SUPABASE_PUBLISHABLE_KEY"))
            ),
        }
        if request.args.get("deep") == "1":
            try:
                db.session.execute(text("SELECT 1"))
                payload["db_ping"] = "ok"
            except Exception as exc:
                payload["db_ping"] = f"error:{type(exc).__name__}"
            payload["supabase_rest"] = check_supabase_rest_health(timeout=3)
        return jsonify(payload)

    @app.cli.command("init-db")
    def init_db_command():
        """Create schema tables if missing and load demo seed records."""
        db.create_all()
        outcome = seed_initial_data()
        print("VERIJOB AI DB Initialization:", outcome)

    return app


def _ensure_serverless_schema_initialized(flask_app: Flask) -> None:
    """Fast serverless cold-start check: skip DDL/seed when companies table is already populated."""
    with flask_app.app_context():
        try:
            row = db.session.execute(text("SELECT 1 FROM companies LIMIT 1")).first()
            if row is not None:
                return
        except Exception:
            db.session.rollback()
        try:
            db.create_all()
            seed_initial_data()
        except Exception as exc:
            print(f"[VERIJOB AI SERVERLESS INIT WARNING] {exc}")


app = create_app(check_db=IS_SERVERLESS)
if IS_SERVERLESS:
    _ensure_serverless_schema_initialized(app)


if __name__ == "__main__":
    server_app = create_app(check_db=True)
    with server_app.app_context():
        db.create_all()
        seed_initial_data()
    debug_flag = os.environ.get("FLASK_DEBUG", "0") == "1"
    host = os.environ.get("VERIJOB_HOST", "127.0.0.1")
    port = int(os.environ.get("VERIJOB_PORT", "5000"))
    server_app.run(host=host, port=port, debug=debug_flag)
