"""CLI tool to securely provision a production administrator account for VERIJOB AI."""

from __future__ import annotations

import getpass
import os
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from app import create_app  # noqa: E402
from models import AdminRecord, User, db  # noqa: E402
from models.user import utc_now  # noqa: E402
from utils.security import validate_email_input, validate_password_strength  # noqa: E402


def main() -> int:
    print("============================================================")
    print("  VERIJOB AI — Production Administrator Provisioning")
    print("============================================================\n")

    full_name = os.environ.get("VERIJOB_ADMIN_NAME", "").strip() or input("Administrator Full Name: ").strip()
    email_raw = os.environ.get("VERIJOB_ADMIN_EMAIL", "").strip() or input("Administrator Email: ").strip()
    password = os.environ.get("VERIJOB_ADMIN_PASSWORD", "") or getpass.getpass("Password (min 8 chars, letter + digit): ")

    email_ok, email = validate_email_input(email_raw)
    if not email_ok:
        print(f"[ERROR] Invalid email: {email}")
        return 1

    pw_ok, pw_err = validate_password_strength(password)
    if not pw_ok:
        print(f"[ERROR] {pw_err}")
        return 1

    if len(full_name) < 2:
        print("[ERROR] Full name must be at least 2 characters.")
        return 1

    app = create_app(check_db=True)
    with app.app_context():
        db.create_all()
        user = User.query.filter_by(email=email).first()
        if user:
            user.role = "admin"
            user.is_active = True
            user.set_password(password)
            if not user.admin_record:
                db.session.add(
                    AdminRecord(
                        user_id=user.id,
                        admin_level="super_admin",
                        department="Trust & Safety Operations",
                        last_action="Promoted via create_admin CLI",
                        last_action_at=utc_now(),
                    )
                )
            db.session.commit()
            print(f"[UPDATED] Administrator privileges & password updated for {email}.")
            return 0

        admin_user = User(
            full_name=full_name[:120],
            email=email,
            role="admin",
            organization_or_college="VERIJOB Trust & Safety Operations",
            is_active=True,
        )
        admin_user.set_password(password)
        db.session.add(admin_user)
        db.session.flush()
        db.session.add(
            AdminRecord(
                user_id=admin_user.id,
                admin_level="super_admin",
                department="Trust & Safety Operations",
                last_action="Created via create_admin CLI",
                last_action_at=utc_now(),
            )
        )
        db.session.commit()
        print(f"[SUCCESS] Production administrator account created: {email}")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
