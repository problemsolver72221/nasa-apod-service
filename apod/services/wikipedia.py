from __future__ import annotations

import logging
import re
from typing import Any

import requests
from django.conf import settings

logger = logging.getLogger(__name__)

WIKIPEDIA_SOURCE = "Wikipedia"
USER_AGENT = (
    "NasaApodService/1.0 "
    "(take-home evaluation; supplemental lookup for NASA APOD titles)"
)
FALLBACK_WORD_LIMIT = 12
http = requests.Session()
http.headers.update(
    {
        "User-Agent": USER_AGENT,
        "Accept": "application/json",
    }
)


class WikipediaLookupError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


def fetch_supplemental(title: str, explanation: str) -> dict[str, Any]:
    """Look up Wikipedia information for an APOD title.

    Failures return a structured error object instead of raising, so a valid
    NASA response is never discarded.
    """
    query = (title or "").strip()
    try:
        return _lookup(query, explanation)
    except WikipediaLookupError as exc:
        logger.warning("Wikipedia lookup failed (%s)", exc.code)
        return _error_payload(query, exc.code, exc.message)
    except requests.Timeout:
        logger.warning("Wikipedia request timed out")
        return _error_payload(
            query,
            "wikipedia_unavailable",
            "Wikipedia could not be reached.",
        )
    except requests.RequestException:
        logger.warning("Wikipedia request failed to connect")
        return _error_payload(
            query,
            "wikipedia_unavailable",
            "Wikipedia could not be reached.",
        )


def _lookup(query: str, explanation: str) -> dict[str, Any]:
    search_query = query
    results, total_hits = _search(search_query)
    selected = _select_search_result(results)

    fallback_query = ""
    if selected is None:
        fallback_query = _fallback_query(explanation)
        if fallback_query and fallback_query.lower() != search_query.lower():
            search_query = fallback_query
            results, total_hits = _search(search_query)
            selected = _select_search_result(results)

    if selected is None:
        payload = _error_payload(
            query,
            "no_results",
            "No suitable Wikipedia article was found.",
            search_result_count=total_hits,
        )
        if fallback_query:
            payload["fallback_query"] = fallback_query
        return payload

    page = _fetch_extract(selected["pageid"])
    return {
        "source": WIKIPEDIA_SOURCE,
        "query": query,
        "page_title": page.get("title") or selected.get("title"),
        "summary": page.get("extract") or None,
        "page_url": page.get("canonicalurl") or page.get("fullurl"),
        "page_id": page.get("pageid") or selected.get("pageid"),
        "search_result_count": total_hits,
        **({"fallback_query": fallback_query} if fallback_query else {}),
    }


def _search(query: str) -> tuple[list[dict[str, Any]], int]:
    if not query:
        return [], 0

    payload = _wiki_get(
        {
            "action": "query",
            "list": "search",
            "format": "json",
            "formatversion": "2",
            "srsearch": query,
            "srlimit": 5,
        }
    )
    search = payload.get("query", {}).get("search") or []
    total_hits = payload.get("query", {}).get("searchinfo", {}).get("totalhits")
    if total_hits is None:
        total_hits = len(search)
    return search, int(total_hits)


def _select_search_result(results: list[dict[str, Any]]) -> dict[str, Any] | None:
    for item in results:
        title = (item.get("title") or "").strip()
        if not title:
            continue
        if "disambiguation" in title.lower():
            continue
        if item.get("pageid") is None:
            continue
        return item
    return None


def _fetch_extract(page_id: int) -> dict[str, Any]:
    payload = _wiki_get(
        {
            "action": "query",
            "prop": "extracts|info",
            "exintro": 1,
            "explaintext": 1,
            "inprop": "url",
            "pageids": page_id,
            "format": "json",
            "formatversion": "2",
        }
    )
    pages = payload.get("query", {}).get("pages") or []
    if not pages:
        raise WikipediaLookupError(
            "wikipedia_unavailable",
            "Wikipedia did not return article details.",
        )
    page = pages[0]
    if page.get("missing"):
        raise WikipediaLookupError(
            "no_results",
            "No suitable Wikipedia article was found.",
        )
    return page


def _fallback_query(explanation: str) -> str:
    """Deterministic fallback: first sentence, capped at a few words."""
    text = " ".join((explanation or "").split())
    if not text:
        return ""

    match = re.split(r"(?<=[.!?])\s+", text, maxsplit=1)
    sentence = match[0] if match else text
    words = sentence.split()[:FALLBACK_WORD_LIMIT]
    return " ".join(words).strip(" :;-")


def _wiki_get(params: dict[str, Any]) -> dict[str, Any]:
    try:
        response = http.get(
            settings.WIKIPEDIA_API_URL,
            params=params,
            timeout=settings.EXTERNAL_HTTP_TIMEOUT,
        )
    except requests.Timeout as exc:
        raise WikipediaLookupError(
            "wikipedia_unavailable",
            "Wikipedia could not be reached.",
        ) from exc
    except requests.RequestException as exc:
        raise WikipediaLookupError(
            "wikipedia_unavailable",
            "Wikipedia could not be reached.",
        ) from exc

    if not 200 <= response.status_code < 300:
        logger.warning("Wikipedia returned HTTP %s", response.status_code)
        raise WikipediaLookupError(
            "wikipedia_unavailable",
            "Wikipedia returned an unexpected response.",
        )

    try:
        payload = response.json()
    except ValueError as exc:
        raise WikipediaLookupError(
            "wikipedia_unavailable",
            "Wikipedia returned invalid data.",
        ) from exc

    if not isinstance(payload, dict):
        raise WikipediaLookupError(
            "wikipedia_unavailable",
            "Wikipedia returned invalid data.",
        )
    return payload


def _error_payload(
    query: str,
    code: str,
    message: str,
    search_result_count: int = 0,
) -> dict[str, Any]:
    return {
        "source": WIKIPEDIA_SOURCE,
        "query": query,
        "page_title": None,
        "summary": None,
        "page_url": None,
        "page_id": None,
        "search_result_count": search_result_count,
        "error": {
            "code": code,
            "message": message,
        },
    }
