"""User and Admin SQLAlchemy models."""

from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from werkzeug.security import check_password_hash, generate_password_hash

from . import db, pk_type


def utc_now() -> datetime:
    """Return current UTC timestamp compatible with SQLite and MySQL."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(db.Model):
    """Registered user account supporting students, job seekers, and admins."""

    __tablename__ = "users"

    id = db.Column(pk_type(), primary_key=True, autoincrement=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(
        db.Enum("student", "job_seeker", "admin", name="user_roles"),
        nullable=False,
        default="job_seeker",
        index=True,
    )
    organization_or_college = db.Column(db.String(160), nullable=True)
    is_active = db.Column(db.Boolean, nullable=False, default=True, index=True)
    reset_token_hash = db.Column(db.String(128), nullable=True)
    reset_token_expires_at = db.Column(db.DateTime, nullable=True)
    last_login_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )

    admin_profile = db.relationship(
        "AdminRecord",
        back_populates="user",
        uselist=False,
        cascade="all, delete-orphan",
    )
    job_listings = db.relationship("JobListing", back_populates="user", lazy="dynamic")
    scan_results = db.relationship("ScanResult", back_populates="user", lazy="dynamic")
    scan_history = db.relationship(
        "ScanHistory", back_populates="user", cascade="all, delete-orphan", lazy="dynamic"
    )
    reports = db.relationship(
        "CommunityReport",
        foreign_keys="CommunityReport.reporter_user_id",
        back_populates="reporter",
        lazy="dynamic",
    )

    def set_password(self, raw_password: str) -> None:
        """Hash and store a user password using Werkzeug PBKDF2/Scrypt."""
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        """Verify raw password against stored password hash."""
        if not self.password_hash:
            return False
        return check_password_hash(self.password_hash, raw_password)

    def issue_reset_token(self, ttl_minutes: int = 30) -> str:
        """Create a cryptographically random reset token and store its SHA-256 digest."""
        raw_token = secrets.token_urlsafe(24)
        self.reset_token_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        self.reset_token_expires_at = utc_now() + timedelta(minutes=ttl_minutes)
        return raw_token

    def verify_reset_token(self, raw_token: str) -> bool:
        """Validate a password reset token and verify expiry."""
        if not raw_token or not self.reset_token_hash or not self.reset_token_expires_at:
            return False
        if utc_now() > self.reset_token_expires_at:
            return False
        candidate_hash = hashlib.sha256(raw_token.encode("utf-8")).hexdigest()
        return secrets.compare_digest(candidate_hash, self.reset_token_hash)

    def clear_reset_token(self) -> None:
        """Invalidate used password reset token."""
        self.reset_token_hash = None
        self.reset_token_expires_at = None

    @property
    def is_admin(self) -> bool:
        """Return True if account holds active administrator privileges."""
        return self.role == "admin" and self.is_active

    def to_safe_dict(self) -> dict:
        """Serialize non-sensitive user fields for dashboards or admin APIs."""
        return {
            "id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "role": self.role,
            "organization_or_college": self.organization_or_college or "",
            "is_active": self.is_active,
            "last_login_at": self.last_login_at.isoformat() if self.last_login_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AdminRecord(db.Model):
    """Administrator metadata and trust-and-safety audit tracking."""

    __tablename__ = "admin"

    id = db.Column(pk_type(), primary_key=True, autoincrement=True)
    user_id = db.Column(
        pk_type(),
        db.ForeignKey("users.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
        unique=True,
    )
    admin_level = db.Column(
        db.Enum("moderator", "super_admin", name="admin_levels"),
        nullable=False,
        default="moderator",
    )
    department = db.Column(db.String(120), nullable=False, default="Trust & Safety")
    last_action = db.Column(db.String(255), nullable=True)
    last_action_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    user = db.relationship("User", back_populates="admin_profile")
