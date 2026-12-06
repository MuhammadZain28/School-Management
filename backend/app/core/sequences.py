from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core import clock
from app.core.errors import NotFoundError


def format_sequence(prefix: str, value: int, padding: int, include_year: bool, year: int) -> str:
    """Format a sequence number according to its configuration."""
    num_part = str(value).zfill(padding)
    if include_year:
        return f"{prefix}{year}-{num_part}"
    return f"{prefix}{num_part}"


def next_number(session: Session, key: str, current_date: date | None = None) -> str:
    """Allocate the next gapless document number inside the current transaction."""
    ref_date = current_date or clock.today()
    row = (
        session.execute(
            text(
                """
            SELECT prefix, padding, next_value, include_year, reset_yearly, last_year
            FROM number_sequences
            WHERE key = :key
            FOR UPDATE
            """
            ),
            {"key": key},
        )
        .mappings()
        .first()
    )

    if row is None:
        raise NotFoundError(f"Number sequence '{key}' is not configured.")

    next_val = int(row["next_value"])
    reset_yearly = bool(row["reset_yearly"])
    last_year = row["last_year"]

    if reset_yearly and (last_year is None or int(last_year) != ref_date.year):
        next_val = 1

    formatted = format_sequence(
        prefix=str(row["prefix"]),
        value=next_val,
        padding=int(row["padding"]),
        include_year=bool(row["include_year"]),
        year=ref_date.year,
    )

    session.execute(
        text(
            """
            UPDATE number_sequences
            SET next_value = :new_next_value,
                last_year = :last_year,
                updated_at = :updated_at
            WHERE key = :key
            """
        ),
        {
            "key": key,
            "new_next_value": next_val + 1,
            "last_year": ref_date.year,
            "updated_at": clock.now(),
        },
    )
    return formatted
