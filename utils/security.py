"""Security utilities: CSRF, rate limiting, upload verification, RBAC, validation."""

from __future__ import annotations

import secrets
import threading
import time
import uuid
from collections import defaultdict, deque
from functools import wraps
from pathlib import Path

from email_validator import EmailNotValidError, validate_email
from flask import (
    abort,
    current_app,
    flash,
    g,
    jsonify,
    redirect,
    request,
    session,
    url_for,
)
from PIL import Image
from werkzeug.datastructures import FileStorage

from models import AdminRecord, User, db


class SlidingWindowRateLimiter:
    """Thread-safe in-memory per-IP sliding-window rate limiter."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str, max_requests: int, window_seconds: int) -> bool:
        """Record hit if under limit; return False when throttled."""
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= max_requests:
                return False
            q.append(now)
            return True


rate_limiter = SlidingWindowRateLimiter()


def rate_limit(bucket: str, max_requests: int = 20, window_seconds: int = 60):
    """Decorator enforcing endpoint rate limits when RATE_LIMIT_ENABLED is active."""

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if current_app.config.get("RATE_LIMIT_ENABLED", True):
                client_ip = (
                    request.headers.get("X-Forwarded-For", "").split(",")[0].strip()
                    or request.remote_addr
                    or "unknown"
                )
                key = f"{bucket}:{client_ip}"
                if not rate_limiter.allow(key, max_requests, window_seconds):
                    if request.is_json or request.path.startswith("/analyze") or request.headers.get("X-Requested-With") == "fetch":
                        return (
                            jsonify(
                                {
                                    "error": "Too many requests. Please wait a minute before trying again."
                                }
                            ),
                            429,
                        )
                    flash("Too many requests submitted briefly. Please wait a moment.", "warning")
                    return redirect(request.referrer or url_for("dashboard.home")), 429
            return fn(*args, **kwargs)

        return wrapper

    return decorator


def get_csrf_token() -> str:
    """Retrieve or generate per-session CSRF token."""
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def validate_csrf_request() -> bool:
    """Verify submitted CSRF token from headers or multipart/form payload."""
    if not current_app.config.get("WTF_CSRF_ENABLED", True):
        return True
    expected = session.get("_csrf_token")
    submitted = (
        request.headers.get("X-CSRF-Token")
        or request.form.get("csrf_token")
        or (request.get_json(silent=True) or {}).get("csrf_token")
    )
    if not expected or not submitted:
        return False
    return secrets.compare_digest(str(expected), str(submitted))


def load_current_user() -> User | None:
    """Populate g.current_user from active authenticated session."""
    user_id = session.get("user_id")
    if not user_id:
        g.current_user = None
        return None
    user = db.session.get(User, user_id)
    if not user or not user.is_active:
        session.pop("user_id", None)
        session.pop("user_role", None)
        g.current_user = None
        return None
    g.current_user = user
    return user


def wants_json_response() -> bool:
    """Heuristic detecting AJAX / JSON API clients vs normal browser page navigation."""
    if request.is_json or request.headers.get("X-Requested-With") == "fetch":
        return True
    best = request.accept_mimetypes.best_match(["application/json", "text/html"])
    return (
        best == "application/json"
        and request.accept_mimetypes[best] > request.accept_mimetypes["text/html"]
    )


def login_required(fn):
    """Require an active logged-in session."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        if getattr(g, "current_user", None) is None:
            if wants_json_response():
                return jsonify({"error": "Authentication required. Please log in."}), 401
            flash("Please sign in to access this page.", "info")
            return redirect(url_for("auth.login", next=request.path))
        return fn(*args, **kwargs)

    return wrapper


def admin_required(fn):
    """Require active admin account verified against both users.role and admin table."""

    @wraps(fn)
    def wrapper(*args, **kwargs):
        user: User | None = getattr(g, "current_user", None)
        if user is None:
            if wants_json_response():
                return jsonify({"error": "Authentication required."}), 401
            flash("Administrator authentication required.", "warning")
            return redirect(url_for("auth.login", next=request.path))

        admin_row = AdminRecord.query.filter_by(user_id=user.id).first()
        if not user.is_admin or admin_row is None:
            if wants_json_response():
                return jsonify({"error": "Forbidden: administrator authorization required."}), 403
            abort(403)
        return fn(*args, **kwargs)

    return wrapper


def validate_email_input(email_str: str) -> tuple[bool, str]:
    """Validate and normalize email addresses cleanly."""
    try:
        info = validate_email((email_str or "").strip(), check_deliverability=False)
        return True, info.normalized.lower()
    except EmailNotValidError as exc:
        return False, str(exc)


def validate_password_strength(password: str) -> tuple[bool, str]:
    """Enforce sensible minimum password strength without frustrating users."""
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long."
    if len(password) > 128:
        return False, "Password must not exceed 128 characters."
    has_letter = any(c.isalpha() for c in password)
    has_digit = any(c.isdigit() for c in password)
    if not (has_letter and has_digit):
        return False, "Password must include at least one letter and one number."
    return True, ""


def save_validated_image(file_storage: FileStorage | None, target_dir: Path) -> tuple[str | None, str | None]:
    """Validate uploaded image extension & binary integrity, save with UUID filename."""
    if not file_storage or not file_storage.filename:
        return None, "No image file provided."

    filename = file_storage.filename.strip()
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    allowed = current_app.config.get("ALLOWED_IMAGE_EXTENSIONS", {"png", "jpg", "jpeg", "webp"})
    if ext not in allowed:
        return None, f"Unsupported image format '.{ext}'. Allowed: PNG, JPG, JPEG, WEBP."

    # Verify actual image signature & structure via Pillow before keeping bytes on disk
    try:
        file_storage.stream.seek(0)
        with Image.open(file_storage.stream) as probe:
            probe.verify()
        file_storage.stream.seek(0)
    except Exception:
        return None, "Uploaded file failed image integrity validation."

    target_dir.mkdir(parents=True, exist_ok=True)
    safe_name = f"{uuid.uuid4().hex}.{ext}"
    destination = target_dir / safe_name

    # Re-save normalized stripped RGB/RGBA image via Pillow so EXIF/polyglot chunks are removed
    try:
        with Image.open(file_storage.stream) as clean_img:
            fmt = "JPEG" if ext in {"jpg", "jpeg"} else ext.upper()
            if fmt == "JPEG" and clean_img.mode not in ("RGB", "L"):
                clean_img = clean_img.convert("RGB")
            clean_img.save(destination, format=fmt)
    except Exception as exc:
        if destination.exists():
            destination.unlink(missing_ok=True)
        return None, f"Failed to sanitize uploaded image safely: {exc}"

    return safe_name, None
