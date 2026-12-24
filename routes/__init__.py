"""Flask blueprint registration package for VERIJOB AI."""

from __future__ import annotations

from flask import Flask


def register_blueprints(app: Flask) -> None:
    """Attach all modular route blueprints to the Flask application."""
    from .auth import auth_bp
    from .dashboard import dashboard_bp
    from .analysis import analysis_bp
    from .company import company_bp
    from .reports import reports_bp
    from .admin import admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(analysis_bp)
    app.register_blueprint(company_bp)
    app.register_blueprint(reports_bp)
    app.register_blueprint(admin_bp)
