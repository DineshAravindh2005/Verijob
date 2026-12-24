"""Community Fraud Reporting and Moderated Alert Feed routes."""

from __future__ import annotations

from datetime import date, datetime

from flask import (
    Blueprint,
    current_app,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    url_for,
)

from models import CommunityReport, Company, ScanResult, db, normalize_company_name
from utils.security import (
    login_required,
    rate_limit,
    save_validated_image,
    wants_json_response,
)

reports_bp = Blueprint("reports", __name__)


@reports_bp.route("/community-reports", methods=["GET"])
def community_reports():
    """Render moderated public community alerts + user's own report tracker + report form."""
    approved = (
        CommunityReport.query.filter_by(status="approved")
        .order_by(CommunityReport.created_at.desc())
        .limit(40)
        .all()
    )
    my_reports = []
    if g.current_user:
        my_reports = (
            CommunityReport.query.filter_by(reporter_user_id=g.current_user.id)
            .order_by(CommunityReport.created_at.desc())
            .all()
        )

    prefill = {}
    scan_id = request.args.get("scan_id", type=int)
    if scan_id:
        scan = db.session.get(ScanResult, scan_id)
        if scan and scan.job_listing:
            prefill = {
                "scan_result_id": scan.id,
                "company_name": (
                    scan.company.name
                    if scan.company
                    else (scan.job_listing.company_name_input or "")
                ),
                "job_title": scan.job_listing.job_title,
                "recruiter_contact": scan.job_listing.recruiter_contact or "",
                "job_url": scan.job_listing.source_url or "",
                "description": (
                    f"AI Risk Scan #{scan.id} scored {scan.overall_risk_score}/100 ({scan.risk_level}). "
                    f"Summary: {scan.summary_explanation}"
                ),
            }

    if request.args.get("format") == "json" or wants_json_response():
        return jsonify(
            {
                "approved_alerts": [r.to_public_dict() for r in approved],
                "my_reports": [
                    {**r.to_public_dict(), "moderator_notes": r.moderator_notes or ""}
                    for r in my_reports
                ],
            }
        )

    return render_template(
        "reports.html",
        approved_alerts=[r.to_public_dict() for r in approved],
        my_reports=my_reports,
        prefill=prefill,
        today_iso=date.today().isoformat(),
    )


@reports_bp.route("/submit-report", methods=["POST"])
@login_required
@rate_limit("submit_report", max_requests=10, window_seconds=120)
def submit_report():
    """Submit a recruitment fraud report into admin moderation queue."""
    user = g.current_user
    company_name = (request.form.get("company_name") or "").strip()
    job_title = (request.form.get("job_title") or "").strip()
    recruiter_contact = (request.form.get("recruiter_contact") or "").strip()
    job_url = (request.form.get("job_url") or "").strip()
    description = (request.form.get("description") or "").strip()
    incident_date_str = (request.form.get("incident_date") or "").strip()
    scan_result_id = request.form.get("scan_result_id", type=int)

    errors: list[str] = []
    if len(company_name) < 2 or len(company_name) > 180:
        errors.append("Company name must be between 2 and 180 characters.")
    if len(job_title) < 2 or len(job_title) > 200:
        errors.append("Job title must be between 2 and 200 characters.")
    if len(description) < 20:
        errors.append("Please describe what made this recruitment interaction suspicious (at least 20 characters).")

    try:
        incident_date = datetime.strptime(incident_date_str, "%Y-%m-%d").date() if incident_date_str else date.today()
        if incident_date > date.today():
            errors.append("Incident date cannot be in the future.")
    except ValueError:
        errors.append("Invalid incident date format. Use YYYY-MM-DD.")
        incident_date = date.today()

    if job_url and not (job_url.lower().startswith("http://") or job_url.lower().startswith("https://")):
        errors.append("Job URL must begin with http:// or https://.")

    evidence_name = None
    evidence_file = request.files.get("evidence_image")
    if evidence_file and evidence_file.filename:
        evidence_name, img_err = save_validated_image(
            evidence_file, current_app.config["REPORT_UPLOAD_FOLDER"]
        )
        if img_err:
            errors.append(img_err)

    if errors:
        if wants_json_response():
            return jsonify({"error": errors[0], "errors": errors}), 400
        for err in errors:
            flash(err, "danger")
        return redirect(url_for("reports.community_reports"))

    norm = normalize_company_name(company_name)
    company = Company.query.filter_by(normalized_name=norm).first() if norm else None

    linked_scan = db.session.get(ScanResult, scan_result_id) if scan_result_id else None

    report = CommunityReport(
        reporter_user_id=user.id,
        company_id=company.id if company else None,
        scan_result_id=linked_scan.id if linked_scan else None,
        company_name=company_name[:180],
        job_title=job_title[:200],
        recruiter_contact=recruiter_contact[:200] if recruiter_contact else None,
        job_url=job_url[:500] if job_url else None,
        description=description,
        evidence_image=evidence_name,
        incident_date=incident_date,
        status="pending",
        is_demo=False,
    )
    db.session.add(report)
    db.session.commit()

    if wants_json_response():
        return jsonify(
            {
                "message": "Report submitted and queued for administrator verification before public display.",
                "report": report.to_public_dict(),
            }
        ), 201

    flash(
        "Thank you! Your report is queued for administrator moderation before being shared publicly.",
        "success",
    )
    return redirect(url_for("reports.community_reports"))
