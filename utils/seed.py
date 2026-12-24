"""Database seeding helper inserting reference company profiles and baseline AI benchmarks without hardcoded login accounts."""

from __future__ import annotations

import os
from datetime import date, timedelta

from ai_engine.risk_scoring import analyze_job_submission
from models import (
    AdminRecord,
    CommunityReport,
    Company,
    JobListing,
    RiskIndicator,
    ScanResult,
    User,
    db,
    normalize_company_name,
)
from models.user import utc_now
from utils.security import validate_email_input, validate_password_strength


def provision_admin_from_env() -> User | None:
    """Optionally create an initial admin ONLY when explicit env credentials are configured."""
    admin_email = os.environ.get("VERIJOB_ADMIN_EMAIL", "").strip().lower()
    admin_password = os.environ.get("VERIJOB_ADMIN_PASSWORD", "")
    admin_name = os.environ.get("VERIJOB_ADMIN_NAME", "VERIJOB Administrator").strip()
    if not admin_email or not admin_password:
        return None

    email_ok, normalized_email = validate_email_input(admin_email)
    pw_ok, _err = validate_password_strength(admin_password)
    if not email_ok or not pw_ok:
        return None

    existing = User.query.filter_by(email=normalized_email).first()
    if existing:
        return existing

    admin_user = User(
        full_name=admin_name[:120] or "VERIJOB Administrator",
        email=normalized_email,
        role="admin",
        organization_or_college="VERIJOB Trust & Safety Operations",
        is_active=True,
    )
    admin_user.set_password(admin_password)
    db.session.add(admin_user)
    db.session.flush()

    db.session.add(
        AdminRecord(
            user_id=admin_user.id,
            admin_level="super_admin",
            department="Recruitment Threat Intelligence",
            last_action="Provisioned administrator account",
            last_action_at=utc_now(),
        )
    )
    return admin_user


