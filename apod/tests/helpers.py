from __future__ import annotations

from datetime import date
from typing import Any
from unittest.mock import MagicMock

from apod.models import AstronomyPicture

IMAGE_NASA_PAYLOAD: dict[str, Any] = {
    "date": "2024-01-01",
    "title": "NGC 1234: A Nearby Galaxy",
    "explanation": (
        "NGC 1234 is a spiral galaxy. This image shows dust lanes "
        "and star-forming regions."
    ),
    "url": "https://apod.nasa.gov/apod/image/galaxy.jpg",
    "hdurl": "https://apod.nasa.gov/apod/image/galaxy_hd.jpg",
    "media_type": "image",
    "service_version": "v1",
    "copyright": "Example Observer",
    "resource": {"type": "image", "extra": "preserve-me"},
}

VIDEO_NASA_PAYLOAD: dict[str, Any] = {
    "date": "2024-02-01",
    "title": "A Solar Flare Video",
    "explanation": "A video of a solar flare captured by an observatory.",
    "url": "https://www.youtube.com/embed/example",
    "media_type": "video",
    "service_version": "v1",
    "thumbnail_url": "https://img.youtube.com/vi/example/0.jpg",
}

WIKI_SEARCH_PAYLOAD: dict[str, Any] = {
    "query": {
        "searchinfo": {"totalhits": 10},
        "search": [
            {
                "ns": 0,
                "title": "Spiral galaxy",
                "pageid": 42481,
                "snippet": "A spiral galaxy is a type of galaxy.",
            }
        ],
    }
}

WIKI_EXTRACT_PAYLOAD: dict[str, Any] = {
    "query": {
        "pages": [
            {
                "pageid": 42481,
                "title": "Spiral galaxy",
                "extract": "A spiral galaxy is a type of galaxy characterized by a spiral structure.",
                "fullurl": "https://en.wikipedia.org/wiki/Spiral_galaxy",
                "canonicalurl": "https://en.wikipedia.org/wiki/Spiral_galaxy",
            }
        ]
    }
}

WIKI_SUCCESS_PAYLOAD: dict[str, Any] = {
    "source": "Wikipedia",
    "query": "NGC 1234: A Nearby Galaxy",
    "page_title": "Spiral galaxy",
    "summary": "A spiral galaxy is a type of galaxy characterized by a spiral structure.",
    "page_url": "https://en.wikipedia.org/wiki/Spiral_galaxy",
    "page_id": 42481,
    "search_result_count": 10,
}


def json_response(payload: Any, status_code: int = 200) -> MagicMock:
    response = MagicMock()
    response.status_code = status_code
    response.json.return_value = payload
    return response


def make_picture(**overrides: Any) -> AstronomyPicture:
    payload = dict(IMAGE_NASA_PAYLOAD)
    defaults = {
        "apod_date": date(2024, 1, 1),
        "title": payload["title"],
        "explanation": payload["explanation"],
        "media_type": payload["media_type"],
        "nasa_url": payload["url"],
        "nasa_hdurl": payload.get("hdurl"),
        "copyright": payload.get("copyright"),
        "service_version": payload.get("service_version"),
        "nasa_payload": payload,
        "supplemental_payload": dict(WIKI_SUCCESS_PAYLOAD),
        "supplemental_source": "Wikipedia",
    }
    defaults.update(overrides)
    return AstronomyPicture.objects.create(**defaults)
