from __future__ import annotations

from datetime import date
from typing import Any

from apod.models import AstronomyPicture
from apod.serializers import serialize_astronomy_picture
from apod.services.nasa import fetch_apod
from apod.services.wikipedia import fetch_supplemental


def retrieve_astronomy_picture(requested_date: date | None) -> dict[str, Any]:
    """Return APOD JSON, using the database cache for explicit dates."""
    if requested_date is not None:
        cached = AstronomyPicture.objects.filter(apod_date=requested_date).first()
        if cached is not None:
            return serialize_astronomy_picture(cached, cached=True)

    nasa_payload = fetch_apod(requested_date)
    apod_date = date.fromisoformat(str(nasa_payload["date"]))
    supplemental = fetch_supplemental(
        str(nasa_payload.get("title") or ""),
        str(nasa_payload.get("explanation") or ""),
    )

    record, _created = AstronomyPicture.objects.update_or_create(
        apod_date=apod_date,
        defaults={
            "title": str(nasa_payload.get("title") or ""),
            "explanation": str(nasa_payload.get("explanation") or ""),
            "media_type": str(nasa_payload.get("media_type") or ""),
            "nasa_url": str(nasa_payload.get("url") or ""),
            "nasa_hdurl": nasa_payload.get("hdurl") or None,
            "copyright": nasa_payload.get("copyright") or None,
            "service_version": nasa_payload.get("service_version") or None,
            "nasa_payload": nasa_payload,
            "supplemental_payload": supplemental,
            "supplemental_source": supplemental.get("source") or "Wikipedia",
        },
    )
    return serialize_astronomy_picture(record, cached=False)