def seed_initial_data() -> dict:
    """Populate baseline company directory and public benchmark scans idempotently (no hardcoded user passwords)."""
    if Company.query.count() > 0:
        return {"seeded": False, "reason": "Database already initialized"}

    admin_user = provision_admin_from_env()
    admin_id = admin_user.id if admin_user else None

    # 1. Baseline Company Intelligence Records covering all verification tiers
    companies = [
        Company(
            name="StackGrid Analytics Pvt. Ltd.",
            normalized_name=normalize_company_name("StackGrid Analytics Pvt. Ltd."),
            official_website="https://stackgrid.io",
            official_domain="stackgrid.io",
            hr_contact_email="careers@stackgrid.io",
            industry="Cloud Data Engineering",
            headquarters="Bengaluru, India",
            verification_status="verified",
            verification_evidence=(
                "[DEMO VERIFICATION RECORD] Corporate domain and careers email domain matched; "
                "zero fee complaints recorded."
            ),
            is_demo=True,
        ),
        Company(
            name="Veritas Cloud Systems",
            normalized_name=normalize_company_name("Veritas Cloud Systems"),
            official_website="https://veritascloud.com",
            official_domain="veritascloud.com",
            hr_contact_email="university-recruiting@veritascloud.com",
            industry="Enterprise Software",
            headquarters="Hyderabad, India",
            verification_status="verified",
            verification_evidence=(
                "[DEMO VERIFICATION RECORD] University campus hiring partner profile verified."
            ),
            is_demo=True,
        ),
        Company(
            name="GlobalApex Staffing Solutions",
            normalized_name=normalize_company_name("GlobalApex Staffing Solutions"),
            official_website=None,
            official_domain=None,
            hr_contact_email="hr.globalapex.careers@gmail.com",
            industry="Unverified Staffing",
            headquarters="Unknown",
            verification_status="suspicious",
            verification_evidence=(
                "[DEMO ALERT] Repeated community reports of upfront registration fees via UPI "
                "and non-corporate Gmail recruiter accounts."
            ),
            is_demo=True,
        ),
        Company(
            name="Kinetix Mobility Studio",
            normalized_name=normalize_company_name("Kinetix Mobility Studio"),
            official_website="https://kinetixmobility.com",
            official_domain="kinetixmobility.com",
            hr_contact_email=None,
            industry="Design & Mobility Tech",
            headquarters="Pune, India",
            verification_status="unverified",
            verification_evidence=(
                "Company website listed; formal HR verification review is still pending."
            ),
            is_demo=True,
        ),
    ]
    db.session.add_all(companies)
    db.session.flush()
    company_map = {c.name: c for c in companies}

    # 2. Public Benchmark Scanned Job Listings (anonymous, evaluated through real AI engine)
    sample_jobs = [
        {
            "company": company_map["GlobalApex Staffing Solutions"],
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
            "company": company_map["Kinetix Mobility Studio"],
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
            "company": company_map["StackGrid Analytics Pvt. Ltd."],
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
        listing = JobListing(
            user_id=None,
            company_id=comp.id,
            input_mode=item["input_mode"],
            job_title=item["job_title"],
            company_name_input=item["company_name"],
            salary_text=item["salary_text"],
            recruiter_contact=item["recruiter_contact"],
            source_url=item["source_url"],
            description_text=item["description_text"],
            is_demo=True,
        )
        db.session.add(listing)
        db.session.flush()

        analysis = analyze_job_submission(
            job_title=item["job_title"],
            company_name=item["company_name"],
            salary_text=item["salary_text"],
            recruiter_contact=item["recruiter_contact"],
            description_text=item["description_text"],
            source_url=item["source_url"],
            company_record=comp.to_dict(),
        )

        scan = ScanResult(
            job_listing_id=listing.id,
            user_id=None,
            company_id=comp.id,
            overall_risk_score=analysis["overall_risk_score"],
            risk_level=analysis["risk_level"],
            ai_prediction=analysis["ai_prediction"],
            ml_probability=analysis["ml_probability"],
            model_mode=analysis["model_mode"],
            company_finding_status=analysis["company_finding_status"],
            summary_explanation=analysis["summary_explanation"],
            recommended_actions_json=analysis["recommended_actions"],
            is_demo=True,
        )
        db.session.add(scan)
        db.session.flush()
        scan_ids.append(scan.id)

        for ind in analysis["indicators"]:
            db.session.add(
                RiskIndicator(
                    scan_result_id=scan.id,
                    indicator_code=ind["code"],
                    category=ind["category"],
                    severity=ind["severity"],
                    weight=ind["weight"],
                    matched_phrase=ind.get("matched_phrase"),
                    explanation=ind["explanation"],
                )
            )

    # 3. Sample Reference Community Alerts (2 Approved, 1 Pending Moderation)
    today = date.today()
    reports = [
        CommunityReport(
            reporter_user_id=None,
            company_id=company_map["GlobalApex Staffing Solutions"].id,
            scan_result_id=scan_ids[0],
            company_name="GlobalApex Staffing Solutions",
            job_title="Urgent WFH Data Entry Operator",
            recruiter_contact="hr.globalapex.careers@gmail.com",
            job_url="http://bit.ly/globalapex-fast-hire",
            description=(
                "[SAMPLE RECORD] Recruiter requested Rs. 1,499 UPI fee for registration & portal ID "
                "before issuing an appointment letter."
            ),
            incident_date=today - timedelta(days=4),
            status="approved",
            moderator_id=admin_id,
            moderator_notes="Verified upfront fee evidence pattern.",
            reviewed_at=utc_now(),
            is_demo=True,
        ),
        CommunityReport(
            reporter_user_id=None,
            company_id=None,
            company_name="Zenith Remote Workforce",
            job_title="Freshers Cloud Support Trainee",
            recruiter_contact="+91-9876501234",
            job_url="",
            description=(
                "[SAMPLE RECORD] Demanded Rs. 2,500 laptop security deposit via PhonePe without holding "
                "any technical interview."
            ),
            incident_date=today - timedelta(days=2),
            status="approved",
            moderator_id=admin_id,
            moderator_notes="Confirmed advance-deposit scheme pattern.",
            reviewed_at=utc_now(),
            is_demo=True,
        ),
        CommunityReport(
            reporter_user_id=None,
            company_id=company_map["Kinetix Mobility Studio"].id,
            company_name="Kinetix Mobility Studio",
            job_title="Marketing Coordinator",
            recruiter_contact="talent.desk.temp@yahoo.com",
            job_url="",
            description=(
                "[SAMPLE PENDING] Unsolicited Yahoo email impersonating studio hiring team asking to join Telegram group."
            ),
            incident_date=today - timedelta(days=1),
            status="pending",
            is_demo=True,
        ),
    ]
    db.session.add_all(reports)
    db.session.commit()
    return {"seeded": True, "companies": len(companies), "scans": len(scan_ids), "reports": len(reports)}
