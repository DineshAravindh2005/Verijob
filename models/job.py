"""Job listings, scan results, risk indicators, and scan history models."""

from __future__ import annotations

from . import db, pk_type
from .user import utc_now


class JobListing(db.Model):
    """Submitted job advertisement record across text, image, or URL modes."""

    __tablename__ = "job_listings"

    id = db.Column(pk_type(), primary_key=True, autoincrement=True)
    user_id = db.Column(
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
    input_mode = db.Column(
        db.Enum("text", "image", "url", name="input_modes"),
        nullable=False,
        default="text",
        index=True,
    )
    job_title = db.Column(db.String(200), nullable=False)
    company_name_input = db.Column(db.String(180), nullable=True)
    salary_text = db.Column(db.String(150), nullable=True)
    recruiter_contact = db.Column(db.String(200), nullable=True)
    source_url = db.Column(db.String(500), nullable=True)
    image_filename = db.Column(db.String(255), nullable=True)
    extracted_text = db.Column(db.Text, nullable=True)
    description_text = db.Column(db.Text, nullable=False)
    is_demo = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now, index=True)
    updated_at = db.Column(
        db.DateTime, nullable=False, default=utc_now, onupdate=utc_now
    )

    user = db.relationship("User", back_populates="job_listings")
    company = db.relationship("Company", back_populates="job_listings")
    scan_result = db.relationship(
        "ScanResult",
        back_populates="job_listing",
        uselist=False,
        cascade="all, delete-orphan",
    )


class ScanResult(db.Model):
    """AI & heuristic fraud assessment output for a scanned job listing."""

    __tablename__ = "scan_results"

    id = db.Column(pk_type(), primary_key=True, autoincrement=True)
    job_listing_id = db.Column(
        pk_type(),
        db.ForeignKey("job_listings.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
        unique=True,
    )
    user_id = db.Column(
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
    overall_risk_score = db.Column(db.Integer, nullable=False, index=True)
    risk_level = db.Column(
        db.Enum("Low", "Medium", "High", name="risk_levels"),
        nullable=False,
        index=True,
    )
    ai_prediction = db.Column(db.String(80), nullable=False)
    ml_probability = db.Column(db.Float, nullable=False, default=0.0)
    model_mode = db.Column(db.String(64), nullable=False, default="ml_tfidf_logreg")
    company_finding_status = db.Column(
        db.String(40), nullable=False, default="insufficient_info"
    )
    summary_explanation = db.Column(db.Text, nullable=False)
    recommended_actions_json = db.Column(db.JSON, nullable=False, default=list)
    url_analysis_json = db.Column(db.JSON, nullable=True)
    ocr_confidence = db.Column(db.Float, nullable=True)
    is_demo = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now, index=True)

    job_listing = db.relationship("JobListing", back_populates="scan_result")
    user = db.relationship("User", back_populates="scan_results")
    company = db.relationship("Company", back_populates="scan_results")
    indicators = db.relationship(
        "RiskIndicator",
        back_populates="scan_result",
        cascade="all, delete-orphan",
        order_by="RiskIndicator.weight.desc()",
    )
    history_entries = db.relationship(
        "ScanHistory", back_populates="scan_result", cascade="all, delete-orphan"
    )

    def to_dict(self) -> dict:
        """Return full serializable payload for API consumers."""
        return {
            "id": self.id,
            "job_listing_id": self.job_listing_id,
            "job_title": self.job_listing.job_title if self.job_listing else "",
            "company_name": (
                self.company.name
                if self.company
                else (self.job_listing.company_name_input if self.job_listing else "")
            ),
            "input_mode": self.job_listing.input_mode if self.job_listing else "text",
            "overall_risk_score": self.overall_risk_score,
            "risk_level": self.risk_level,
            "ai_prediction": self.ai_prediction,
            "ml_probability": round(float(self.ml_probability or 0.0), 4),
            "model_mode": self.model_mode,
            "company_finding_status": self.company_finding_status,
            "summary_explanation": self.summary_explanation,
            "recommended_actions": self.recommended_actions_json or [],
            "url_analysis": self.url_analysis_json,
            "ocr_confidence": self.ocr_confidence,
            "indicators": [ind.to_dict() for ind in self.indicators],
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class RiskIndicator(db.Model):
    """Granular explainable signal triggered during a job scan."""

    __tablename__ = "risk_indicators"

    id = db.Column(pk_type(), primary_key=True, autoincrement=True)
    scan_result_id = db.Column(
        pk_type(),
        db.ForeignKey("scan_results.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
        index=True,
    )
    indicator_code = db.Column(db.String(80), nullable=False, index=True)
    category = db.Column(db.String(80), nullable=False)
    severity = db.Column(
        db.Enum("low", "medium", "high", "critical", name="indicator_severities"),
        nullable=False,
        index=True,
    )
    weight = db.Column(db.Integer, nullable=False, default=0)
    matched_phrase = db.Column(db.String(255), nullable=True)
    explanation = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)

    scan_result = db.relationship("ScanResult", back_populates="indicators")

    def to_dict(self) -> dict:
        """Serialize individual indicator warning."""
        return {
            "id": self.id,
            "indicator_code": self.indicator_code,
            "category": self.category,
            "severity": self.severity,
            "weight": self.weight,
            "matched_phrase": self.matched_phrase,
            "explanation": self.explanation,
        }


class ScanHistory(db.Model):
    """Per-user audit log of performed job verifications."""

    __tablename__ = "scan_history"

    id = db.Column(pk_type(), primary_key=True, autoincrement=True)
    user_id = db.Column(
        pk_type(),
        db.ForeignKey("users.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=True,
        index=True,
    )
    scan_result_id = db.Column(
        pk_type(),
        db.ForeignKey("scan_results.id", ondelete="CASCADE", onupdate="CASCADE"),
        nullable=False,
        index=True,
    )
    job_title = db.Column(db.String(200), nullable=False)
    company_name = db.Column(db.String(180), nullable=True)
    input_mode = db.Column(
        db.Enum("text", "image", "url", name="history_input_modes"),
        nullable=False,
        default="text",
    )
    risk_score = db.Column(db.Integer, nullable=False)
    risk_level = db.Column(
        db.Enum("Low", "Medium", "High", name="history_risk_levels"),
        nullable=False,
    )
    viewed_at = db.Column(db.DateTime, nullable=False, default=utc_now, index=True)

    user = db.relationship("User", back_populates="scan_history")
    scan_result = db.relationship("ScanResult", back_populates="history_entries")
