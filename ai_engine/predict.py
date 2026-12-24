"""Model inference module with transparent ML + honest baseline fallback."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import joblib

from .preprocess import compose_feature_text

DEFAULT_MODEL_PATH = Path(__file__).resolve().parent / "artifacts" / "fraud_model.joblib"

_MODEL_LOCK = threading.Lock()
_CACHED_MODEL: Any = None
_CACHED_PATH: Path | None = None

BASELINE_KEYWORDS = (
    ("registration fee", 0.28),
    ("security deposit", 0.30),
    ("refundable deposit", 0.26),
    ("training fee", 0.25),
    ("kit fee", 0.22),
    ("no interview", 0.24),
    ("spot offer", 0.20),
    ("100% job guarantee", 0.24),
    ("aadhaar", 0.18),
    ("pan card", 0.16),
    ("bank account", 0.15),
    ("otp", 0.22),
    ("whatsapp", 0.10),
    ("telegram", 0.14),
    ("upi", 0.18),
    ("gpay", 0.18),
    ("phonepe", 0.18),
)


def clear_model_cache() -> None:
    """Reset cached pipeline (useful after retraining or during tests)."""
    global _CACHED_MODEL, _CACHED_PATH
    with _MODEL_LOCK:
        _CACHED_MODEL = None
        _CACHED_PATH = None


def load_trained_model(model_path: Path = DEFAULT_MODEL_PATH) -> Any:
    """Load persisted scikit-learn pipeline safely; return None if unavailable."""
    global _CACHED_MODEL, _CACHED_PATH
    with _MODEL_LOCK:
        if _CACHED_MODEL is not None and _CACHED_PATH == model_path:
            return _CACHED_MODEL
        if not model_path.exists():
            return None
        try:
            _CACHED_MODEL = joblib.load(model_path)
            _CACHED_PATH = model_path
            return _CACHED_MODEL
        except Exception:
            _CACHED_MODEL = None
            return None


def predict_fraud_probability(
    job_title: str = "",
    company_name: str = "",
    salary_text: str = "",
    recruiter_contact: str = "",
    description_text: str = "",
    source_url: str = "",
    model_path: Path = DEFAULT_MODEL_PATH,
) -> dict:
    """Predict fraud probability via trained TF-IDF model or honest baseline fallback."""
    feature_text = compose_feature_text(
        job_title=job_title,
        company_name=company_name,
        salary_text=salary_text,
        recruiter_contact=recruiter_contact,
        description_text=description_text,
        source_url=source_url,
    )

    pipeline = load_trained_model(model_path)
    if pipeline is not None:
        try:
            prob = float(pipeline.predict_proba([feature_text])[0][1])
            vec = pipeline.named_steps.get("tfidf")
            clf = pipeline.named_steps.get("clf")
            contributing_terms: list[str] = []
            if vec is not None and clf is not None:
                matrix = vec.transform([feature_text])
                names = vec.get_feature_names_out()
                coefs = clf.coef_[0]
                contributions = []
                for idx in matrix.nonzero()[1]:
                    score = float(matrix[0, idx] * coefs[idx])
                    if score > 0.02:
                        contributions.append((score, str(names[idx])))
                contributions.sort(reverse=True)
                contributing_terms = [term for _, term in contributions[:8]]
            return {
                "probability": max(0.0, min(1.0, prob)),
                "model_mode": "ml_tfidf_logreg",
                "model_label": "Trained TF-IDF + Logistic Regression Classifier",
                "contributing_terms": contributing_terms,
            }
        except Exception:
            pass

    # Honest heuristic baseline fallback when trained artifact is missing
    lowered = f"{job_title} {company_name} {salary_text} {recruiter_contact} {description_text}".lower()
    baseline_score = 0.08
    hits: list[str] = []
    for phrase, weight in BASELINE_KEYWORDS:
        if phrase in lowered:
            baseline_score += weight
            hits.append(phrase)
    return {
        "probability": max(0.0, min(0.96, baseline_score)),
        "model_mode": "rule_baseline_fallback",
        "model_label": "Baseline Heuristic Fallback (Trained ML artifact not found)",
        "contributing_terms": hits[:8],
    }
