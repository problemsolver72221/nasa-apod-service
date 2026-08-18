from __future__ import annotations

import re
from datetime import date

from django.utils import timezone

from apod.exceptions import FutureDateError, InvalidDateError, UnsupportedDateError

APOD_START_DATE = date(1995, 6, 16)
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_optional_date(value: str | None) -> date | None:
    """Parse an optional APOD query date.

    Empty values mean NASA should choose the current APOD. Invalid, too-early,
    and future dates raise API errors.
    """
    if value is None:
        return None

    cleaned = value.strip()
    if cleaned == "":
        return None

    if not ISO_DATE_RE.fullmatch(cleaned):
        raise InvalidDateError()

    try:
        parsed = date.fromisoformat(cleaned)
    except ValueError as exc:
        raise InvalidDateError() from exc

    if parsed < APOD_START_DATE:
        raise UnsupportedDateError()

    if parsed > timezone.localdate():
        raise FutureDateError()

    return parsed
