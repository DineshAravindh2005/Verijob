"""Landing page, User Dashboard, and Scan History routes."""

from __future__ import annotations

import json
from collections import Counter

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

from models import CommunityReport, Company, ScanHistory, ScanResult, User, db
from utils.security import login_required

dashboard_bp = Blueprint("dashboard", __name__)


def _load_model_metrics() -> dict:
    """Read real trained ML test metrics from JSON if generated."""
    path = current_app.config.get("METRICS_ARTIFACT_PATH")
    if path and path.exists():
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


@dashboard_bp.route("/", methods=["GET"])
def home():
    """Render VERIJOB AI luxury SaaS landing page with genuine platform stats."""
    total_scans = ScanResult.query.count()
    high_risk = ScanResult.query.filter_by(risk_level="High").count()
    verified_companies = Company.query.filter_by(verification_status="verified").count()
    approved_alerts = CommunityReport.query.filter_by(status="approved").count()
    metrics = _load_model_metrics()

    stats = {
        "total_scans": total_scans,
        "high_risk_detected": high_risk,
        "verified_companies": verified_companies,
        "approved_alerts": approved_alerts,
        "model_accuracy": round(metrics.get("accuracy", 0.0) * 100, 1) if metrics else None,
        "training_samples": metrics.get("total_samples"),
    }
    return render_template("index.html", stats=stats, metrics=metrics)


@dashboard_bp.route("/api/public-stats", methods=["GET"])
def api_public_stats():
    """Return live aggregate counters and safe session state for landing page hydration."""
    total_scans = ScanResult.query.count()
    high_risk = ScanResult.query.filter_by(risk_level="High").count()
    verified_companies = Company.query.filter_by(verification_status="verified").count()
    approved_alerts = CommunityReport.query.filter_by(status="approved").count()
    metrics = _load_model_metrics()

    user = getattr(g, "current_user", None)
    resp = jsonify(
        {
            "total_scans": total_scans,
            "high_risk_detected": high_risk,
            "verified_companies": verified_companies,
            "approved_alerts": approved_alerts,
            "model_accuracy": round(metrics.get("accuracy", 0.0) * 100, 1) if metrics else None,
            "training_samples": metrics.get("total_samples"),
            "db_mode": current_app.config.get("DB_MODE", "mysql"),
            "logged_in": bool(user),
            "is_admin": bool(user and user.is_admin),
            "user_name": user.full_name if user else None,
        }
    )
    origin = request.headers.get("Origin", "")
    if origin.startswith(("http://127.0.0.1:", "http://localhost:")):
        resp.headers["Access-Control-Allow-Origin"] = origin
    return resp


@dashboard_bp.route("/dashboard", methods=["GET"])
@login_required
def user_dashboard():
    """Render authenticated student/job-seeker analytics & quick-action workspace."""
    user: User = g.current_user
    active_tab = (request.args.get("tab") or "overview").lower()

    user_scans = (
        ScanResult.query.filter_by(user_id=user.id)
        .order_by(ScanResult.created_at.desc())
        .all()
    )

    total_scans = len(user_scans)
    high_count = sum(1 for s in user_scans if s.risk_level == "High")
    medium_count = sum(1 for s in user_scans if s.risk_level == "Medium")
    low_count = sum(1 for s in user_scans if s.risk_level == "Low")

    recent_alerts = (
        CommunityReport.query.filter_by(status="approved")
        .order_by(CommunityReport.created_at.desc())
        .limit(5)
        .all()
    )

    # Trend chart series (last 7 scans chronologically)
    trend_scans = list(reversed(user_scans[:7]))
    chart_payload = {
        "distribution": [low_count, medium_count, high_count],
        "trend_labels": [
            (s.job_listing.job_title[:18] + "...") if s.job_listing and len(s.job_listing.job_title) > 18 else (s.job_listing.job_title if s.job_listing else f"Scan #{s.id}")
            for s in trend_scans
        ],
        "trend_scores": [s.overall_risk_score for s in trend_scans],
    }

    return render_template(
        "dashboard.html",
        active_tab=active_tab,
        stats={
            "total_scans": total_scans,
            "high_risk": high_count,
            "medium_risk": medium_count,
            "low_risk": low_count,
        },
        recent_scans=user_scans[:6],
        recent_alerts=recent_alerts,
        chart_payload=chart_payload,
    )


@dashboard_bp.route("/api/dashboard-stats", methods=["GET"])
@login_required
def api_dashboard_stats():
    """Provide fresh JSON chart metrics for authenticated dashboard visualizations."""
    user: User = g.current_user
    user_scans = (
        ScanResult.query.filter_by(user_id=user.id)
        .order_by(ScanResult.created_at.desc())
        .all()
    )
    risk_counts = Counter(s.risk_level for s in user_scans)
    mode_counts = Counter(s.job_listing.input_mode if s.job_listing else "text" for s in user_scans)
    trend_scans = list(reversed(user_scans[:10]))
    return jsonify(
        {
            "totals": {
                "total": len(user_scans),
                "low": risk_counts.get("Low", 0),
                "medium": risk_counts.get("Medium", 0),
                "high": risk_counts.get("High", 0),
            },
            "modes": {
                "text": mode_counts.get("text", 0),
                "image": mode_counts.get("image", 0),
                "url": mode_counts.get("url", 0),
            },
            "trend": [
                {
                    "id": s.id,
                    "title": s.job_listing.job_title if s.job_listing else f"Scan #{s.id}",
                    "score": s.overall_risk_score,
                    "risk_level": s.risk_level,
                }
                for s in trend_scans
            ],
        }
    )


@dashboard_bp.route("/scan-history", methods=["GET"])
@login_required
def scan_history():
    """Searchable and filterable verification history log for the logged-in user."""
    user: User = g.current_user
    q = (request.args.get("q") or "").strip()
    risk_filter = (request.args.get("risk_level") or "").strip()
    mode_filter = (request.args.get("input_mode") or "").strip()

    query = ScanHistory.query.filter_by(user_id=user.id)
    if q:
        pattern = f"%{q}%"
        query = query.filter(
            db.or_(
                ScanHistory.job_title.ilike(pattern),
                ScanHistory.company_name.ilike(pattern),
            )
        )
    if risk_filter in {"Low", "Medium", "High"}:
        query = query.filter_by(risk_level=risk_filter)
    if mode_filter in {"text", "image", "url"}:
        query = query.filter_by(input_mode=mode_filter)

    entries = query.order_by(ScanHistory.viewed_at.desc()).limit(100).all()
    return render_template(
        "history.html",
        entries=entries,
        q=q,
        risk_filter=risk_filter,
        mode_filter=mode_filter,
    )


@dashboard_bp.route("/scan-history/<int:history_id>/delete", methods=["POST"])
@login_required
def delete_history_entry(history_id: int):
    """Remove an item from personal scan history log."""
    entry = db.session.get(ScanHistory, history_id)
    if not entry:
        abort(404)
    if entry.user_id != g.current_user.id and not g.current_user.is_admin:
        abort(403)
    db.session.delete(entry)
    db.session.commit()
    flash("Scan history item removed.", "info")
    return redirect(url_for("dashboard.scan_history"))
