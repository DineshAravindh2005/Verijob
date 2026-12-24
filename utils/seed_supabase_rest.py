"""Idempotent demo data seeder for Supabase via PostgREST HTTPS API (sb_secret key)."""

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


def seed_supabase_via_rest() -> dict:
    """Populate all 8 Supabase tables cleanly if users/companies are currently empty."""
    url = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    project_id = os.environ.get("SUPABASE_PROJECT_ID", "").strip()
    if not url and project_id:
        url = f"https://{project_id}.supabase.co"
    secret = os.environ.get("SUPABASE_SECRET_KEY", "").strip()

    if not url or not secret:
        raise RuntimeError("Missing SUPABASE_URL or SUPABASE_SECRET_KEY in environment/.env")

    existing_users = requests.get(
        f"{url}/rest/v1/users?select=id,email&limit=10",
        headers=_rest_headers(secret, return_repr=False),
        timeout=10,
    )
    existing_users.raise_for_status()
    existing_rows = existing_users.json()
    if existing_rows:
        existing_reports = requests.get(
            f"{url}/rest/v1/community_reports?select=id&limit=1",
            headers=_rest_headers(secret, return_repr=False),
            timeout=10,
        )
        existing_reports.raise_for_status()
        if existing_reports.json():
            return {"seeded": False, "reason": "Supabase tables already contain data"}
        # Finish seeding community_reports if partial run stopped at reports
        admin_user = next((u for u in existing_rows if u["email"] == "admin@verijob.demo"), existing_rows[0])
        student_user = next((u for u in existing_rows if u["email"] == "student@verijob.demo"), existing_rows[-1])
        comps = requests.get(f"{url}/rest/v1/companies?select=id,name", headers=_rest_headers(secret, False), timeout=10).json()
        comp_map = {c["name"]: c for c in comps}
        scans = requests.get(f"{url}/rest/v1/scan_results?select=id&order=id.asc", headers=_rest_headers(secret, False), timeout=10).json()
        scan_ids = [s["id"] for s in scans]
        today = date.today()
        _post_rows(
            url,
            secret,
            "community_reports",
            [
                {
                    "reporter_user_id": student_user["id"],
                    "company_id": comp_map.get("GlobalApex Staffing Solutions", {}).get("id"),
                    "scan_result_id": scan_ids[0] if scan_ids else None,
                    "company_name": "GlobalApex Staffing Solutions",
                    "job_title": "Urgent WFH Data Entry Operator",
                    "recruiter_contact": "hr.globalapex.careers@gmail.com",
                    "job_url": "http://bit.ly/globalapex-fast-hire",
                    "description": "[DEMO REPORT] Recruiter requested Rs. 1,499 UPI fee for registration & portal ID before issuing an appointment letter.",
                    "incident_date": (today - timedelta(days=4)).isoformat(),
                    "status": "approved",
                    "moderator_id": admin_user["id"],
                    "moderator_notes": "Verified upfront fee evidence pattern during demo moderation.",
                    "is_demo": True,
                },
                {
                    "reporter_user_id": student_user["id"],
                    "company_id": None,
                    "scan_result_id": None,
                    "company_name": "Zenith Remote Workforce",
                    "job_title": "Freshers Cloud Support Trainee",
                    "recruiter_contact": "+91-9876501234",
                    "job_url": "",
                    "description": "[DEMO REPORT] Demanded Rs. 2,500 laptop security deposit via PhonePe without holding any technical interview.",
                    "incident_date": (today - timedelta(days=2)).isoformat(),
                    "status": "approved",
                    "moderator_id": admin_user["id"],
                    "moderator_notes": "Confirmed advance-deposit scheme pattern.",
                    "is_demo": True,
                },
                {
                    "reporter_user_id": student_user["id"],
                    "company_id": comp_map.get("Kinetix Mobility Studio", {}).get("id"),
                    "scan_result_id": None,
                    "company_name": "Kinetix Mobility Studio",
                    "job_title": "Marketing Coordinator",
                    "recruiter_contact": "talent.desk.temp@yahoo.com",
                    "job_url": "",
                    "description": "[DEMO PENDING] Unsolicited Yahoo email impersonating studio hiring team asking to join Telegram group.",
                    "incident_date": (today - timedelta(days=1)).isoformat(),
                    "status": "pending",
                    "moderator_id": None,
                    "moderator_notes": None,
                    "is_demo": True,
                },
            ],
        )
        return {"seeded": True, "completed_reports": 3}

    # 1. Users + Admin
    inserted_users = _post_rows(
        url,
        secret,
        "users",
        [
            {
                "full_name": "Aarav Nair (Demo Admin)",
                "email": "admin@verijob.demo",
                "password_hash": generate_password_hash("VeriJobAdmin#2026"),
                "role": "admin",
                "organization_or_college": "VERIJOB Trust & Safety Lab",
                "is_active": True,
            },
            {
                "full_name": "Priya Sharma (Demo Student)",
                "email": "student@verijob.demo",
                "password_hash": generate_password_hash("VeriJobDemo#2026"),
                "role": "student",
                "organization_or_college": "National Institute of Technology",
                "is_active": True,
            },
        ],
    )
    admin_user = next(u for u in inserted_users if u["email"] == "admin@verijob.demo")
    student_user = next(u for u in inserted_users if u["email"] == "student@verijob.demo")

    _post_rows(
        url,
        secret,
        "admin",
        {
            "user_id": admin_user["id"],
            "admin_level": "super_admin",
            "department": "Recruitment Threat Intelligence",
            "last_action": "Initialized Supabase demo environment",
        },
    )

    # 2. Companies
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
                "verification_evidence": "[DEMO VERIFICATION RECORD] Corporate domain and careers email domain matched; zero fee complaints recorded.",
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
                "verification_evidence": "[DEMO VERIFICATION RECORD] University campus hiring partner profile verified.",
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
                "verification_evidence": "[DEMO ALERT] Repeated community reports of upfront registration fees via UPI and non-corporate Gmail recruiter accounts.",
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

    # 3. Sample Scanned Job Listings + AI Results + Indicators + History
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
                "user_id": student_user["id"],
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
                "user_id": student_user["id"],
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

        _post_rows(
            url,
            secret,
            "scan_history",
            {
                "user_id": student_user["id"],
                "scan_result_id": scan_row["id"],
                "job_title": item["job_title"],
                "company_name": comp["name"],
                "input_mode": item["input_mode"],
                "risk_score": analysis["overall_risk_score"],
                "risk_level": analysis["risk_level"],
            },
        )

    # 4. Community Reports
    today = date.today()
    _post_rows(
        url,
        secret,
        "community_reports",
        [
            {
                "reporter_user_id": student_user["id"],
                "company_id": comp_map["GlobalApex Staffing Solutions"]["id"],
                "scan_result_id": scan_ids[0],
                "company_name": "GlobalApex Staffing Solutions",
                "job_title": "Urgent WFH Data Entry Operator",
                "recruiter_contact": "hr.globalapex.careers@gmail.com",
                "job_url": "http://bit.ly/globalapex-fast-hire",
                "description": "[DEMO REPORT] Recruiter requested Rs. 1,499 UPI fee for registration & portal ID before issuing an appointment letter.",
                "incident_date": (today - timedelta(days=4)).isoformat(),
                "status": "approved",
                "moderator_id": admin_user["id"],
                "moderator_notes": "Verified upfront fee evidence pattern during demo moderation.",
                "is_demo": True,
            },
            {
                "reporter_user_id": student_user["id"],
                "company_id": None,
                "scan_result_id": None,
                "company_name": "Zenith Remote Workforce",
                "job_title": "Freshers Cloud Support Trainee",
                "recruiter_contact": "+91-9876501234",
                "job_url": "",
                "description": "[DEMO REPORT] Demanded Rs. 2,500 laptop security deposit via PhonePe without holding any technical interview.",
                "incident_date": (today - timedelta(days=2)).isoformat(),
                "status": "approved",
                "moderator_id": admin_user["id"],
                "moderator_notes": "Confirmed advance-deposit scheme pattern.",
                "is_demo": True,
            },
            {
                "reporter_user_id": student_user["id"],
                "company_id": comp_map["Kinetix Mobility Studio"]["id"],
                "scan_result_id": None,
                "company_name": "Kinetix Mobility Studio",
                "job_title": "Marketing Coordinator",
                "recruiter_contact": "talent.desk.temp@yahoo.com",
                "job_url": "",
                "description": "[DEMO PENDING] Unsolicited Yahoo email impersonating studio hiring team asking to join Telegram group.",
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
