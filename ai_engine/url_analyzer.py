"""SSRF-safe URL structural validator and public job metadata analyzer."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

SHORTENER_DOMAINS = {
    "bit.ly",
    "tinyurl.com",
    "t.co",
    "rb.gy",
    "cutt.ly",
    "ow.ly",
    "is.gd",
    "rebrand.ly",
    "shorturl.at",
}

SUSPICIOUS_TLDS = {
    ".xyz",
    ".top",
    ".click",
    ".tk",
    ".ml",
    ".ga",
    ".cf",
    ".gq",
    ".buzz",
    ".work",
    ".support",
    ".loan",
}

FREE_WEBMAIL_DOMAINS = {
    "gmail.com",
    "yahoo.com",
    "yahoo.in",
    "hotmail.com",
    "outlook.com",
    "proton.me",
    "protonmail.com",
    "rediffmail.com",
}

SUSPICIOUS_SLUG_KEYWORDS = (
    "registration-fee",
    "pay-fee",
    "security-deposit",
    "upi-verify",
    "instant-offer",
    "direct-joining",
    "whatsapp-hr",
    "urgent-seat",
)


def _is_public_ip(ip_str: str) -> bool:
    """Return True strictly when IP is globally routable and not private/loopback/reserved."""
    try:
        ip_obj = ipaddress.ip_address(ip_str)
    except ValueError:
        return False
    if (
        ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    ):
        return False
    return ip_obj.is_global


def validate_safe_public_url(raw_url: str) -> tuple[bool, str, dict]:
    """Validate URL format and resolve DNS to block private/loopback/SSRF targets."""
    url = (raw_url or "").strip()
    if not url or len(url) > 500:
        return False, "URL is empty or exceeds maximum permitted length (500 chars).", {}

    parsed = urlparse(url)
    if parsed.scheme.lower() not in {"http", "https"}:
        return False, "Only standard http:// or https:// URLs are permitted.", {}

    if parsed.username or parsed.password:
        return False, "URLs containing embedded credentials are blocked for security.", {}

    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    if not hostname:
        return False, "URL does not include a valid hostname.", {}

    if parsed.port is not None and parsed.port not in {80, 443}:
        return (
            False,
            f"Non-standard port ({parsed.port}) blocked; only 80 and 443 are inspected.",
            {"hostname": hostname},
        )

    if hostname in {"localhost", "localhost.localdomain"} or hostname.endswith(".local"):
        return False, "Local and internal network hostnames are blocked (SSRF protection).", {"hostname": hostname}

    # Block direct IP literals targeting non-public networks (including IPv4/IPv6 literals)
    try:
        ipaddress.ip_address(hostname)
        if not _is_public_ip(hostname):
            return False, "Private or loopback IP literals are blocked (SSRF protection).", {"hostname": hostname}
        resolved_ips = [hostname]
    except ValueError:
        try:
            addr_info = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
            resolved_ips = sorted({item[4][0] for item in addr_info if item[4]})
        except socket.gaierror:
            return (
                False,
                f"Hostname '{hostname}' could not be resolved via public DNS.",
                {"hostname": hostname},
            )

        if not resolved_ips:
            return False, f"No DNS address records resolved for '{hostname}'.", {"hostname": hostname}

        for ip_addr in resolved_ips:
            if not _is_public_ip(ip_addr):
                return (
                    False,
                    f"Blocked non-public address resolution ({ip_addr}) under SSRF safeguards.",
                    {"hostname": hostname},
                )

    info = {
        "scheme": parsed.scheme.lower(),
        "hostname": hostname,
        "path": parsed.path or "/",
        "resolved_ips": resolved_ips[:4],
    }
    return True, "URL passed SSRF structural and DNS checks.", info


def analyze_url_structure(raw_url: str, recruiter_contact: str = "", company_domain: str = "") -> dict:
    """Evaluate structural domain & URL indicators without network execution."""
    parsed = urlparse((raw_url or "").strip())
    hostname = (parsed.hostname or "").strip().lower().rstrip(".")
    flags: list[dict] = []

    if not hostname:
        return {"hostname": "", "flags": flags}

    if parsed.scheme.lower() == "http":
        flags.append(
            {
                "code": "insecure_http_scheme",
                "category": "URL & Domain Risk",
                "severity": "medium",
                "weight": 12,
                "matched_phrase": "http:// (unencrypted transport)",
                "explanation": "Job portal link uses unencrypted HTTP instead of HTTPS.",
            }
        )

    if any(hostname == s or hostname.endswith("." + s) for s in SHORTENER_DOMAINS):
        flags.append(
            {
                "code": "url_shortener",
                "category": "Suspicious External Links",
                "severity": "high",
                "weight": 18,
                "matched_phrase": hostname,
                "explanation": "Link uses a URL shortener that obscures the true destination website.",
            }
        )

    if any(hostname.endswith(tld) for tld in SUSPICIOUS_TLDS):
        flags.append(
            {
                "code": "high_risk_tld",
                "category": "URL & Domain Risk",
                "severity": "medium",
                "weight": 14,
                "matched_phrase": hostname,
                "explanation": "Domain uses a low-cost TLD frequently abused in disposable phishing pages.",
            }
        )

    try:
        ipaddress.ip_address(hostname)
        flags.append(
            {
                "code": "raw_ip_url",
                "category": "URL & Domain Risk",
                "severity": "high",
                "weight": 20,
                "matched_phrase": hostname,
                "explanation": "Posting directs candidates to a raw IP address rather than a corporate domain.",
            }
        )
    except ValueError:
        pass

    if "xn--" in hostname:
        flags.append(
            {
                "code": "punycode_domain",
                "category": "URL & Domain Risk",
                "severity": "high",
                "weight": 18,
                "matched_phrase": hostname,
                "explanation": "Domain contains punycode (xn--), which can indicate lookalike brand spoofing.",
            }
        )

    subdomain_parts = [p for p in hostname.split(".") if p]
    if len(subdomain_parts) >= 4:
        flags.append(
            {
                "code": "excessive_subdomains",
                "category": "URL & Domain Risk",
                "severity": "medium",
                "weight": 10,
                "matched_phrase": hostname,
                "explanation": "URL uses unusually deep nested subdomains often seen in phishing clones.",
            }
        )

    full_path = f"{parsed.path} {parsed.query}".lower()
    for kw in SUSPICIOUS_SLUG_KEYWORDS:
        if kw in full_path:
            flags.append(
                {
                    "code": "suspicious_url_keyword",
                    "category": "Suspicious External Links",
                    "severity": "high",
                    "weight": 16,
                    "matched_phrase": kw,
                    "explanation": f"URL path references suspicious recruitment keyword '{kw}'.",
                }
            )
            break

    # Cross-check recruiter email domain against URL domain if both exist
    if recruiter_contact and "@" in recruiter_contact:
        email_domain = recruiter_contact.split("@")[-1].strip().lower()
        if email_domain not in FREE_WEBMAIL_DOMAINS and email_domain != hostname and not hostname.endswith("." + email_domain):
            # Ignore major third-party legitimate ATS platforms
            ats_allowlist = (
                "linkedin.com",
                "naukri.com",
                "indeed.com",
                "greenhouse.io",
                "lever.co",
                "myworkdayjobs.com",
                "internshala.com",
                "wellfound.com",
            )
            if not any(hostname == a or hostname.endswith("." + a) for a in ats_allowlist):
                flags.append(
                    {
                        "code": "domain_mismatch",
                        "category": "Unverified Company Websites",
                        "severity": "medium",
                        "weight": 12,
                        "matched_phrase": f"{email_domain} vs {hostname}",
                        "explanation": "Recruiter email domain differs from the job link's hosting domain.",
                    }
                )

    if company_domain and company_domain.lower() not in hostname:
        ats_allowlist = (
            "linkedin.com",
            "naukri.com",
            "indeed.com",
            "greenhouse.io",
            "lever.co",
            "myworkdayjobs.com",
            "internshala.com",
        )
        if not any(hostname == a or hostname.endswith("." + a) for a in ats_allowlist):
            flags.append(
                {
                    "code": "url_not_official_company_domain",
                    "category": "Unverified Company Websites",
                    "severity": "medium",
                    "weight": 12,
                    "matched_phrase": hostname,
                    "explanation": f"Link host '{hostname}' does not match verified company domain '{company_domain}'.",
                }
            )

    return {"hostname": hostname, "scheme": parsed.scheme.lower(), "flags": flags}


def _safe_extract_html(html_text: str) -> dict:
    """Parse sanitized plain text and metadata from HTML without running scripts."""
    soup = BeautifulSoup(html_text, "html.parser")
    for tag in soup(["script", "style", "noscript", "svg", "iframe", "object", "embed"]):
        tag.decompose()

    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    meta_desc = ""
    meta_tag = soup.find("meta", attrs={"name": "description"}) or soup.find(
        "meta", attrs={"property": "og:description"}
    )
    if meta_tag and meta_tag.get("content"):
        meta_desc = str(meta_tag["content"]).strip()

    visible_chunks = [line.strip() for line in soup.get_text("\n").splitlines() if len(line.strip()) > 2]
    extracted_body = "\n".join(visible_chunks[:80])
    if len(extracted_body) > 6000:
        extracted_body = extracted_body[:6000]

    return {
        "page_title": title[:200],
        "meta_description": meta_desc[:400],
        "extracted_text": extracted_body,
    }


def inspect_job_url(
    raw_url: str,
    timeout: int = 6,
    max_bytes: int = 512 * 1024,
    max_redirects: int = 3,
    fetch_content: bool = True,
) -> dict:
    """Validate URL, safely inspect public HTTP page if accessible, and return structured report."""
    structural = analyze_url_structure(raw_url)
    valid, reason, meta = validate_safe_public_url(raw_url)

    result = {
        "url": (raw_url or "").strip(),
        "valid_syntax": bool(urlparse((raw_url or "").strip()).scheme in {"http", "https"}),
        "ssrf_safe": valid,
        "fetch_status": "not_requested",
        "fetch_message": reason,
        "http_status": None,
        "final_url": (raw_url or "").strip(),
        "hostname": structural.get("hostname", meta.get("hostname", "")),
        "resolved_ips": meta.get("resolved_ips", []),
        "structural_flags": structural.get("flags", []),
        "page_title": "",
        "meta_description": "",
        "extracted_text": "",
    }

    if not valid:
        result["fetch_status"] = "blocked_unsafe_or_invalid"
        return result

    if not fetch_content:
        return result

    current_url = result["url"]
    headers = {
        "User-Agent": "VeriJobAI-SecurityScanner/1.0 (+https://verijob.local/safety)",
        "Accept": "text/html,application/xhtml+xml,text/plain;q=0.9",
    }

    try:
        for _ in range(max_redirects + 1):
            ok_hop, hop_reason, _ = validate_safe_public_url(current_url)
            if not ok_hop:
                result["fetch_status"] = "blocked_redirect"
                result["fetch_message"] = f"Redirect blocked: {hop_reason}"
                return result

            with requests.get(
                current_url,
                headers=headers,
                timeout=timeout,
                allow_redirects=False,
                stream=True,
            ) as resp:
                result["http_status"] = resp.status_code
                result["final_url"] = current_url

                if resp.is_redirect or resp.is_permanent_redirect:
                    location = resp.headers.get("Location")
                    if not location:
                        result["fetch_status"] = "unverifiable_redirect"
                        result["fetch_message"] = "Server sent an empty redirect header."
                        return result
                    current_url = urljoin(current_url, location)
                    continue

                if resp.status_code >= 400:
                    result["fetch_status"] = "unreachable_or_restricted"
                    result["fetch_message"] = (
                        f"Remote page returned HTTP {resp.status_code}. External site may require login "
                        "or block automated requests, so page body could not be verified."
                    )
                    return result

                content_type = (resp.headers.get("Content-Type") or "").lower()
                if "text/html" not in content_type and "text/plain" not in content_type:
                    result["fetch_status"] = "unsupported_content_type"
                    result["fetch_message"] = (
                        f"Skipped content parsing for non-text MIME type ({content_type or 'unknown'})."
                    )
                    return result

                collected = bytearray()
                for chunk in resp.iter_content(chunk_size=16384):
                    if chunk:
                        collected.extend(chunk)
                        if len(collected) >= max_bytes:
                            break

                decoded = collected.decode(resp.encoding or "utf-8", errors="replace")
                if "text/html" in content_type:
                    parsed_page = _safe_extract_html(decoded)
                    result.update(parsed_page)
                else:
                    result["extracted_text"] = decoded[:6000]

                result["fetch_status"] = "verified_fetch"
                result["fetch_message"] = "Public text metadata retrieved safely without script execution."
                return result

        result["fetch_status"] = "too_many_redirects"
        result["fetch_message"] = "Exceeded safe redirect hop limit."
    except requests.Timeout:
        result["fetch_status"] = "timeout"
        result["fetch_message"] = "Target URL timed out before public metadata could be retrieved."
    except requests.RequestException as exc:
        result["fetch_status"] = "network_unavailable"
        result["fetch_message"] = (
            f"Could not connect to external page ({type(exc).__name__}). Domain indicators still evaluated."
        )

    return result
