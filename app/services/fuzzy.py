"""Reusable RapidFuzz customer-name matching."""

from rapidfuzz import fuzz, process, utils
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Invoice


CUSTOMER_MATCH_THRESHOLD = 70.0


def find_best_customer_match(
    customer_name: str,
    database: Session | None = None,
    *,
    threshold: float = CUSTOMER_MATCH_THRESHOLD,
) -> str | None:
    """Return the canonical customer name when its confidence clears the threshold."""

    normalized_name = customer_name.strip()
    if (
        not normalized_name
        or len(normalized_name) > 255
        or not any(character.isalnum() for character in normalized_name)
        or any(character in "\r\n\x00" for character in normalized_name)
    ):
        return None

    owns_session = database is None
    session = database or SessionLocal()
    try:
        customers = session.scalars(
            select(Invoice.customer).distinct().order_by(Invoice.customer)
        ).all()
        match = process.extractOne(
            normalized_name,
            customers,
            scorer=fuzz.WRatio,
            processor=utils.default_process,
            score_cutoff=threshold,
        )
        return match[0] if match else None
    finally:
        if owns_session:
            session.close()
