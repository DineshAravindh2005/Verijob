"""Idempotent reference data seeder for Supabase via PostgREST HTTPS API (zero default login accounts)."""

from __future__ import annotations

import os
import sys
from datetime import date, timedelta
from pathlib import Path

import requests
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

load_dotenv(BASE_DIR / ".env")

from ai_engine.risk_scoring import analyze_job_submission  # noqa: E402
from models.company import normalize_company_name  # noqa: E402
from utils.security import validate_email_input, validate_password_strength  # noqa: E402


def _rest_headers(secret_key: str, return_repr: bool = True) -> dict[str, str]:
    headers = {
        "apikey": secret_key,
        "Authorization": f"Bearer {secret_key}",
        "Content-Type": "application/json",
    }
    if return_repr:
        headers["Prefer"] = "return=representation"
    return headers


def _post_rows(base_url: str, secret_key: str, table: str, rows: list[dict] | dict) -> list[dict]:
    resp = requests.post(
        f"{base_url}/rest/v1/{table}",
        headers=_rest_headers(secret_key, return_repr=True),
        json=rows,
        timeout=15,
    )
    if not resp.ok:
        raise RuntimeError(f"Supabase insert into '{table}' failed ({resp.status_code}): {resp.text}")
    return resp.json()


def _maybe_provision_admin_rest(url: str, secret: str) -> int | None:
    """Provision an admin via Supabase REST ONLY if explicit env credentials are configured."""
    admin_email = os.environ.get("VERIJOB_ADMIN_EMAIL", "").strip().lower()
    admin_password = os.environ.get("VERIJOB_ADMIN_PASSWORD", "")
    admin_name = os.environ.get("VERIJOB_ADMIN_NAME", "VERIJOB Administrator").strip()
    if not admin_email or not admin_password:
        return None
    email_ok, normalized_email = validate_email_input(admin_email)
    pw_ok, _err = validate_password_strength(admin_password)
    if not email_ok or not pw_ok:
        return None

    existing = requests.get(
        f"{url}/rest/v1/users?email=eq.{normalized_email}&select=id",
        headers=_rest_headers(secret, return_repr=False),
        timeout=10,
    )
    existing.raise_for_status()
    rows = existing.json()
    if rows:
        return rows[0]["id"]

    inserted = _post_rows(
        url,
        secret,
        "users",
        [
            {
                "full_name": admin_name[:120] or "VERIJOB Administrator",
                "email": normalized_email,
                "password_hash": generate_password_hash(admin_password),
                "role": "admin",
                "organization_or_college": "VERIJOB Trust & Safety Operations",
                "is_active": True,
            }
        ],
    )[0]
    _post_rows(
        url,
        secret,
        "admin",
        {
            "user_id": inserted["id"],
            "admin_level": "super_admin",
            "department": "Recruitment Threat Intelligence",
            "last_action": "Provisioned administrator account",
        },
    )
    return inserted["id"]


