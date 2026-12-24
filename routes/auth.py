"""Authentication, registration, password recovery, and user profile routes."""

from __future__ import annotations

import os
from urllib.parse import urlparse

from flask import (
    Blueprint,
    current_app,
    flash,
    g,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

from models import User, db
from models.user import utc_now
from utils.security import (
    login_required,
    rate_limit,
    validate_email_input,
    validate_password_strength,
    wants_json_response,
)

auth_bp = Blueprint("auth", __name__)


def _safe_next_url(next_target: str | None) -> str | None:
    """Only allow relative same-origin redirect targets to prevent open redirects."""
    if not next_target:
        return None
    parsed = urlparse(next_target)
    if parsed.scheme or parsed.netloc or not next_target.startswith("/"):
        return None
    return next_target


@auth_bp.route("/register", methods=["GET", "POST"])
@rate_limit("register", max_requests=10, window_seconds=60)
def register():
    """Create a new student or job-seeker account with secure password hashing."""
    if g.current_user:
        return redirect(url_for("dashboard.user_dashboard"))

    if request.method == "GET":
        return render_template("register.html")

    payload = request.get_json(silent=True) if request.is_json else request.form
    full_name = (payload.get("full_name") or "").strip()
    email_raw = (payload.get("email") or "").strip()
    password = payload.get("password") or ""
    confirm_password = payload.get("confirm_password") or password
    role_choice = (payload.get("role") or "job_seeker").strip().lower()
    org = (payload.get("organization_or_college") or "").strip()

    # Enforce allowed non-privileged roles on public signup
    if role_choice not in {"student", "job_seeker"}:
        role_choice = "job_seeker"

    errors: list[str] = []
    if len(full_name) < 2 or len(full_name) > 120:
        errors.append("Full name must be between 2 and 120 characters.")

    email_ok, normalized_email = validate_email_input(email_raw)
    if not email_ok:
        errors.append(f"Please enter a valid email address: {normalized_email}")

    pw_ok, pw_err = validate_password_strength(password)
    if not pw_ok:
        errors.append(pw_err)

    if password != confirm_password:
        errors.append("Password and confirmation do not match.")

    if not errors and User.query.filter_by(email=normalized_email).first():
        errors.append("An account with this email address already exists.")

    if errors:
        if wants_json_response():
            return jsonify({"error": errors[0], "errors": errors}), 400
        for err in errors:
            flash(err, "danger")
        return render_template(
            "register.html",
            form_data={"full_name": full_name, "email": email_raw, "role": role_choice, "organization_or_college": org},
        ), 400

    user = User(
        full_name=full_name,
        email=normalized_email,
        role=role_choice,
        organization_or_college=org[:160] if org else None,
        is_active=True,
        last_login_at=utc_now(),
    )
    user.set_password(password)
    db.session.add(user)
    db.session.commit()

    csrf_token = session.get("_csrf_token")
    session.clear()
    if csrf_token:
        session["_csrf_token"] = csrf_token
    session["user_id"] = user.id
    session["user_role"] = user.role
    session.permanent = True

    if wants_json_response():
        return jsonify({"message": "Registration successful.", "user": user.to_safe_dict()}), 201

    flash("Welcome to VERIJOB AI! Your security workspace is ready.", "success")
    return redirect(url_for("dashboard.user_dashboard"))


@auth_bp.route("/login", methods=["GET", "POST"])
@rate_limit("login", max_requests=15, window_seconds=60)
def login():
    """Authenticate user credentials and issue secure HTTP-only session."""
    if g.current_user:
        return redirect(
            url_for("admin.admin_dashboard") if g.current_user.is_admin else url_for("dashboard.user_dashboard")
        )

    if request.method == "GET":
        return render_template("login.html", next_url=_safe_next_url(request.args.get("next")))

    payload = request.get_json(silent=True) if request.is_json else request.form
    email_raw = (payload.get("email") or "").strip().lower()
    password = payload.get("password") or ""

    user = User.query.filter_by(email=email_raw).first()
    if not user or not user.check_password(password):
        msg = "Invalid email address or password."
        if wants_json_response():
            return jsonify({"error": msg}), 401
        flash(msg, "danger")
        return render_template("login.html", email=email_raw), 401

    if not user.is_active:
        msg = "This account has been suspended by an administrator."
        if wants_json_response():
            return jsonify({"error": msg}), 403
        flash(msg, "danger")
        return render_template("login.html", email=email_raw), 403

    user.last_login_at = utc_now()
    db.session.commit()

    csrf_token = session.get("_csrf_token")
    guest_scans = session.get("guest_scan_ids", [])
    session.clear()
    if csrf_token:
        session["_csrf_token"] = csrf_token
    if guest_scans:
        session["guest_scan_ids"] = guest_scans
    session["user_id"] = user.id
    session["user_role"] = user.role
    session.permanent = True

    next_target = _safe_next_url(payload.get("next") or request.args.get("next"))
    default_target = url_for("admin.admin_dashboard") if user.is_admin else url_for("dashboard.user_dashboard")

    if wants_json_response():
        return jsonify({"message": "Login successful.", "user": user.to_safe_dict(), "redirect_url": next_target or default_target})

    flash(f"Welcome back, {user.full_name}.", "success")
    return redirect(next_target or default_target)


@auth_bp.route("/logout", methods=["POST"])
def logout():
    """Clear active authenticated session securely via CSRF-protected POST."""
    session.clear()
    if wants_json_response():
        return jsonify({"message": "Logged out cleanly."})
    flash("You have been securely logged out.", "info")
    return redirect(url_for("dashboard.home"))


@auth_bp.route("/forgot-password", methods=["GET", "POST"])
@rate_limit("forgot_password", max_requests=8, window_seconds=60)
def forgot_password():
    """Initiate timed token password recovery workflow."""
    if request.method == "GET":
        return render_template("login.html", auth_tab="forgot")

    email_raw = (request.form.get("email") or "").strip().lower()
    user = User.query.filter_by(email=email_raw).first()

    expose_dev_link = bool(
        current_app.config.get("TESTING")
        or os.environ.get("VERIJOB_EXPOSE_DEV_RESET") == "1"
    )
    dev_reset_url = None
    if user and user.is_active:
        token = user.issue_reset_token(ttl_minutes=30)
        db.session.commit()
        if expose_dev_link:
            dev_reset_url = url_for("auth.reset_password", token=token, email=user.email, _external=False)

    flash(
        "If an active account matches that email, password recovery instructions have been issued.",
        "info",
    )
    return render_template(
        "login.html",
        auth_tab="forgot",
        dev_reset_url=dev_reset_url,
        email=email_raw,
    )


@auth_bp.route("/reset-password", methods=["GET", "POST"])
def reset_password():
    """Complete password reset using hashed single-use timed token."""
    token = (request.args.get("token") or request.form.get("token") or "").strip()
    email_raw = (request.args.get("email") or request.form.get("email") or "").strip().lower()

    if request.method == "GET":
        return render_template("login.html", auth_tab="reset", reset_token=token, email=email_raw)

    new_password = request.form.get("password") or ""
    confirm_password = request.form.get("confirm_password") or ""

    user = User.query.filter_by(email=email_raw).first()
    if not user or not user.verify_reset_token(token):
        flash("Invalid or expired password recovery token.", "danger")
        return render_template("login.html", auth_tab="reset", reset_token=token, email=email_raw), 400

    pw_ok, pw_err = validate_password_strength(new_password)
    if not pw_ok:
        flash(pw_err, "danger")
        return render_template("login.html", auth_tab="reset", reset_token=token, email=email_raw), 400

    if new_password != confirm_password:
        flash("Passwords do not match.", "danger")
        return render_template("login.html", auth_tab="reset", reset_token=token, email=email_raw), 400

    user.set_password(new_password)
    user.clear_reset_token()
    db.session.commit()

    flash("Your password has been updated. You can now sign in.", "success")
    return redirect(url_for("auth.login"))


@auth_bp.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """Update logged-in user profile details and optional password change."""
    if request.method == "GET":
        return redirect(url_for("dashboard.user_dashboard", tab="profile"))

    user: User = g.current_user
    action = (request.form.get("action") or "update_info").strip()

    if action == "change_password":
        current_pw = request.form.get("current_password") or ""
        new_pw = request.form.get("new_password") or ""
        confirm_pw = request.form.get("confirm_password") or ""
        if not user.check_password(current_pw):
            flash("Current password is incorrect.", "danger")
            return redirect(url_for("dashboard.user_dashboard", tab="profile"))
        ok, err = validate_password_strength(new_pw)
        if not ok:
            flash(err, "danger")
            return redirect(url_for("dashboard.user_dashboard", tab="profile"))
        if new_pw != confirm_pw:
            flash("New password confirmation does not match.", "danger")
            return redirect(url_for("dashboard.user_dashboard", tab="profile"))
        user.set_password(new_pw)
        db.session.commit()
        flash("Account password updated successfully.", "success")
        return redirect(url_for("dashboard.user_dashboard", tab="profile"))

    full_name = (request.form.get("full_name") or "").strip()
    org = (request.form.get("organization_or_college") or "").strip()
    if len(full_name) < 2 or len(full_name) > 120:
        flash("Full name must be between 2 and 120 characters.", "danger")
        return redirect(url_for("dashboard.user_dashboard", tab="profile"))

    user.full_name = full_name
    user.organization_or_college = org[:160] if org else None
    db.session.commit()
    flash("Profile details saved.", "success")
    return redirect(url_for("dashboard.user_dashboard", tab="profile"))
