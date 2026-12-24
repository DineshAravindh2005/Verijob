"""Administrator Dashboard, Moderation Queue, Company & User Management routes."""

from __future__ import annotations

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
    send_from_directory,
    url_for,
)

from models import (
    AdminRecord,
    CommunityReport,
    Company,
    JobListing,
    ScanResult,
    User,
    db,
    normalize_company_name,
)
from models.user import utc_now
from utils.security import admin_required, wants_json_response

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")


def _record_admin_action(description: str) -> None:
    """Update audit metadata on the admin profile row."""
    admin_row = AdminRecord.query.filter_by(user_id=g.current_user.id).first()
    if admin_row:
        admin_row.last_action = description[:255]
        admin_row.last_action_at = utc_now()


@admin_bp.route("/dashboard", methods=["GET"])
@admin_required
def admin_dashboard():
    """Render administrator control center with platform analytics & moderation tables."""
    total_users = User.query.count()
    total_scans = ScanResult.query.count()
    high_risk_count = ScanResult.query.filter_by(risk_level="High").count()
    medium_risk_count = ScanResult.query.filter_by(risk_level="Medium").count()
    low_risk_count = ScanResult.query.filter_by(risk_level="Low").count()
    pending_reports_count = CommunityReport.query.filter_by(status="pending").count()

    reports = (
        CommunityReport.query.order_by(
            db.case((CommunityReport.status == "pending", 0), else_=1),
            CommunityReport.created_at.desc(),
        )
        .limit(50)
        .all()
    )
    companies = Company.query.order_by(Company.updated_at.desc()).limit(50).all()
    users = User.query.order_by(User.created_at.desc()).limit(50).all()
    jobs = JobListing.query.order_by(JobListing.created_at.desc()).limit(30).all()

    analytics = {
        "risk_counts": [low_risk_count, medium_risk_count, high_risk_count],
        "report_counts": [
            pending_reports_count,
            CommunityReport.query.filter_by(status="approved").count(),
            CommunityReport.query.filter_by(status="rejected").count(),
        ],
    }

    return render_template(
        "admin.html",
        kpis={
            "total_users": total_users,
            "total_scans": total_scans,
            "high_risk": high_risk_count,
            "pending_reports": pending_reports_count,
        },
        analytics=analytics,
        reports=reports,
        companies=companies,
        users=users,
        jobs=jobs,
    )


@admin_bp.route("/reports", methods=["GET"])
@admin_required
def list_reports():
    """List community fraud submissions for administrator review."""
    status = (request.args.get("status") or "").strip().lower()
    query = CommunityReport.query
    if status in {"pending", "approved", "rejected"}:
        query = query.filter_by(status=status)
    rows = query.order_by(CommunityReport.created_at.desc()).limit(100).all()

    if wants_json_response() or request.args.get("format") == "json":
        return jsonify({"reports": [r.to_admin_dict() for r in rows]})
    return redirect(url_for("admin.admin_dashboard") + "#moderation")


@admin_bp.route("/reports/<int:report_id>/evidence", methods=["GET"])
@admin_required
def view_report_evidence(report_id: int):
    """Serve uploaded community report evidence image strictly to administrators."""
    report = db.session.get(CommunityReport, report_id)
    if not report or not report.evidence_image:
        abort(404)
    return send_from_directory(
        current_app.config["REPORT_UPLOAD_FOLDER"], report.evidence_image
    )


@admin_bp.route("/reports/<int:report_id>/moderate", methods=["POST"])
@admin_required
def moderate_report(report_id: int):
    """Approve or reject a pending community report with optional company status flagging."""
    report = db.session.get(CommunityReport, report_id)
    if not report:
        abort(404)

    action = (request.form.get("action") or (request.get_json(silent=True) or {}).get("action") or "").strip().lower()
    notes = (request.form.get("moderator_notes") or (request.get_json(silent=True) or {}).get("moderator_notes") or "").strip()
    flag_company = (request.form.get("flag_company_suspicious") or "").strip().lower() in {"1", "on", "true", "yes"}

    if action not in {"approve", "reject"}:
        flash("Moderation action must be approve or reject.", "danger")
        return redirect(url_for("admin.admin_dashboard"))

    report.status = "approved" if action == "approve" else "rejected"
    report.moderator_id = g.current_user.id
    report.moderator_notes = notes[:1000] if notes else f"Marked {report.status} by moderator."
    report.reviewed_at = utc_now()

    if action == "approve" and flag_company:
        comp = report.company
        if comp is None:
            norm = normalize_company_name(report.company_name)
            if norm:
                comp = Company.query.filter_by(normalized_name=norm).first()
                if comp is None:
                    comp = Company(
                        name=report.company_name,
                        normalized_name=norm,
                        verification_status="suspicious",
                    )
                    db.session.add(comp)
                    db.session.flush()
                report.company_id = comp.id
        if comp is not None:
            comp.verification_status = "suspicious"
            comp.verification_evidence = (
                f"Flagged following moderator approval of Community Report #{report.id}."
            )

    _record_admin_action(f"Moderated report #{report.id} -> {report.status}")
    db.session.commit()

    if wants_json_response():
        return jsonify({"message": f"Report #{report.id} marked {report.status}.", "report": report.to_admin_dict()})

    flash(f"Report #{report.id} has been {report.status}.", "success")
    return redirect(url_for("admin.admin_dashboard") + "#moderation")


