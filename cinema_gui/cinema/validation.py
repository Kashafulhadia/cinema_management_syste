"""Checks for text typed by the user."""
import re
from datetime import date, datetime

from .errors import ValidationError

LAST_YEAR = 2100


def clean_text(value: str, label: str, low: int, high: int) -> str:
    text = " ".join((value or "").split())
    if not low <= len(text) <= high:
        raise ValidationError(f"{label} must have {low} to {high} characters.")
    return text


def clean_int(value: str | int, label: str, low: int, high: int) -> int:
    try:
        number = int(str(value).strip())
    except ValueError:
        raise ValidationError(f"{label} must be a whole number.") from None
    if not low <= number <= high:
        raise ValidationError(f"{label} must be between {low:,} and {high:,}.")
    return number


def clean_score(value: str | float) -> float:
    try:
        score = round(float(str(value).strip()), 1)
    except ValueError:
        raise ValidationError("Rating must be a number such as 7.5.") from None
    if not 0 <= score <= 10:
        raise ValidationError("Rating must be between 0 and 10.")
    return score


def clean_choice(value: str, label: str, options: tuple[str, ...]) -> str:
    if value not in options:
        raise ValidationError(f"{label} must be one of: {', '.join(options)}.")
    return value


def clean_username(value: str) -> str:
    username = (value or "").strip()
    if not re.fullmatch(r"[A-Za-z0-9_]{3,20}", username):
        raise ValidationError("Username must have 3 to 20 letters, digits or underscores.")
    return username


def clean_date(value: str) -> date:
    try:
        day = datetime.strptime((value or "").strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError("Date must look like 2026-12-31.") from None
    if day.year > LAST_YEAR:
        raise ValidationError(f"The year cannot be after {LAST_YEAR}.")
    return day


def clean_moment(date_text: str, time_text: str) -> datetime:
    day = clean_date(date_text)
    text = (time_text or "").strip().upper()
    for pattern in ("%I:%M %p", "%I:%M%p", "%H:%M"):
        try:
            return datetime.combine(day, datetime.strptime(text, pattern).time())
        except ValueError:
            continue
    raise ValidationError("Time must look like 6:00 PM or 18:00.")
