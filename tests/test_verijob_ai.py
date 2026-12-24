"""Comprehensive unit and integration tests for VERIJOB AI."""

from __future__ import annotations

import io
import os
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

VERIJOB_ROOT = Path(__file__).resolve().parent.parent
if str(VERIJOB_ROOT) not in sys.path:
    sys.path.insert(0, str(VERIJOB_ROOT))

from app import create_app  # noqa: E402
from config import TestingConfig  # noqa: E402
from models import AdminRecord, CommunityReport, Company, ScanHistory, ScanResult, User, db  # noqa: E402
from models.report import mask_sensitive_contact  # noqa: E402
from utils.seed import seed_initial_data  # noqa: E402
from ai_engine.predict import clear_model_cache, predict_fraud_probability  # noqa: E402
from ai_engine.risk_scoring import analyze_job_submission  # noqa: E402
from ai_engine.url_analyzer import analyze_url_structure, validate_safe_public_url  # noqa: E402


@pytest.fixture()
def app_ctx():
    """Create isolated Flask app with test-only users and baseline company data."""
    test_app = create_app(TestingConfig)
    with test_app.app_context():
        db.create_all()
        seed_initial_data()
        # Verify production seeder created zero default user/admin accounts
        assert User.query.count() == 0

        admin_user = User(full_name="Test Admin", email="test.admin@unit.local", role="admin", is_active=True)
        admin_user.set_password("UnitAdmin#9876")
        student_user = User(full_name="Test Student", email="test.student@unit.local", role="student", is_active=True)
        student_user.set_password("UnitStudent#9876")
        db.session.add_all([admin_user, student_user])
        db.session.flush()
        db.session.add(AdminRecord(user_id=admin_user.id, admin_level="super_admin", department="QA"))
        db.session.commit()
        yield test_app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app_ctx):
    return app_ctx.test_client()


def test_landing_page_and_health(client):
    resp = client.get("/")
    assert resp.status_code == 200
    body = resp.get_data(as_text=True)
    assert "VERIJOB" in body
    assert "YOUR CAREER DESERVES" in body
    assert "A SAFER START." in body

    health = client.get("/health")
    assert health.status_code == 200
    assert health.get_json()["service"] == "VERIJOB AI"


def test_ml_fraud_vs_legitimate_scoring():
    fraud = analyze_job_submission(
        job_title="Urgent WFH Data Entry Operator",
        company_name="Confidential",
        salary_text="Rs. 45,000 per week",
        recruiter_contact="fast.hr.team@gmail.com / WhatsApp +91-9988776655",
        source_url="http://bit.ly/pay-slot-now",
        description_text=(
            "100% job guarantee with zero interview! HURRY!!! Candidates must pay a "
            "refundable security deposit and registration fee of Rs. 1,500 via UPI before "
            "receiving spot offer letter. Send scanned Aadhaar and PAN card on WhatsApp."
        ),
    )
    assert fraud["risk_level"] == "High"
    assert fraud["overall_risk_score"] >= 61
    assert fraud["model_mode"] == "ml_tfidf_logreg"
    codes = {i["code"] for i in fraud["indicators"]}
    assert "registration_fee" in codes
    assert "security_deposit" in codes

    legit = analyze_job_submission(
        job_title="Junior Python Backend Engineer",
        company_name="StackGrid Analytics Pvt. Ltd.",
        salary_text="INR 7.5 LPA",
        recruiter_contact="careers@stackgrid.io",
        source_url="https://stackgrid.io/careers/python",
        company_record={"name": "StackGrid Analytics Pvt. Ltd.", "official_domain": "stackgrid.io", "verification_status": "verified"},
        description_text=(
            "Seeking a Junior Python Developer with Flask, MySQL query optimization, and pytest experience. "
            "Selection includes online coding test, two technical interviews, and HR review. "
            "We never charge candidates any registration fee or deposit at any stage."
        ),
    )
    assert legit["risk_level"] == "Low"
    assert legit["overall_risk_score"] <= 30


def test_baseline_fallback_when_model_missing(tmp_path):
    clear_model_cache()
    missing = tmp_path / "nonexistent.joblib"
    out = predict_fraud_probability(
        job_title="Data Entry",
        description_text="Pay registration fee and security deposit via UPI now.",
        model_path=missing,
    )
    assert out["model_mode"] == "rule_baseline_fallback"
    assert out["probability"] > 0.5
    clear_model_cache()


