"""EasyOCR-backed image text extraction and field hint parser."""

from __future__ import annotations

import re
import threading
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from .preprocess import extract_emails, extract_urls, normalize_whitespace

_READER_LOCK = threading.Lock()
_OCR_READER: Any = None
_OCR_MODEL_DIR = Path(__file__).resolve().parent / "artifacts" / "easyocr_models"


def _get_easyocr_reader():
    """Lazily initialize EasyOCR English reader stored inside workspace artifacts."""
    global _OCR_READER
    with _READER_LOCK:
        if _OCR_READER is not None:
            return _OCR_READER
        import easyocr

        _OCR_MODEL_DIR.mkdir(parents=True, exist_ok=True)
        _OCR_READER = easyocr.Reader(
            ["en"],
            gpu=False,
            verbose=False,
            model_storage_directory=str(_OCR_MODEL_DIR),
            user_network_directory=str(_OCR_MODEL_DIR),
        )
        return _OCR_READER


def _preprocess_for_ocr(image_path: Path) -> np.ndarray:
    """Validate image with Pillow, then enhance contrast cleanly for OCR."""
    import cv2

    with Image.open(image_path) as pil_img:
        rgb_img = pil_img.convert("RGB")
        np_img = np.array(rgb_img)

    gray = cv2.cvtColor(np_img, cv2.COLOR_RGB2GRAY)
    # Upscale small flyers slightly so crisp text becomes legible to OCR
    _height, width = gray.shape
    if width < 900:
        scale = min(2.0, 900.0 / max(1, width))
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    denoised = cv2.bilateralFilter(gray, 5, 45, 45)
    return denoised


def infer_structured_hints(extracted_text: str) -> dict[str, str]:
    """Infer helpful draft fields (title, company, salary, contact, url) from OCR text."""
    lines = [normalize_whitespace(line) for line in extracted_text.splitlines() if line.strip()]
    emails = extract_emails(extracted_text)
    urls = extract_urls(extracted_text)

    salary_match = re.search(
        r"(?:₹|inr|rs\.?|usd|\$)\s*[\d,]+(?:\s*[-–to]+\s*[\d,]+)?(?:\s*(?:per\s*(?:day|week|month|annum)|lpa|/\s*(?:day|wk|month|mo)))?",
        extracted_text,
        re.IGNORECASE,
    )
    phone_match = re.search(r"(?:whatsapp|telegram|call)?[:\s]*(\+?\d[\d\s\-]{8,14}\d)", extracted_text, re.IGNORECASE)

    contact = emails[0] if emails else (phone_match.group(0).strip() if phone_match else "")
    title_hint = ""
    company_hint = ""
    for line in lines[:5]:
        lower = line.lower()
        if any(k in lower for k in ("hiring", "vacancy", "opening", "intern", "developer", "operator", "associate", "executive", "manager")):
            if not title_hint:
                title_hint = line[:160]
                continue
        if any(k in lower for k in ("pvt", "ltd", "solutions", "technologies", "services", "company", "labs", "systems", "inc")) and not company_hint:
            company_hint = line[:140]

    if not title_hint and lines:
        title_hint = lines[0][:140]

    return {
        "job_title": title_hint,
        "company_name": company_hint,
        "salary_text": salary_match.group(0).strip() if salary_match else "",
        "recruiter_contact": contact[:180],
        "source_url": urls[0][:400] if urls else "",
    }


def extract_text_from_image(image_path: Path) -> dict:
    """Run EasyOCR on uploaded job poster image and return transparent structured output."""
    try:
        with Image.open(image_path) as check_img:
            check_img.verify()
    except Exception as exc:
        return {
            "status": "invalid_image",
            "message": f"Uploaded file is not a valid image: {exc}",
            "extracted_text": "",
            "confidence": None,
            "hints": {},
        }

    try:
        processed = _preprocess_for_ocr(image_path)
        reader = _get_easyocr_reader()
        raw_results = reader.readtext(processed, detail=1, paragraph=False)
    except ImportError:
        return {
            "status": "ocr_unavailable",
            "message": "EasyOCR package is not available in the Python environment. Please paste text manually.",
            "extracted_text": "",
            "confidence": None,
            "hints": {},
        }
    except Exception as exc:
        return {
            "status": "ocr_error",
            "message": f"EasyOCR could not process this image ({exc}). You may edit and submit text manually.",
            "extracted_text": "",
            "confidence": None,
            "hints": {},
        }

    if not raw_results:
        return {
            "status": "no_text_detected",
            "message": "EasyOCR found no readable text in this image. Try a sharper crop or enter details manually.",
            "extracted_text": "",
            "confidence": 0.0,
            "hints": {},
        }

    lines: list[str] = []
    confidences: list[float] = []
    for _, text, conf in raw_results:
        clean_line = normalize_whitespace(str(text))
        if clean_line:
            lines.append(clean_line)
            confidences.append(float(conf))

    joined_text = "\n".join(lines)
    avg_conf = round((sum(confidences) / len(confidences)) * 100.0, 2) if confidences else 0.0

    return {
        "status": "success",
        "message": f"Extracted {len(lines)} text lines via EasyOCR.",
        "extracted_text": joined_text,
        "confidence": avg_conf,
        "hints": infer_structured_hints(joined_text),
    }
