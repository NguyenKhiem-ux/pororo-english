
import os
from getpass import getpass
from pathlib import Path

from dotenv import load_dotenv
from email_validator import validate_email, EmailNotValidError
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError

from app.database import DATABASE_MODE, DATABASE_URL, SessionLocal, describe_url
from app.models.user import User
from app.core.security import hash_password


ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")


def main():
    # Chi cho phep bootstrap khi duoc bat thu cong
    if os.getenv("ALLOW_ADMIN_BOOTSTRAP") != "true":
        print("Admin bootstrap is disabled.")
        return

    # Show where the account would be written; the password in the URL is masked.
    print(f"Target database: {describe_url(DATABASE_URL)} ({DATABASE_MODE} mode)")

    with SessionLocal() as db:
        if db.scalar(text("SELECT current_database()")) != DATABASE_URL.database:
            print("Connected database does not match the configured target. No changes made.")
            return
        if input("Type the target database name to continue: ").strip() != DATABASE_URL.database:
            print("Database name not confirmed. No changes made.")
            return

        # Khong tao them neu da co Admin
        existing_admin = db.scalar(
            select(User.id).where(User.role == "admin")
        )

        if existing_admin is not None:
            print("Admin already exists. No changes made.")
            return

        full_name = input("Admin full name: ").strip()
        raw_email = input("Admin email: ").strip()

        try:
            email = validate_email(
                raw_email,
                check_deliverability=False,
            ).normalized.lower()
        except EmailNotValidError:
            print("Invalid email.")
            return

        password = getpass("Admin password: ")
        confirm_password = getpass("Confirm password: ")

        if not 2 <= len(full_name) <= 150:
            print("Invalid full name.")
            return

        if not 12 <= len(password) <= 128:
            print("Password must contain 12-128 characters.")
            return

        if password != confirm_password:
            print("Passwords do not match.")
            return

        email_exists = db.scalar(
            select(User.id).where(
                func.lower(User.email) == email
            )
        )

        if email_exists is not None:
            print("Email already exists.")
            return

        admin = User(
            full_name=full_name,
            email=email,
            password_hash=hash_password(password),
            role="admin",
            status="active",
        )

        db.add(admin)

        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            print("Cannot create Admin. Database constraint error.")
            return

        print("Admin account created successfully.")


if __name__ == "__main__":
    main()
