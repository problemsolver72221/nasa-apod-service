from __future__ import annotations

import logging
from typing import Any

from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)


class ApodAPIError(Exception):
    """API error with a stable JSON code and HTTP status."""

    code = "internal_error"
    message = "An unexpected error occurred."
    status = 500

    def __init__(self, message: str | None = None) -> None:
        self.message = message or self.message
        super().__init__(self.message)

    def as_dict(self) -> dict[str, Any]:
        return {"error": {"code": self.code, "message": self.message}}


class InvalidDateError(ApodAPIError):
    code = "invalid_date"
    message = "The date must use YYYY-MM-DD format."
    status = 400


class UnsupportedDateError(ApodAPIError):
    code = "unsupported_date"
    message = "The date is before NASA APOD's supported start date of 1995-06-16."
    status = 400


class FutureDateError(ApodAPIError):
    code = "future_date"
    message = "The date cannot be in the future."
    status = 400


class NasaTimeoutError(ApodAPIError):
    code = "nasa_timeout"
    message = "The NASA APOD service timed out."
    status = 502


class NasaConnectionError(ApodAPIError):
    code = "nasa_connection_error"
    message = "The NASA APOD service could not be reached."
    status = 502


class NasaHttpError(ApodAPIError):
    code = "nasa_http_error"
    message = "The NASA APOD service returned an unexpected response."
    status = 502


class NasaInvalidResponseError(ApodAPIError):
    code = "nasa_invalid_response"
    message = "The NASA APOD service returned invalid or incomplete data."
    status = 502


def api_exception_handler(exc, context):
    """Return consistent JSON errors without leaking internals."""
    from rest_framework.response import Response

    if isinstance(exc, ApodAPIError):
        return Response(exc.as_dict(), status=exc.status)

    response = drf_exception_handler(exc, context)
    if response is not None:
        return response

    logger.exception("Unhandled server error")
    return Response(
        {
            "error": {
                "code": "internal_error",
                "message": "An unexpected error occurred.",
            }
        },
        status=500,
    )
