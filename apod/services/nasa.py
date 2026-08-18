from __future__ import annotations

import logging
from datetime import date
from typing import Any

import requests
from django.conf import settings

from apod.exceptions import (
    NasaConnectionError,
    NasaHttpError,
    NasaInvalidResponseError,
    NasaTimeoutError,
)

logger = logging.getLogger(__name__)

REQUIRED_NASA_FIELDS = ("date", "title", "explanation", "url", "media_type")
http = requests.Session()
http.headers.update({"Accept": "application/json"})


def fetch_apod(apod_date: date | None) -> dict[str, Any]:
    """Fetch a single APOD payload from NASA.

    When ``apod_date`` is None, the date query parameter is omitted so NASA
    selects the current picture. The API key is never logged.
    """
    params: dict[str, str] = {"api_key": settings.NASA_API_KEY}
    if apod_date is not None:
        params["date"] = apod_date.isoformat()

    try:
        response = http.get(
            settings.NASA_APOD_URL,
            params=params,
            timeout=settings.EXTERNAL_HTTP_TIMEOUT,
        )
    except requests.Timeout as exc:
        logger.warning("NASA APOD request timed out")
        raise NasaTimeoutError() from exc
    except requests.RequestException as exc:
        logger.warning("NASA APOD request failed to connect")
        raise NasaConnectionError() from exc

    if not 200 <= response.status_code < 300:
        logger.warning("NASA APOD returned HTTP %s", response.status_code)
        raise NasaHttpError()

    try:
        payload = response.json()
    except ValueError as exc:
        logger.warning("NASA APOD returned non-JSON content")
        raise NasaInvalidResponseError() from exc

    if not _is_complete_apod(payload):
        logger.warning("NASA APOD returned incomplete or invalid JSON")
        raise NasaInvalidResponseError()

    return payload


def _is_complete_apod(payload: Any) -> bool:
    if not isinstance(payload, dict):
        return False
    for field in REQUIRED_NASA_FIELDS:
        value = payload.get(field)
        if value is None or value == "":
            return False
    try:
        date.fromisoformat(str(payload["date"]))
    except ValueError:
        return False
    return True
