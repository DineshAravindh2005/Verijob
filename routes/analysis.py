"""AI Job Scanner routes: /scanner, /analyze-job, /analyze-image, /analyze-url, /results."""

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
    session,
    url_for,
)

from ai_engine.image_extractor import extract_text_from_image
from ai_engine.risk_scoring import analyze_job_submission
from ai_engine.url_analyzer import inspect_job_url
from models import (
    CommunityReport,
    Company,
    JobListing,
    RiskIndicator,
    ScanHistory,
    ScanResult,
    db,
    normalize_company_name,
)
from utils.security import rate_limit, save_validated_image, wants_json_response

analysis_bp = Blueprint("analysis", __name__)


def _resolve_or_create_company(company_name: str) -> Company | None:
    """Look up existing company or create an insufficient_info dossier when named."""
    clean_name = (company_name or "").strip()
    norm = normalize_company_name(clean_name)
    if not norm:
        return None

    existing = Company.query.filter_by(normalized_name=norm).first()
    if existing:
        return existing

    # Avoid creating noisy placeholder companies for generic obfuscated words
    if norm in {"confidential", "confidential hiring", "n a", "unknown", "private", "mnc company"}:
        return None

    new_company = Company(
        name=clean_name[:180],
        normalized_name=norm[:180],
        verification_status="insufficient_info",
        verification_evidence=(
            "Created automatically from a submitted job scan; no independent verification record yet."
        ),
        is_demo=False,
    )
    db.session.add(new_company)
    db.session.flush()
    return new_company


def _persist_scan(
    *,
    input_mode: str,
    job_title: str,
    company_name: str,
    salary_text: str,
    recruiter_contact: str,
    source_url: str,
    description_text: str,
    image_filename: str | None = None,
    extracted_text: str | None = None,
    ocr_confidence: float | None = None,
    url_inspection: dict | None = None,
) -> ScanResult:
    """Execute full AI fraud scoring and save JobListing + ScanResult + Indicators + History."""
    user = getattr(g, "current_user", None)
    company = _resolve_or_create_company(company_name)

    approved_reports = 0
    if company:
        approved_reports = CommunityReport.query.filter_by(
            company_id=company.id, status="approved"
        ).count()
    elif company_name.strip():
        approved_reports = CommunityReport.query.filter(
            CommunityReport.company_name.ilike(company_name.strip()),
            CommunityReport.status == "approved",
        ).count()

    analysis = analyze_job_submission(
        job_title=job_title,
        company_name=company_name,
        salary_text=salary_text,
        recruiter_contact=recruiter_contact,
        description_text=description_text,
        source_url=source_url,
        company_record=company.to_dict() if company else None,
        url_inspection=url_inspection,
        approved_report_count=approved_reports,
        model_path=current_app.config.get("MODEL_ARTIFACT_PATH"),
    )

    listing = JobListing(
        user_id=user.id if user else None,
        company_id=company.id if company else None,
        input_mode=input_mode,
        job_title=job_title[:200],
        company_name_input=company_name[:180] if company_name else None,
        salary_text=salary_text[:150] if salary_text else None,
        recruiter_contact=recruiter_contact[:200] if recruiter_contact else None,
        source_url=source_url[:500] if source_url else None,
        image_filename=image_filename,
        extracted_text=extracted_text,
        description_text=description_text,
        is_demo=False,
    )
    db.session.add(listing)
    db.session.flush()

    scan = ScanResult(
        job_listing_id=listing.id,
        user_id=user.id if user else None,
        company_id=company.id if company else None,
        overall_risk_score=analysis["overall_risk_score"],
        risk_level=analysis["risk_level"],
        ai_prediction=analysis["ai_prediction"],
        ml_probability=analysis["ml_probability"],
        model_mode=analysis["model_mode"],
        company_finding_status=analysis["company_finding_status"],
        summary_explanation=analysis["summary_explanation"],
        recommended_actions_json=analysis["recommended_actions"],
        url_analysis_json=url_inspection,
        ocr_confidence=ocr_confidence,
        is_demo=False,
    )
    db.session.add(scan)
    db.session.flush()

    for ind in analysis["indicators"]:
        db.session.add(
            RiskIndicator(
                scan_result_id=scan.id,
                indicator_code=ind["code"][:80],
                category=ind["category"][:80],
                severity=ind["severity"],
                weight=int(ind["weight"]),
                matched_phrase=(ind.get("matched_phrase") or "")[:255],
                explanation=ind["explanation"],
            )
        )

    if user:
        db.session.add(
            ScanHistory(
                user_id=user.id,
                scan_result_id=scan.id,
                job_title=listing.job_title,
                company_name=company.name if company else (company_name[:180] if company_name else None),
                input_mode=input_mode,
                risk_score=scan.overall_risk_score,
                risk_level=scan.risk_level,
            )
        )
    else:
        guest_ids = list(session.get("guest_scan_ids", []))
        guest_ids.append(scan.id)
        session["guest_scan_ids"] = guest_ids[-20:]

    db.session.commit()
    return scan


