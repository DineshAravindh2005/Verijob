"""Explainable multi-signal risk scoring and fraud analysis orchestrator."""

from __future__ import annotations

import re
from typing import Iterable

from .predict import predict_fraud_probability
from .preprocess import extract_emails, extract_urls, normalize_whitespace, uppercase_ratio
from .url_analyzer import FREE_WEBMAIL_DOMAINS, SHORTENER_DOMAINS, analyze_url_structure


PATTERN_RULES = [
    {
        "code": "registration_fee",
        "category": "Payment & Fee Requests",
        "severity": "critical",
        "weight": 28,
        "patterns": [
            r"\bregistration\s+(?:fee|fees|charge|charges|amount)\b",
            r"\bprocessing\s+(?:fee|fees|charge|charges)\b",
            r"\bapplication\s+(?:fee|fees|charges?)\b",
            r"\bportal\s+(?:fee|activation\s+charge|registration)\b",
            r"\bpay\s+(?:rs\.?|inr|₹|\$)?\s*\d+\s*(?:to\s+apply|before\s+joining|for\s+slot)\b",
        ],
        "explanation": "Legitimate employers never ask candidates to pay registration, application, or processing fees.",
    },
    {
        "code": "security_deposit",
        "category": "Payment & Fee Requests",
        "severity": "critical",
        "weight": 30,
        "patterns": [
            r"\b(?:refundable\s+)?security\s+deposit\b",
            r"\bcaution\s+deposit\b",
            r"\blaptop\s+(?:security\s+)?deposit\b",
            r"\bguarantee\s+deposit\b",
        ],
        "explanation": "Requests for refundable security or equipment deposits prior to employment are a hallmark recruitment scam.",
    },
    {
        "code": "upfront_payment",
        "category": "Payment & Fee Requests",
        "severity": "critical",
        "weight": 26,
        "patterns": [
            r"\b(?:training|kit|uniform|id\s*card|verification|agreement|stamp\s*duty)\s+(?:fee|fees|charge|charges)\b",
            r"\b(?:upi|gpay|google\s*pay|phonepe|paytm|bank\s*transfer)\s+(?:fee|deposit|advance|₹|rs|inr|\d{3,})\b",
            r"\bpay(?:ment)?\s+(?:via|through)\s+(?:upi|gpay|phonepe|paytm|crypto)\b",
            r"\btransfer\s+(?:rs\.?|inr|₹|\$)\s*\d+\b",
        ],
        "explanation": "Demanding training kits, ID card fees, or UPI transfers prior to onboarding indicates financial exploitation risk.",
    },
    {
        "code": "unrealistic_salary",
        "category": "Unrealistic Compensation",
        "severity": "high",
        "weight": 18,
        "patterns": [
            r"(?:₹|rs\.?|inr)\s*(?:[2-9]\d{4,}|1\d{5,})\s*(?:/|\bper\b)?\s*(?:week|weekly|day|daily)\b",
            r"\$\s*(?:[3-9]\d{2,}|\d{4,})\s*(?:/|\bper\b)?\s*(?:day|daily|week|weekly)\b",
            r"\b(?:earn|income|payout)\s+(?:rs\.?|inr|₹|\$)?\s*[\d,]+\s*(?:daily|per\s+day|hourly)\s+(?:no\s+experience|from\s+mobile)\b",
            r"\bpassive\s+(?:weekly|daily)\s+income\b",
        ],
        "explanation": "Advertised pay is disproportionately high for low-skill or minimal-hour tasks, commonly used to lure victims.",
    },
    {
        "code": "guaranteed_selection",
        "category": "Hiring Process Red Flags",
        "severity": "high",
        "weight": 18,
        "patterns": [
            r"\b100%\s*(?:job\s+)?guarantee(?:d)?\b",
            r"\bno\s+interview(?:\s+required)?\b",
            r"\bzero\s+interview\b",
            r"\bdirect\s+joining\b",
            r"\bspot\s+offer\s+letter\b",
            r"\binstant\s+(?:hiring|selection|offer)\s+(?:today|now)\b",
        ],
        "explanation": "Genuine organizations evaluate candidates via interviews or skill checks rather than guaranteeing instant job offers.",
    },
    {
        "code": "sensitive_pii_request",
        "category": "Identity & Financial Harvesting",
        "severity": "critical",
        "weight": 26,
        "patterns": [
            r"\bsend\s+(?:your\s+)?(?:scanned\s+)?(?:aadhaar|pan\s+card|bank\s+account|ifsc|passport)\b",
            r"\b(?:aadhaar|pan\s+card|bank\s+account|cvv|otp|debit\s+card|credit\s+card)\b.*?\b(?:whatsapp|telegram|before\s+interview|immediately|verification)\b",
            r"\b(?:share|send|submit)\s+.*\b(?:otp|cvv|upi\s+pin|bank\s+pin|kyc)\b",
        ],
        "explanation": "Requesting sensitive government IDs, bank account numbers, OTPs, or card details before a verified offer risks identity theft.",
    },
    {
        "code": "inconsistent_requirements",
        "category": "Inconsistent Requirements",
        "severity": "medium",
        "weight": 14,
        "patterns": [
            r"\b(?:10th\s+pass|12th\s+pass|no\s+skills\s+needed)\b.*?\b(?:senior|manager|architect|executive|lpa)\b",
            r"\b(?:0\s+years?\s+experience|freshers?)\b.*?\b(?:₹\s*5,000\s+daily|\$\s*500\s*/?\s*day|1[2-9]\s+lpa)\b",
            r"\bwork\s+1\s+hour\s+from\s+(?:phone|mobile)\b.*?\b(?:executive|coordinator|analyst)\b",
        ],
        "explanation": "Claimed seniority, qualifications, and compensation conflict with realistic job market standards.",
    },
]