def seed_supabase_via_rest() -> dict:
    """Populate baseline reference companies and benchmark scans without hardcoded user passwords."""
    url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    project_id = os.environ.get("SUPABASE_PROJECT_ID", "").strip()
    if not url and project_id:
        url = f"https://{project_id}.supabase.co"
    secret = os.environ.get("SUPABASE_SECRET_KEY", "").strip()

    if not url or not secret:
        raise RuntimeError("Missing SUPABASE_URL or SUPABASE_SECRET_KEY in environment/.env")

    existing_companies = requests.get(
        f"{url}/rest/v1/companies?select=id&limit=1",
        headers=_rest_headers(secret, return_repr=False),
        timeout=10,
    )
    existing_companies.raise_for_status()
    if existing_companies.json():
        return {"seeded": False, "reason": "Supabase reference directory already initialized"}

    admin_id = _maybe_provision_admin_rest(url, secret)

    # 1. Reference Companies
    inserted_companies = _post_rows(
        url,
        secret,
        "companies",
        [
            {
                "name": "StackGrid Analytics Pvt. Ltd.",
                "normalized_name": normalize_company_name("StackGrid Analytics Pvt. Ltd."),
                "official_website": "https://stackgrid.io",
                "official_domain": "stackgrid.io",
                "hr_contact_email": "careers@stackgrid.io",
                "industry": "Cloud Data Engineering",
                "headquarters": "Bengaluru, India",
                "verification_status": "verified",
                "verification_evidence": "[REFERENCE RECORD] Corporate domain and careers email domain matched; zero fee complaints recorded.",
                "is_demo": True,
            },
            {
                "name": "Veritas Cloud Systems",
                "normalized_name": normalize_company_name("Veritas Cloud Systems"),
                "official_website": "https://veritascloud.com",
                "official_domain": "veritascloud.com",
                "hr_contact_email": "university-recruiting@veritascloud.com",
                "industry": "Enterprise Software",
                "headquarters": "Hyderabad, India",
                "verification_status": "verified",
                "verification_evidence": "[REFERENCE RECORD] University campus hiring partner profile verified.",
                "is_demo": True,
            },
            {
                "name": "GlobalApex Staffing Solutions",
                "normalized_name": normalize_company_name("GlobalApex Staffing Solutions"),
                "official_website": None,
                "official_domain": None,
                "hr_contact_email": "hr.globalapex.careers@gmail.com",
                "industry": "Unverified Staffing",
                "headquarters": "Unknown",
                "verification_status": "suspicious",
                "verification_evidence": "[REFERENCE ALERT] Repeated community reports of upfront registration fees via UPI and non-corporate Gmail recruiter accounts.",
                "is_demo": True,
            },
            {
                "name": "Kinetix Mobility Studio",
                "normalized_name": normalize_company_name("Kinetix Mobility Studio"),
                "official_website": "https://kinetixmobility.com",
                "official_domain": "kinetixmobility.com",
                "hr_contact_email": None,
                "industry": "Design & Mobility Tech",
                "headquarters": "Pune, India",
                "verification_status": "unverified",
                "verification_evidence": "Company website listed; formal HR verification review is still pending.",
                "is_demo": True,
            },
        ],
    )
    comp_map = {c["name"]: c for c in inserted_companies}

    # 2. Public Benchmark Scanned Job Listings + AI Results
    sample_jobs = [
        {
            "company": comp_map["GlobalApex Staffing Solutions"],
            "input_mode": "text",
            "job_title": "Urgent WFH Data Entry Operator (Direct Joining)",
            "company_name": "GlobalApex Staffing Solutions",
            "salary_text": "Rs. 48,000 per week",
            "recruiter_contact": "hr.globalapex.careers@gmail.com / WhatsApp +91-9800112233",
            "source_url": "http://bit.ly/globalapex-fast-hire",
            "description_text": (
                "100% job guarantee with NO INTERVIEW! HURRY only 5 slots left!!! "
                "Candidates must pay a refundable security deposit and registration fee of Rs. 1,499 "
                "via UPI/GPay prior to spot offer letter generation. Send scanned Aadhaar and PAN card on WhatsApp today."
            ),
        },
        {
            "company": comp_map["Kinetix Mobility Studio"],
            "input_mode": "text",
            "job_title": "Remote Marketing & Brand Intern",
            "company_name": "Kinetix Mobility Studio",
            "salary_text": "Rs. 25,000 / month",
            "recruiter_contact": "kinetix.talentdesk@gmail.com",
            "source_url": "",
            "description_text": (
                "Looking for enthusiastic interns to manage weekly brand campaigns and graphic outreach. "
                "Quick onboarding this week! Reach out via Gmail or Telegram to share portfolio."
            ),
        },
        {
            "company": comp_map["StackGrid Analytics Pvt. Ltd."],
            "input_mode": "text",
            "job_title": "Junior Python Backend Engineer",
            "company_name": "StackGrid Analytics Pvt. Ltd.",
            "salary_text": "INR 7.5 LPA",
            "recruiter_contact": "careers@stackgrid.io",
            "source_url": "https://stackgrid.io/careers/python-backend",
            "description_text": (
                "Hiring Junior Python Developers proficient in Flask, MySQL indexing, RESTful API design, "
                "and automated testing with pytest. Interview process comprises an online coding assessment, "
                "two technical interviews, and an HR discussion. We never charge candidates any fee at any stage."
            ),
        },
    ]

    scan_ids: list[int] = []
    for item in sample_jobs:
        comp = item["company"]
        listing_row = _post_rows(
            url,
            secret,
            "job_listings",
            {
                "user_id": None,
                "company_id": comp["id"],
                "input_mode": item["input_mode"],
                "job_title": item["job_title"],
                "company_name_input": item["company_name"],
                "salary_text": item["salary_text"],
                "recruiter_contact": item["recruiter_contact"],
                "source_url": item["source_url"],
                "description_text": item["description_text"],
                "is_demo": True,
            },
        )[0]

        analysis = analyze_job_submission(
            job_title=item["job_title"],
            company_name=item["company_name"],
            salary_text=item["salary_text"],
            recruiter_contact=item["recruiter_contact"],
            description_text=item["description_text"],
            source_url=item["source_url"],
            company_record=comp,
        )

        scan_row = _post_rows(
            url,
            secret,
            "scan_results",
            {
                "job_listing_id": listing_row["id"],
                "user_id": None,
                "company_id": comp["id"],
                "overall_risk_score": analysis["overall_risk_score"],
                "risk_level": analysis["risk_level"],
                "ai_prediction": analysis["ai_prediction"],
                "ml_probability": analysis["ml_probability"],
                "model_mode": analysis["model_mode"],
                "company_finding_status": analysis["company_finding_status"],
                "summary_explanation": analysis["summary_explanation"],
                "recommended_actions_json": analysis["recommended_actions"],
                "is_demo": True,
            },
        )[0]
        scan_ids.append(scan_row["id"])

        if analysis["indicators"]:
            _post_rows(
                url,
                secret,
                "risk_indicators",
                [
                    {
                        "scan_result_id": scan_row["id"],
                        "indicator_code": ind["code"][:80],
                        "category": ind["category"][:80],
                        "severity": ind["severity"],
                        "weight": int(ind["weight"]),
                        "matched_phrase": (ind.get("matched_phrase") or "")[:255],
                        "explanation": ind["explanation"],
                    }
                    for ind in analysis["indicators"]
                ],
            )

    # 3. Reference Community Reports
    today = date.today()
    _post_rows(
        url,
        secret,
        "community_reports",
        [
            {
                "reporter_user_id": None,
                "company_id": comp_map["GlobalApex Staffing Solutions"]["id"],
                "scan_result_id": scan_ids[0],
                "company_name": "GlobalApex Staffing Solutions",
                "job_title": "Urgent WFH Data Entry Operator",
                "recruiter_contact": "hr.globalapex.careers@gmail.com",
                "job_url": "http://bit.ly/globalapex-fast-hire",
                "description": "[SAMPLE RECORD] Recruiter requested Rs. 1,499 UPI fee for registration & portal ID before issuing an appointment letter.",
                "incident_date": (today - timedelta(days=4)).isoformat(),
                "status": "approved",
                "moderator_id": admin_id,
                "moderator_notes": "Verified upfront fee evidence pattern.",
                "is_demo": True,
            },
            {
                "reporter_user_id": None,
                "company_id": None,
                "scan_result_id": None,
                "company_name": "Zenith Remote Workforce",
                "job_title": "Freshers Cloud Support Trainee",
                "recruiter_contact": "+91-9876501234",
                "job_url": "",
                "description": "[SAMPLE RECORD] Demanded Rs. 2,500 laptop security deposit via PhonePe without holding any technical interview.",
                "incident_date": (today - timedelta(days=2)).isoformat(),
                "status": "approved",
                "moderator_id": admin_id,
                "moderator_notes": "Confirmed advance-deposit scheme pattern.",
                "is_demo": True,
            },
            {
                "reporter_user_id": None,
                "company_id": comp_map["Kinetix Mobility Studio"]["id"],
                "scan_result_id": None,
                "company_name": "Kinetix Mobility Studio",
                "job_title": "Marketing Coordinator",
                "recruiter_contact": "talent.desk.temp@yahoo.com",
                "job_url": "",
                "description": "[SAMPLE PENDING] Unsolicited Yahoo email impersonating studio hiring team asking to join Telegram group.",
                "incident_date": (today - timedelta(days=1)).isoformat(),
                "status": "pending",
                "moderator_id": None,
                "moderator_notes": None,
                "is_demo": True,
            },
        ],
    )

    return {"seeded": True, "companies": len(inserted_companies), "scans": len(scan_ids)}


if __name__ == "__main__":
    print(seed_supabase_via_rest())
