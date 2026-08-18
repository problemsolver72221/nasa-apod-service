from __future__ import annotations

from typing import Any

from apod.models import AstronomyPicture


def resolve_media_url(nasa_payload: dict[str, Any]) -> str:
    """Prefer hdurl for images; otherwise use url."""
    hdurl = nasa_payload.get("hdurl")
    url = nasa_payload.get("url") or ""
    if nasa_payload.get("media_type") == "image" and hdurl:
        return str(hdurl)
    return str(url or hdurl or "")


def serialize_astronomy_picture(
    record: AstronomyPicture,
    cached: bool,
) -> dict[str, Any]:
    return {
        "media_url": resolve_media_url(record.nasa_payload),
        "nasa": record.nasa_payload,
        "supplemental": record.supplemental_payload,
        "cached": cached,
    }
