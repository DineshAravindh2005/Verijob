"""NLP preprocessing and structured text feature helpers."""

from __future__ import annotations

import re

URL_RE = re.compile(r"https?://[^\s<>'\"()]+", re.IGNORECASE)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d[\d\s\-()]{7,16}\d)")


def normalize_whitespace(text: str | None) -> str:
    """Collapse excessive spaces and newlines consistently."""
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


def clean_for_ml(text: str | None) -> str:
    """Normalize text for TF-IDF vectorization while retaining fraud signals."""
    if not text:
        return ""
    value = text.lower()
    value = value.replace("₹", " inr ").replace("$", " usd ")
    value = re.sub(r"\brs\.?\s*", " inr ", value)
    value = re.sub(r"https?://([^\s/]+)[^\s]*", r" url_host_\1 ", value)
    value = re.sub(r"@[A-Za-z0-9_]+", " handle_mention ", value)
    value = re.sub(r"[^a-z0-9._\s]", " ", value)
    return normalize_whitespace(value)


def compose_feature_text(
    job_title: str = "",
    company_name: str = "",
    salary_text: str = "",
    recruiter_contact: str = "",
    description_text: str = "",
    source_url: str = "",
) -> str:
    """Combine job fields into a single normalized ML input document."""
    sections = [
        f"title {clean_for_ml(job_title)}",
        f"company {clean_for_ml(company_name or 'unspecified')}",
        f"salary {clean_for_ml(salary_text or 'unspecified')}",
        f"contact {clean_for_ml(recruiter_contact or 'unspecified')}",
        f"url {clean_for_ml(source_url)}",
        f"description {clean_for_ml(description_text)}",
    ]
    return " ".join(sections)


def extract_emails(text: str | None) -> list[str]:
    """Return unique lowercase email addresses found in text."""
    if not text:
        return []
    return sorted({m.lower() for m in EMAIL_RE.findall(text)})


def extract_urls(text: str | None) -> list[str]:
    """Return HTTP/HTTPS URLs embedded inside text."""
    if not text:
        return []
    return list(dict.fromkeys(URL_RE.findall(text)))


def uppercase_ratio(text: str | None) -> float:
    """Compute share of alphabetic characters written in ALL CAPS."""
    if not text:
        return 0.0
    letters = [ch for ch in text if ch.isalpha()]
    if len(letters) < 15:
        return 0.0
    upper_count = sum(1 for ch in letters if ch.isupper())
    return upper_count / len(letters)
