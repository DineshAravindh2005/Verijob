"""Company Intelligence module with strict verified vs unverified tiers."""

from __future__ import annotations

from flask import Blueprint, abort, jsonify, render_template, request

from models import CommunityReport, Company, JobListing, db
from utils.security import wants_json_response

company_bp = Blueprint("company", __name__)


@company_bp.route("/company-search", methods=["GET"])
def company_search():
    """Search corporate records cleanly and present evidence-backed status."""
    q = (request.args.get("q") or "").strip()
    status_filter = (request.args.get("status") or "").strip()

    query = Company.query
    if q:
        like_term = f"%{q}%"
        query = query.filter(
            db.or_(
                Company.name.ilike(like_term),
                Company.official_domain.ilike(like_term),
                Company.industry.ilike(like_term),
            )
        )
    if status_filter in {"verified", "unverified", "suspicious", "insufficient_info"}:
        query = query.filter_by(verification_status=status_filter)

    companies = query.order_by(Company.updated_at.desc()).limit(40).all()

    enriched: list[dict] = []
    for comp in companies:
        approved_reports = (
            CommunityReport.query.filter_by(company_id=comp.id, status="approved")
            .order_by(CommunityReport.created_at.desc())
            .all()
        )
        recent_jobs = (
            JobListing.query.filter_by(company_id=comp.id)
            .order_by(JobListing.created_at.desc())
            .limit(4)
            .all()
        )
        enriched.append(
            {
                "company": comp,
                "approved_reports": [r.to_public_dict() for r in approved_reports],
                "approved_report_count": len(approved_reports),
                "job_count": JobListing.query.filter_by(company_id=comp.id).count(),
                "recent_jobs": recent_jobs,
            }
        )

    if request.args.get("format") == "json" or wants_json_response():
        return jsonify(
            {
                "query": q,
                "count": len(enriched),
                "companies": [
                    {
                        **item["company"].to_dict(),
                        "approved_report_count": item["approved_report_count"],
                        "job_count": item["job_count"],
                    }
                    for item in enriched
                ],
            }
        )

    return render_template(
        "company.html",
        q=q,
        status_filter=status_filter,
        results=enriched,
    )


@company_bp.route("/company/<int:company_id>", methods=["GET"])
def company_detail(company_id: int):
    """View detailed company verification dossier, approved reports, and scanned roles."""
    comp = db.session.get(Company, company_id)
    if not comp:
        abort(404)

    approved_reports = (
        CommunityReport.query.filter_by(company_id=comp.id, status="approved")
        .order_by(CommunityReport.created_at.desc())
        .all()
    )
    listings = (
        JobListing.query.filter_by(company_id=comp.id)
        .order_by(JobListing.created_at.desc())
        .limit(12)
        .all()
    )
    return render_template(
        "company.html",
        q=comp.name,
        status_filter="",
        selected_company=comp,
        selected_reports=[r.to_public_dict() for r in approved_reports],
        selected_listings=listings,
        results=[],
    )
