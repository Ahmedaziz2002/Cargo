import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import Consignment


def generate_tracking_number(db: Session) -> str:
    while True:
        tracking_number = f"CC-{secrets.token_urlsafe(9).upper()}"
        exists = db.scalar(
            select(Consignment.id).where(
                Consignment.tracking_number == tracking_number
            )
        )
        if not exists:
            return tracking_number