ANTI_SCAM_REASSURANCE_RE = re.compile(
    r"\b(?:"
    r"(?:never|do\s+not|don't)\s+charge(?:s)?\s+(?:candidates\s+|applicants\s+|anyone\s+)?(?:any\s+)?(?:[a-z]+\s+){0,2}(?:fees?|deposits?|charges?)(?:\s+(?:or|and)\s+(?:[a-z]+\s+){0,2}(?:fees?|deposits?|charges?))?"
    r"|(?:zero|no)\s+(?:registration|application|processing|security|refundable|training|kit|upfront)\s+(?:fees?|deposits?|charges?)(?:\s+(?:or|and)\s+(?:[a-z]+\s+){0,2}(?:fees?|deposits?|charges?))?"
    r")\b",
    re.IGNORECASE,
)


def _categorize_risk(score: int) -> tuple[str, str]:
    """Map numeric risk score strictly to prompt thresholds."""
    if score <= 30:
        return "Low", "Likely Legitimate (Lower Detected Risk)"
    if score <= 60:
        return "Medium", "Uncertain / Suspicious Indicators (Moderate Risk)"
    return "High", "Potential Recruitment Fraud (Higher Detected Risk)"


def analyze_job_submission(
    *,
    job_title: str,
    company_name: str = "",
    salary_text: str = "",
    recruiter_contact: str = "",
    description_text: str = "",
    source_url: str = "",
    company_record: dict | None = None,
    url_inspection: dict | None = None,
    approved_report_count: int = 0,
    model_path=None,
) -> dict:
    """Run integrated ML + 12-indicator heuristic + domain/company verification scoring."""
    combined_raw = "\n".join(
        part
        for part in [job_title, company_name, salary_text, recruiter_contact, source_url, description_text]
        if part
    )
    normalized_desc = normalize_whitespace(description_text)

    # 1. Machine Learning Prediction
    predict_kwargs = {
        "job_title": job_title,
        "company_name": company_name,
        "salary_text": salary_text,
        "recruiter_contact": recruiter_contact,
        "description_text": description_text,
        "source_url": source_url,
    }
    if model_path is not None:
        predict_kwargs["model_path"] = model_path
    ml_output = predict_fraud_probability(**predict_kwargs)
    ml_prob = float(ml_output["probability"])

    indicators: list[dict] = []
    seen_codes: set[str] = set()

    def add_indicator(item: dict) -> None:
        if item["code"] not in seen_codes:
            seen_codes.add(item["code"])
            indicators.append(item)

    # Check if the posting explicitly reassures zero fees (don't falsely penalize "we never charge a registration fee")
    reassurance_text = ANTI_SCAM_REASSURANCE_RE.sub(" ", combined_raw)

    # 2. Pattern-based NLP indicators (fees, deposits, unrealistic salary, guarantee, PII, consistency)
    for rule in PATTERN_RULES:
        target_text = (
            reassurance_text
            if rule["code"] in {"registration_fee", "security_deposit", "upfront_payment"}
            else combined_raw
        )
        for regex in rule["patterns"]:
            match = re.search(regex, target_text, re.IGNORECASE)
            if match:
                snippet = normalize_whitespace(match.group(0))[:140]
                add_indicator(
                    {
                        "code": rule["code"],
                        "category": rule["category"],
                        "severity": rule["severity"],
                        "weight": rule["weight"],
                        "matched_phrase": snippet,
                        "explanation": rule["explanation"],
                    }
                )
                break

    # 3. Missing company information check
    clean_company = (company_name or "").strip().lower()
    if not clean_company or clean_company in {"confidential", "confidential hiring", "n/a", "unknown", "private", "mnc company"}:
        add_indicator(
            {
                "code": "missing_company_info",
                "category": "Company Verification",
                "severity": "medium",
                "weight": 12,
                "matched_phrase": company_name or "Company name omitted",
                "explanation": "Legitimate openings disclose an identifiable employer or registered staffing firm.",
            }
        )

    # 4. Recruiter contact checks (free webmail & messaging-only contacts)
    contact_combined = f"{recruiter_contact} {description_text}"
    emails = extract_emails(contact_combined)
    lowered_contact = contact_combined.lower()

    if any(
        re.search(pat, lowered_contact)
        for pat in (r"\bwhatsapp\b", r"\btelegram\b", r"\bt\.me/", r"message\s+only\s+on")
    ):
        add_indicator(
            {
                "code": "messaging_app_recruiter",
                "category": "Recruiter Contact Checks",
                "severity": "medium",
                "weight": 14,
                "matched_phrase": "WhatsApp / Telegram contact",
                "explanation": "Recruiting exclusively over informal chat apps (WhatsApp/Telegram) limits accountability.",
            }
        )

    if emails:
        free_hits = [e for e in emails if e.split("@")[-1] in FREE_WEBMAIL_DOMAINS]
        if free_hits:
            add_indicator(
                {
                    "code": "free_webmail_recruiter",
                    "category": "Recruiter Contact Checks",
                    "severity": "medium",
                    "weight": 14,
                    "matched_phrase": free_hits[0],
                    "explanation": f"Recruiter uses a personal webmail account ({free_hits[0]}) rather than a verified corporate domain.",
                }
            )
    elif not recruiter_contact.strip():
        add_indicator(
            {
                "code": "missing_recruiter_contact",
                "category": "Recruiter Contact Checks",
                "severity": "low",
                "weight": 6,
                "matched_phrase": "No official contact email",
                "explanation": "No traceable official recruiter email or application channel was provided.",
            }
        )

    # 5. Writing quality & pressure tactics check
    caps_share = uppercase_ratio(description_text)
    excl_count = description_text.count("!")
    if caps_share > 0.28 or excl_count >= 4 or "hurry" in description_text.lower():
        add_indicator(
            {
                "code": "poor_writing_quality",
                "category": "Linguistic Quality & Pressure",
                "severity": "medium",
                "weight": 10,
                "matched_phrase": f"Urgency / Formatting ({excl_count} '!', {int(caps_share * 100)}% caps)",
                "explanation": "Excessive capitalization, exclamation marks, or artificial urgency suggests social engineering.",
            }
        )
    elif len(normalized_desc) < 60:
        add_indicator(
            {
                "code": "sparse_job_description",
                "category": "Linguistic Quality & Pressure",
                "severity": "low",
                "weight": 8,
                "matched_phrase": f"Brief text ({len(normalized_desc)} chars)",
                "explanation": "Job description lacks concrete responsibilities, technical skills, or interview stages.",
            }
        )

    # 6. External links & URL verification
    embedded_urls = extract_urls(combined_raw)
    all_urls: list[str] = []
    if source_url:
        all_urls.append(source_url.strip())
    for u in embedded_urls:
        if u not in all_urls:
            all_urls.append(u)

    company_domain = (company_record or {}).get("official_domain") or ""
    for candidate_url in all_urls[:3]:
        struct = analyze_url_structure(
            candidate_url, recruiter_contact=recruiter_contact, company_domain=company_domain
        )
        for flag in struct.get("flags", []):
            add_indicator(flag)

    if url_inspection and url_inspection.get("fetch_status") in {
        "blocked_unsafe_or_invalid",
        "blocked_redirect",
    }:
        add_indicator(
            {
                "code": "unsafe_url_target",
                "category": "Suspicious External Links",
                "severity": "high",
                "weight": 20,
                "matched_phrase": url_inspection.get("url", "")[:120],
                "explanation": url_inspection.get("fetch_message", "URL target failed safety validation."),
            }
        )

    # 7. Company Intelligence Verification Cross-check (never fabricated!)
    company_status = "insufficient_info"
    if company_record:
        company_status = company_record.get("verification_status", "insufficient_info")
        if company_status == "suspicious":
            add_indicator(
                {
                    "code": "company_flagged_suspicious",
                    "category": "Company Intelligence",
                    "severity": "high",
                    "weight": 20,
                    "matched_phrase": company_record.get("name", company_name),
                    "explanation": "Database records show prior approved fraud reports or domain red flags linked to this entity.",
                }
            )
        elif company_status == "unverified":
            add_indicator(
                {
                    "code": "company_unverified",
                    "category": "Company Intelligence",
                    "severity": "low",
                    "weight": 6,
                    "matched_phrase": company_record.get("name", company_name),
                    "explanation": "Company entity has not yet been independently verified in the VERIJOB AI directory.",
                }
            )
    elif clean_company:
        add_indicator(
            {
                "code": "company_not_in_registry",
                "category": "Company Intelligence",
                "severity": "low",
                "weight": 5,
                "matched_phrase": company_name.strip(),
                "explanation": "Insufficient information: this organization is not yet verified in the local VERIJOB AI directory.",
            }
        )

    if approved_report_count > 0:
        add_indicator(
            {
                "code": "approved_community_reports",
                "category": "Community Intelligence",
                "severity": "high",
                "weight": min(24, 12 + approved_report_count * 4),
                "matched_phrase": f"{approved_report_count} approved report(s)",
                "explanation": "Multiple users submitted moderator-approved scam reports referencing this company name.",
            }
        )

    # 8. Combine ML Probability + Weighted Risk Signals carefully
    indicator_weight_sum = sum(ind["weight"] for ind in indicators)
    ml_component = ml_prob * 48.0
    rule_component = min(65.0, indicator_weight_sum * 0.72)

    raw_score = ml_component + rule_component

    # Trust dampening ONLY when zero severe payment/PII/URL red flags triggered AND corporate verification exists
    critical_codes = {"registration_fee", "security_deposit", "upfront_payment", "sensitive_pii_request"}
    has_critical_trap = any(ind["code"] in critical_codes for ind in indicators)

    if company_status == "verified" and not has_critical_trap and ml_prob < 0.45:
        if emails and company_domain and all(e.endswith("@" + company_domain) for e in emails):
            raw_score -= 10.0

    # Security floor: upfront fee / deposit / OTP request must NEVER score Low
    if has_critical_trap:
        raw_score = max(raw_score, 66.0)
    elif len([i for i in indicators if i["severity"] in {"high", "critical"}]) >= 2:
        raw_score = max(raw_score, 55.0)

    overall_score = int(max(3, min(99, round(raw_score))))
    risk_level, ai_prediction = _categorize_risk(overall_score)

    # Build human-readable summary & safety actions
    if risk_level == "High":
        summary = (
            f"Automated AI and heuristic screening assigned a higher risk estimate ({overall_score}/100) "
            f"based on {len(indicators)} detected warning signals. Verify independently before sharing any money or documents."
        )
    elif risk_level == "Medium":
        summary = (
            f"Screening detected moderate risk indicators ({overall_score}/100) across recruiter details, phrasing, "
            "or unverified company links. Conduct independent corporate verification before proceeding."
        )
    else:
        summary = (
            f"Lower risk signals detected ({overall_score}/100). Standard hiring structure appears consistent, "
            "though this estimate does not guarantee authenticity—always apply through official channels."
        )

    actions: list[str] = []
    if has_critical_trap:
        actions.append("Do NOT pay any registration fee, security deposit, training kit charge, or UPI verification transfer.")
        actions.append("Do not share Aadhaar, PAN, bank account credentials, or OTPs before signing a verified contract.")
    if any(i["code"] in {"free_webmail_recruiter", "messaging_app_recruiter", "domain_mismatch"} for i in indicators):
        actions.append("Cross-check recruiter identity on the company's official website careers page or LinkedIn.")
    if all_urls:
        actions.append("Inspect the domain spelling carefully and avoid shortened or unencrypted HTTP links.")
    if risk_level in {"Medium", "High"}:
        actions.append("Submit a Community Report on VERIJOB AI if fees or sensitive IDs were demanded.")
    actions.append("Verify interview rounds directly via official corporate email headers.")

    indicators.sort(key=lambda item: item["weight"], reverse=True)

    return {
        "overall_risk_score": overall_score,
        "risk_level": risk_level,
        "ai_prediction": ai_prediction,
        "ml_probability": round(ml_prob, 4),
        "model_mode": ml_output["model_mode"],
        "model_label": ml_output["model_label"],
        "contributing_terms": ml_output.get("contributing_terms", []),
        "company_finding_status": company_status,
        "summary_explanation": summary,
        "indicators": indicators,
        "recommended_actions": actions,
        "disclaimer": (
            "Notice: This score is an AI-assisted statistical and rule-based risk estimate, "
            "not definitive proof of fraud or guaranteed employer legitimacy."
        ),
    }