@admin_bp.route("/companies/save", methods=["POST"])
@admin_required
def save_company():
    """Add or update company verification tier and documentary evidence notes."""
    company_id = request.form.get("company_id", type=int)
    name = (request.form.get("name") or "").strip()
    website = (request.form.get("official_website") or "").strip() or None
    domain = (request.form.get("official_domain") or "").strip().lower() or None
    hr_email = (request.form.get("hr_contact_email") or "").strip().lower() or None
    industry = (request.form.get("industry") or "").strip() or None
    status = (request.form.get("verification_status") or "insufficient_info").strip()
    evidence = (request.form.get("verification_evidence") or "").strip() or None

    if status not in {"verified", "unverified", "suspicious", "insufficient_info"}:
        flash("Invalid verification status selected.", "danger")
        return redirect(url_for("admin.admin_dashboard") + "#companies")

    if company_id:
        comp = db.session.get(Company, company_id)
        if not comp:
            abort(404)
        if name:
            comp.name = name[:180]
            comp.normalized_name = normalize_company_name(name)[:180]
        comp.official_website = website[:255] if website else None
        comp.official_domain = domain[:150] if domain else None
        comp.hr_contact_email = hr_email[:180] if hr_email else None
        comp.industry = industry[:120] if industry else None
        comp.verification_status = status
        comp.verification_evidence = evidence
        _record_admin_action(f"Updated company '{comp.name}' -> {status}")
    else:
        if len(name) < 2:
            flash("Company name is required.", "danger")
            return redirect(url_for("admin.admin_dashboard") + "#companies")
        norm = normalize_company_name(name)
        existing = Company.query.filter_by(normalized_name=norm).first()
        if existing:
            existing.verification_status = status
            existing.official_website = website[:255] if website else existing.official_website
            existing.official_domain = domain[:150] if domain else existing.official_domain
            existing.verification_evidence = evidence or existing.verification_evidence
            _record_admin_action(f"Updated existing company '{existing.name}' -> {status}")
        else:
            comp = Company(
                name=name[:180],
                normalized_name=norm[:180],
                official_website=website[:255] if website else None,
                official_domain=domain[:150] if domain else None,
                hr_contact_email=hr_email[:180] if hr_email else None,
                industry=industry[:120] if industry else None,
                verification_status=status,
                verification_evidence=evidence,
            )
            db.session.add(comp)
            _record_admin_action(f"Created company record '{name}' ({status})")

    db.session.commit()
    flash("Company verification record saved.", "success")
    return redirect(url_for("admin.admin_dashboard") + "#companies")


@admin_bp.route("/users/<int:user_id>/toggle", methods=["POST"])
@admin_required
def toggle_user(user_id: int):
    """Enable or suspend non-self user accounts safely."""
    target = db.session.get(User, user_id)
    if not target:
        abort(404)
    if target.id == g.current_user.id:
        flash("You cannot deactivate your own active administrator session.", "warning")
        return redirect(url_for("admin.admin_dashboard") + "#users")

    target.is_active = not target.is_active
    _record_admin_action(f"Set user #{target.id} is_active={target.is_active}")
    db.session.commit()
    flash(
        f"User {target.email} is now {'active' if target.is_active else 'suspended'}.",
        "info",
    )
    return redirect(url_for("admin.admin_dashboard") + "#users")


@admin_bp.route("/jobs/<int:job_id>/delete", methods=["POST"])
@admin_required
def delete_job_record(job_id: int):
    """Delete an invalid or spam job listing record from platform analytics."""
    listing = db.session.get(JobListing, job_id)
    if not listing:
        abort(404)
    _record_admin_action(f"Deleted job listing #{listing.id} ({listing.job_title[:60]})")
    db.session.delete(listing)
    db.session.commit()
    flash(f"Job record #{job_id} removed.", "info")
    return redirect(url_for("admin.admin_dashboard") + "#jobs")