def test_ssrf_url_blocking_and_structure():
    for unsafe_url in (
        "http://127.0.0.1/admin",
        "http://localhost:5000/dashboard",
        "http://169.254.169.254/latest/meta-data/",
        "http://192.168.1.10/internal",
        "ftp://example.com/job.pdf",
        "https://user:secret@example.com/job",
    ):
        ok, _msg, _meta = validate_safe_public_url(unsafe_url)
        assert not ok, f"Expected SSRF/safety block for {unsafe_url}"

    struct = analyze_url_structure("http://bit.ly/fake-hiring-link")
    flag_codes = {f["code"] for f in struct["flags"]}
    assert "insecure_http_scheme" in flag_codes
    assert "url_shortener" in flag_codes


def test_registration_login_profile_and_password_reset(client, app_ctx):
    # Register new student
    reg = client.post(
        "/register",
        data={
            "full_name": "Kiran Deshmukh",
            "email": "kiran@college.edu",
            "password": "SafePassword123",
            "confirm_password": "SafePassword123",
            "role": "student",
            "organization_or_college": "COEP Pune",
        },
        follow_redirects=True,
    )
    assert reg.status_code == 200
    assert "Kiran Deshmukh" in reg.get_data(as_text=True)

    # Use real HTTP /forgot-password -> extract timed reset token -> /reset-password
    client.post("/logout")
    forgot = client.post(
        "/forgot-password",
        data={"email": "kiran@college.edu"},
        follow_redirects=True,
    )
    assert forgot.status_code == 200
    forgot_html = forgot.get_data(as_text=True)
    assert "/reset-password?token=" in forgot_html

    import re
    m = re.search(r"/reset-password\?token=([^&\"']+)", forgot_html)
    assert m is not None
    raw_token = m.group(1)

    # Reset password flow
    reset = client.post(
        "/reset-password",
        data={
            "email": "kiran@college.edu",
            "token": raw_token,
            "password": "UpdatedPass456",
            "confirm_password": "UpdatedPass456",
        },
        follow_redirects=True,
    )
    assert reset.status_code == 200
    db.session.expire_all()
    user = User.query.filter_by(email="kiran@college.edu").first()
    assert user.check_password("UpdatedPass456")

    # Login with new password & logout via POST
    relogin = client.post(
        "/login",
        data={"email": "kiran@college.edu", "password": "UpdatedPass456"},
        follow_redirects=True,
    )
    assert relogin.status_code == 200
    out = client.post("/logout", follow_redirects=True)
    assert out.status_code == 200


def test_rbac_blocks_student_from_admin_and_allows_admin(client):
    # Student login
    client.post(
        "/login",
        data={"email": "test.student@unit.local", "password": "UnitStudent#9876"},
        follow_redirects=True,
    )
    denied = client.get("/admin/dashboard")
    assert denied.status_code == 403

    denied_mod = client.post("/admin/reports/1/moderate", data={"action": "approve"})
    assert denied_mod.status_code == 403

    client.post("/logout")

    # Admin login
    client.post(
        "/login",
        data={"email": "test.admin@unit.local", "password": "UnitAdmin#9876"},
        follow_redirects=True,
    )
    ok_admin = client.get("/admin/dashboard")
    assert ok_admin.status_code == 200
    assert "Trust &amp; Safety Operations Console" in ok_admin.get_data(as_text=True)


