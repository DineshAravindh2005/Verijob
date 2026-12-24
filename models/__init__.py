"""SQLAlchemy database instance and model exports for VERIJOB AI."""

from __future__ import annotations

from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.dialects import mysql

db = SQLAlchemy()


def pk_type():
    """Return BIGINT UNSIGNED on MySQL (matching database.sql) and Integer on SQLite."""
    return (
        db.BigInteger()
        .with_variant(mysql.BIGINT(unsigned=True), "mysql")
        .with_variant(db.Integer, "sqlite")
    )


from .user import AdminRecord, User  # noqa: E402, F401
from .company import Company, normalize_company_name  # noqa: E402, F401
from .job import JobListing, RiskIndicator, ScanHistory, ScanResult  # noqa: E402, F401
from .report import CommunityReport  # noqa: E402, F401

__all__ = [
    "db",
    "pk_type",
    "User",
    "AdminRecord",
    "Company",
    "normalize_company_name",
    "JobListing",
    "ScanResult",
    "RiskIndicator",
    "ScanHistory",
    "CommunityReport",
]
