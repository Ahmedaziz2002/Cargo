from getpass import getpass

from sqlalchemy import select

from app.database.connection import Base, SessionLocal, engine
from app.database.models import User
from app.services.auth_service import hash_password


def main() -> None:
    Base.metadata.create_all(bind=engine)
    full_name = input("Admin full name: ").strip()
    email = input("Admin email: ").strip().lower()
    password = getpass("Admin password (minimum 8 characters): ")
    confirmation = getpass("Confirm password: ")

    if len(full_name) < 2:
        raise SystemExit("Full name must be at least 2 characters.")
    if "@" not in email or "." not in email.rsplit("@", 1)[-1]:
        raise SystemExit("Enter a valid email address.")
    if len(password) < 8:
        raise SystemExit("Password must be at least 8 characters.")
    if password != confirmation:
        raise SystemExit("Passwords do not match.")

    with SessionLocal() as db:
        existing = db.scalar(select(User).where(User.email == email))
        if existing:
            raise SystemExit("An account already exists for that email.")
        admin = User(
            full_name=full_name,
            email=email,
            password_hash=hash_password(password),
            role="admin",
        )
        db.add(admin)
        db.commit()
    print(f"Admin account created for {email}. Log in at /login.")


if __name__ == "__main__":
    main()