def test_end_to_end_scan_history_company_and_moderation(client, app_ctx):
    client.post(
        "/login",
        data={"email": "test.student@unit.local", "password": "UnitStudent#9876"},
    )

    # Submit scan via /analyze-job JSON API
    resp = client.post(
        "/analyze-job",
        json={
            "job_title": "Part Time Typing Associate",
            "company_name": "Phantom Staffing Co",
            "salary_text": "Rs. 30,000 per week",
            "recruiter_contact": "hr.phantom@gmail.com",
            "description_text": (
                "No interview required! Pay Rs. 2,000 refundable registration fee via UPI "
                "before joining to claim instant offer letter."
            ),
        },
    )
    assert resp.status_code == 201
    payload = resp.get_json()
    scan_id = payload["scan_id"]
    assert payload["result"]["risk_level"] == "High"

    # View result page and scan history
    res_page = client.get(f"/results/{scan_id}")
    assert res_page.status_code == 200
    assert "Part Time Typing Associate" in res_page.get_data(as_text=True)

    hist_page = client.get("/scan-history")
    assert hist_page.status_code == 200
    assert "Phantom Staffing Co" in hist_page.get_data(as_text=True)

    # Submit community report (goes to pending queue, NOT shown publicly yet)
    rep_resp = client.post(
        "/submit-report",
        data={
            "company_name": "Phantom Staffing Co",
            "job_title": "Part Time Typing Associate",
            "recruiter_contact": "scammer.personal@gmail.com",
            "incident_date": "2026-12-01",
            "description": "Requested Rs. 2,000 registration deposit via PhonePe before issuing offer.",
        },
        follow_redirects=True,
    )
    assert rep_resp.status_code == 200

    # Verify raw contact is NOT leaked on public /community-reports
    client.post("/logout")
    pub = client.get("/community-reports?format=json").get_json()
    for item in pub["approved_alerts"]:
        assert "scammer.personal@gmail.com" not in str(item)
        assert item["company_name"] != "Phantom Staffing Co"

    # Admin moderates & approves report + flags company
    client.post(
        "/login",
        data={"email": "test.admin@unit.local", "password": "UnitAdmin#9876"},
    )
    with app_ctx.app_context():
        pending_rep = CommunityReport.query.filter_by(company_name="Phantom Staffing Co").first()
        assert pending_rep is not None and pending_rep.status == "pending"
        rep_id = pending_rep.id

    mod = client.post(
        f"/admin/reports/{rep_id}/moderate",
        data={
            "action": "approve",
            "moderator_notes": "Verified fee demand evidence.",
            "flag_company_suspicious": "on",
        },
        follow_redirects=True,
    )
    assert mod.status_code == 200

    # Now approved alert shows publicly WITH masked contact and company flagged suspicious
    pub_after = client.get("/community-reports?format=json").get_json()
    matched = [a for a in pub_after["approved_alerts"] if a["company_name"] == "Phantom Staffing Co"]
    assert len(matched) == 1
    assert matched[0]["masked_contact"] == "sc***@gmail.com"

    comp_search = client.get("/company-search?q=Phantom&format=json").get_json()
    assert comp_search["companies"][0]["verification_status"] == "suspicious"


def test_image_upload_validation_rejects_non_image_and_accepts_png(client):
    # Disguised script payload pretending to be PNG must be rejected cleanly
    fake_png = (io.BytesIO(b"<script>alert('xss')</script>not_an_image"), "malicious.png")
    bad = client.post(
        "/analyze-image",
        data={"image": fake_png},
        content_type="multipart/form-data",
        headers={"X-Requested-With": "fetch"},
    )
    assert bad.status_code == 400

    # Valid Pillow PNG passes image upload validation and executes OCR pipeline cleanly
    img = Image.new("RGB", (760, 180), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text(
        (24, 60),
        "URGENT HIRING DATA ENTRY PAY RS 1500 FEE",
        fill=(0, 0, 0),
        font=ImageFont.load_default(size=28),
    )
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)

    good = client.post(
        "/analyze-image",
        data={"image": (buf, "job_flyer.png")},
        content_type="multipart/form-data",
        headers={"X-Requested-With": "fetch"},
    )
    assert good.status_code == 200
    body = good.get_json()
    assert body["image_filename"].endswith(".png")
    assert body["status"] == "success"
    assert "HIRING" in body["extracted_text"].upper()
    assert "1500" in body["extracted_text"]
    uploaded_probe = VERIJOB_ROOT / "uploads" / "scans" / body["image_filename"]
    if uploaded_probe.exists():
        uploaded_probe.unlink()


def test_csrf_protection_enforced_when_enabled():
    csrf_app = create_app(TestingConfig)
    csrf_app.config["WTF_CSRF_ENABLED"] = True
    with csrf_app.app_context():
        db.create_all()
        seed_initial_data()
    client = csrf_app.test_client()

    blocked = client.post(
        "/analyze-job",
        json={"job_title": "Test", "description_text": "Long enough description text."},
    )
    assert blocked.status_code == 403


def test_contact_masking():
    assert mask_sensitive_contact("recruiter99@gmail.com") == "re***@gmail.com"
    assert mask_sensitive_contact("+91-9876543210") == "***-***-3210"


def test_mysql_dialect_ddl_and_schema_tables(app_ctx, client):
    from sqlalchemy.dialects import mysql
    from sqlalchemy.schema import CreateTable

    expected_tables = {
        "users",
        "companies",
        "job_listings",
        "scan_results",
        "risk_indicators",
        "community_reports",
        "scan_history",
        "admin",
    }
    assert expected_tables.issubset(set(db.metadata.tables.keys()))

    dialect = mysql.dialect()
    for name in expected_tables:
        ddl_sql = str(CreateTable(db.metadata.tables[name]).compile(dialect=dialect))
        assert "BIGINT UNSIGNED" in ddl_sql

    fav = client.get("/favicon.ico")
    assert fav.status_code == 200


def test_postgresql_supabase_ddl_and_uri_normalization(app_ctx, monkeypatch):
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.schema import CreateTable
    from config import build_database_uri

    monkeypatch.setenv("DATABASE_URL", "postgres://postgres:secret@db.umjlirrvxfyjkvzxlgjd.supabase.co:5432/postgres")
    normalized = build_database_uri()
    assert normalized.startswith("postgresql+psycopg2://")
    assert "sslmode=require" in normalized

    pg_dialect = postgresql.dialect()
    for name in (
        "users",
        "companies",
        "job_listings",
        "scan_results",
        "risk_indicators",
        "community_reports",
        "scan_history",
        "admin",
    ):
        ddl_sql = str(CreateTable(db.metadata.tables[name]).compile(dialect=pg_dialect))
        assert f"CREATE TABLE {name}" in ddl_sql
        assert "BIGSERIAL" in ddl_sql or "BIGINT" in ddl_sql


def test_vercel_supabase_pooler_sanitization_and_entrypoint(app_ctx, client, monkeypatch):
    from sqlalchemy.pool import NullPool
    from config import build_database_uri, build_engine_options
    from utils.supabase_client import inspect_database_target
    import api.index as vercel_entry

    # Strips Vercel/Prisma unsupported query flags (?pgbouncer=true&supa=...) and keeps sslmode=require
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv(
        "POSTGRES_URL",
        "postgres://postgres.umjlirrvxfyjkvzxlgjd:pw@aws-0-eu-west-1.pooler.supabase.com:6543/postgres?pgbouncer=true&supa=base-pooler.x",
    )
    sanitized = build_database_uri()
    assert sanitized.startswith("postgresql+psycopg2://")
    assert "pgbouncer=" not in sanitized
    assert "supa=" not in sanitized
    assert "sslmode=require" in sanitized

    pooler_info = inspect_database_target(sanitized, is_serverless=True)
    assert pooler_info["backend"] == "supabase_postgres"
    assert pooler_info["pooler_mode"] == "transaction_pooler_6543"
    assert pooler_info["serverless_compatible"] is True

    direct_info = inspect_database_target(
        "postgresql+psycopg2://postgres:pw@db.umjlirrvxfyjkvzxlgjd.supabase.co:5432/postgres?sslmode=require",
        is_serverless=True,
    )
    assert direct_info["serverless_compatible"] is False
    assert "IPv6" in (direct_info["warning"] or "")

    opts = build_engine_options(sanitized, is_serverless=True)
    assert opts.get("poolclass") is NullPool

    health = client.get("/health").get_json()
    assert health["status"] == "ok"
    assert "runtime" in health and "pooler_mode" in health
    assert callable(vercel_entry.app)


def test_production_hardening_no_demo_credentials_or_reset_leak(client, app_ctx, monkeypatch):
    login_html = client.get("/login").get_data(as_text=True)
    for forbidden in ("Seeded Demo Credentials", "verijob.demo", "VeriJobDemo", "VeriJobAdmin"):
        assert forbidden not in login_html

    # Ensure /forgot-password never renders reset tokens in HTML when TESTING=False
    monkeypatch.delenv("VERIJOB_EXPOSE_DEV_RESET", raising=False)
    app_ctx.config["TESTING"] = False
    forgot_resp = client.post(
        "/forgot-password",
        data={"email": "test.student@unit.local"},
        follow_redirects=True,
    )
    app_ctx.config["TESTING"] = True
    forgot_html = forgot_resp.get_data(as_text=True)
    assert "/reset-password?token=" not in forgot_html