@analysis_bp.route("/scanner", methods=["GET"])
def scanner_page():
    """Render the multi-mode AI Job Scanner console."""
    active_tab = (request.args.get("tab") or "text").lower()
    if active_tab not in {"text", "image", "url"}:
        active_tab = "text"
    return render_template("scanner.html", active_tab=active_tab)


@analysis_bp.route("/analyze-job", methods=["POST"])
@rate_limit("analyze_job", max_requests=25, window_seconds=60)
def analyze_job():
    """Analyze pasted or OCR-edited job text with ML + NLP heuristics."""
    payload = request.get_json(silent=True) if request.is_json else request.form

    job_title = (payload.get("job_title") or "").strip()
    company_name = (payload.get("company_name") or "").strip()
    salary_text = (payload.get("salary_text") or "").strip()
    recruiter_contact = (payload.get("recruiter_contact") or "").strip()
    source_url = (payload.get("source_url") or "").strip()
    description_text = (payload.get("description_text") or "").strip()
    input_mode = (payload.get("input_mode") or "text").strip().lower()
    if input_mode not in {"text", "image", "url"}:
        input_mode = "text"

    image_filename = (payload.get("image_filename") or "").strip() or None
    extracted_text = (payload.get("extracted_text") or "").strip() or None
    ocr_conf_raw = payload.get("ocr_confidence")
    try:
        ocr_confidence = float(ocr_conf_raw) if ocr_conf_raw not in (None, "") else None
    except (TypeError, ValueError):
        ocr_confidence = None

    if not job_title or len(job_title) < 2:
        msg = "Please provide a job title (at least 2 characters)."
        if wants_json_response():
            return jsonify({"error": msg}), 400
        flash(msg, "danger")
        return redirect(url_for("analysis.scanner_page"))

    if not description_text or len(description_text) < 15:
        msg = "Please provide a job description (at least 15 characters) for meaningful AI analysis."
        if wants_json_response():
            return jsonify({"error": msg}), 400
        flash(msg, "danger")
        return redirect(url_for("analysis.scanner_page"))

    if len(description_text) > 15000:
        description_text = description_text[:15000]

    url_inspection = None
    if source_url:
        url_inspection = inspect_job_url(
            source_url,
            timeout=current_app.config.get("URL_FETCH_TIMEOUT", 6),
            max_bytes=current_app.config.get("URL_FETCH_MAX_BYTES", 512 * 1024),
            max_redirects=current_app.config.get("URL_MAX_REDIRECTS", 3),
            fetch_content=False,
        )

    scan = _persist_scan(
        input_mode=input_mode,
        job_title=job_title,
        company_name=company_name,
        salary_text=salary_text,
        recruiter_contact=recruiter_contact,
        source_url=source_url,
        description_text=description_text,
        image_filename=image_filename,
        extracted_text=extracted_text,
        ocr_confidence=ocr_confidence,
        url_inspection=url_inspection,
    )

    result_url = url_for("analysis.view_result", scan_id=scan.id)
    if wants_json_response():
        return jsonify({"scan_id": scan.id, "redirect_url": result_url, "result": scan.to_dict()}), 201
    return redirect(result_url)


