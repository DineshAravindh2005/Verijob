"""Company Intelligence SQLAlchemy model."""

from __future__ import annotations

import re

from . import db, pk_type
from .user import utc_now


def normalize_company_name(name: str | None) -> str:
    """Normalize company name for deduplication and reliable matching."""
    if not name:
        return ""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", name.lower()).strip()
    cleaned = re.sub(
        r"\b(pvt|private|ltd|limited|llc|inc|corp|corporation|llp)\b", "", cleaned
    )
    return re.sub(r"\s+", " ", cleaned).strip()


class Company(db.Model):
    """Employer profile and evidence-backed verification status."""

    __tablename__ = "companies"

    id = db.Column(pk_type(), primary_key=True, autoincrement=True)
    name = db.Column(db.String(180), nullable=False, index=True)
    normalized_name = db.Column(db.String(180), nullable=False, unique=True)
    official_website = db.Column(db.String(255), nullable=True)
    official_domain = db.Column(db.String(150), nullable=True, index=True)
    hr_contact_email = db.Column(db.String(180), nullable=True)
    industry = db.Column(db.String(120), nullable=True)
    headquarters = db.Column(db.String(150), nullable=True)
    verification_status = db.Column(
        db.Enum(
            "verified",
            "unverified",
            "suspicious",
            "insufficient_info",
            name="company_verification_statuses",
        ),
        nullable=False,
        default="insufficient_info",
        index=True,
    )
    verification_evidence = db.Column(db.Text, nullable=True)
    is_demo = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )

    job_listings = db.relationship("JobListing", back_populates="company", lazy="dynamic")
    scan_results = db.relationship("ScanResult", back_populates="company", lazy="dynamic")
    community_reports = db.relationship(
        "CommunityReport", back_populates="company", lazy="dynamic"
    )

    STATUS_LABELS = {
        "verified": "Verified Information",
        "unverified": "Unverified Information",
        "suspicious": "Suspicious Indicators Detected",
        "insufficient_info": "Insufficient Information",
    }

    @property
    def status_label(self) -> str:
        """Human-readable label strictly differentiating verification tiers."""
        return self.STATUS_LABELS.get(self.verification_status, "Insufficient Information")

    def to_dict(self) -> dict:
        """Serialize company metadata for JSON APIs."""
        return {
            "id": self.id,
            "name": self.name,
            "official_website": self.official_website,
            "official_domain": self.official_domain,
            "hr_contact_email": self.hr_contact_email,
            "industry": self.industry,
            "headquarters": self.headquarters,
            "verification_status": self.verification_status,
            "status_label": self.status_label,
            "verification_evidence": self.verification_evidence or (
                "No independent verification records available yet."
            ),
            "is_demo": self.is_demo,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }
