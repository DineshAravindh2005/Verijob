"""Community Fraud Report SQLAlchemy model with privacy masking."""

from __future__ import annotations

import re

from . import db, pk_type
from .user import utc_now


def mask_sensitive_contact(contact: str | None) -> str:
    """Redact personal email addresses or phone numbers before public display."""
    if not contact:
        return "Not publicly shown"
    value = contact.strip()
    if "@" in value:
        local, _, domain = value.partition("@")
        prefix = local[:2] if len(local) >= 2 else local[:1]
        return f"{prefix}***@{domain}"
    digits = re.sub(r"\D", "", value)
    if len(digits) >= 6:
        return f"***-***-{digits[-4:]}"
    if len(value) > 4:
        return f"{value[:2]}***{value[-1:]}"
    return "[Redacted for privacy]"


class CommunityReport(db.Model):
    """Moderated community scam reports linked optionally to companies & scans."""

    __tablename__ = "community_reports"

    id = db.Column(pk_type(), primary_key=True, autoincrement=True)
    reporter_user_id = db.Column(
        pk_type(),
        db.ForeignKey("users.id", ondelete="SET NULL", onupdate="CASCADE"),
        nullable=True,
        index=True,
    )
    company_id = db.Column(
        pk_type(),
        db.ForeignKey("companies.id", ondelete="SET NULL", onupdate="CASCADE"),
        nullable=True,
        index=True,
    )
    scan_result_id = db.Column(
        pk_type(),
        db.ForeignKey("scan_results.id", ondelete="SET NULL", onupdate="CASCADE"),
        nullable=True,
    )
    company_name = db.Column(db.String(180), nullable=False)
    job_title = db.Column(db.String(200), nullable=False)
    recruiter_contact = db.Column(db.String(200), nullable=True)
    job_url = db.Column(db.String(500), nullable=True)
    description = db.Column(db.Text, nullable=False)
    evidence_image = db.Column(db.String(255), nullable=True)
    incident_date = db.Column(db.Date, nullable=False)
    status = db.Column(
        db.Enum("pending", "approved", "rejected", name="report_statuses"),
        nullable=False,
        default="pending",
        index=True,
    )
    moderator_id = db.Column(
        pk_type(),
        db.ForeignKey("users.id", ondelete="SET NULL", onupdate="CASCADE"),
        nullable=True,
    )
    moderator_notes = db.Column(db.Text, nullable=True)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    is_demo = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now, index=True)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )

    reporter = db.relationship(
        "User", foreign_keys=[reporter_user_id], back_populates="reports"
    )
    moderator = db.relationship("User", foreign_keys=[moderator_id])
    company = db.relationship("Company", back_populates="community_reports")

    def to_public_dict(self) -> dict:
        """Public representation masking PII & recruiter contact details."""
        return {
            "id": self.id,
            "company_name": self.company_name,
            "job_title": self.job_title,
            "masked_contact": mask_sensitive_contact(self.recruiter_contact),
            "job_url": self.job_url or "",
            "description": self.description,
            "incident_date": self.incident_date.isoformat() if self.incident_date else "",
            "status": self.status,
            "is_demo": self.is_demo,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def to_admin_dict(self) -> dict:
        """Detailed representation reserved exclusively for verified moderators."""
        data = self.to_public_dict()
        data.update(
            {
                "recruiter_contact": self.recruiter_contact or "",
                "evidence_image": self.evidence_image or "",
                "moderator_notes": self.moderator_notes or "",
                "reviewed_at": self.reviewed_at.isoformat() if self.reviewed_at else None,
                "reporter_id": self.reporter_user_id,
            }
        )
        return data