@analysis_bp.route("/analyze-image", methods=["POST"])
@rate_limit("analyze_image", max_requests=15, window_seconds=60)
def analyze_image():
    """Upload job advertisement image safely, run EasyOCR, and return editable text + hints."""
    file_obj = request.files.get("image")
    saved_name, err = save_validated_image(
        file_obj, current_app.config["SCAN_UPLOAD_FOLDER"]
    )
    if err or not saved_name:
        if wants_json_response():
            return jsonify({"error": err or "Invalid image upload."}), 400
        flash(err or "Invalid image upload.", "danger")
        return redirect(url_for("analysis.scanner_page", tab="image"))

    saved_path = current_app.config["SCAN_UPLOAD_FOLDER"] / saved_name
    ocr_result = extract_text_from_image(saved_path)
    ocr_result["image_filename"] = saved_name

    # Optionally perform immediate scan if client passes auto_analyze=1 and text was found
    auto_analyze = (request.form.get("auto_analyze") or "").strip().lower() in {"1", "true", "yes"}
    if auto_analyze and ocr_result.get("extracted_text"):
        hints = ocr_result.get("hints") or {}
        title = (request.form.get("job_title") or hints.get("job_title") or "Job Poster Scan").strip()
        scan = _persist_scan(
            input_mode="image",
            job_title=title,
            company_name=(request.form.get("company_name") or hints.get("company_name") or "").strip(),
            salary_text=(request.form.get("salary_text") or hints.get("salary_text") or "").strip(),
            recruiter_contact=(request.form.get("recruiter_contact") or hints.get("recruiter_contact") or "").strip(),
            source_url=(request.form.get("source_url") or hints.get("source_url") or "").strip(),
            description_text=ocr_result["extracted_text"],
            image_filename=saved_name,
            extracted_text=ocr_result["extracted_text"],
            ocr_confidence=ocr_result.get("confidence"),
        )
        ocr_result["scan_id"] = scan.id
        ocr_result["redirect_url"] = url_for("analysis.view_result", scan_id=scan.id)
        if not wants_json_response():
            return redirect(ocr_result["redirect_url"])

    if wants_json_response():
        status_code = 200 if ocr_result["status"] in {"success", "no_text_detected", "ocr_unavailable", "ocr_error"} else 400
        return jsonify(ocr_result), status_code

    flash(ocr_result.get("message", "OCR completed."), "info")
    return redirect(url_for("analysis.scanner_page", tab="image"))


@analysis_bp.route("/analyze-url", methods=["POST"])
@rate_limit("analyze_url", max_requests=15, window_seconds=60)
def analyze_url():
    """Inspect a public job URL under SSRF limits and analyze retrieved content or domain signals."""
    payload = request.get_json(silent=True) if request.is_json else request.form
    target_url = (payload.get("url") or "").strip()
    mode = (payload.get("mode") or "scan").strip().lower()

    if not target_url:
        msg = "Please enter a job advertisement URL starting with http:// or https://."
        if wants_json_response():
            return jsonify({"error": msg}), 400
        flash(msg, "danger")
        return redirect(url_for("analysis.scanner_page", tab="url"))

    inspection = inspect_job_url(
        target_url,
        timeout=current_app.config.get("URL_FETCH_TIMEOUT", 6),
        max_bytes=current_app.config.get("URL_FETCH_MAX_BYTES", 512 * 1024),
        max_redirects=current_app.config.get("URL_MAX_REDIRECTS", 3),
        fetch_content=True,
    )

    if mode == "extract":
        return jsonify(inspection), 200

    job_title = (payload.get("job_title") or inspection.get("page_title") or f"URL Inspection ({inspection.get('hostname') or 'External Link'})").strip()
    company_name = (payload.get("company_name") or "").strip()
    extra_notes = (payload.get("notes") or "").strip()

    fetched_body = inspection.get("extracted_text") or ""
    if fetched_body:
        desc = f"{fetched_body}\n{extra_notes}".strip()
    else:
        desc = (
            f"URL Verification Status: {inspection.get('fetch_status')}. "
            f"Details: {inspection.get('fetch_message')} "
            f"{extra_notes}"
        ).strip()

    scan = _persist_scan(
        input_mode="url",
        job_title=job_title[:200],
        company_name=company_name,
        salary_text=(payload.get("salary_text") or "").strip(),
        recruiter_contact=(payload.get("recruiter_contact") or "").strip(),
        source_url=target_url,
        description_text=desc,
        url_inspection=inspection,
    )

    result_url = url_for("analysis.view_result", scan_id=scan.id)
    if wants_json_response():
        return jsonify(
            {
                "scan_id": scan.id,
                "redirect_url": result_url,
                "url_inspection": inspection,
                "result": scan.to_dict(),
            }
        ), 201
    return redirect(result_url)


@analysis_bp.route("/results/<int:scan_id>", methods=["GET"])
def view_result(scan_id: int):
    """Display explainable AI scan results to authorized owner, guest session, or admin."""
    scan = db.session.get(ScanResult, scan_id)
    if not scan:
        abort(404)

    user = getattr(g, "current_user", None)
    guest_ids = session.get("guest_scan_ids", [])
    allowed = (
        scan.is_demo
        or (scan.user_id is None and scan.id in guest_ids)
        or (user and (user.id == scan.user_id or user.is_admin))
        or (scan.id in guest_ids)
    )
    if not allowed:
        abort(403)

    return render_template("results.html", scan=scan, listing=scan.job_listing, company=scan.company)
