from __future__ import annotations

from datetime import date
from unittest.mock import patch

import requests
from django.test import TestCase

from apod.exceptions import (
    NasaHttpError,
    NasaInvalidResponseError,
    NasaTimeoutError,
)
from apod.services import wikipedia as wikipedia_service
from apod.services.nasa import fetch_apod
from apod.services.wikipedia import fetch_supplemental
from apod.tests.helpers import (
    IMAGE_NASA_PAYLOAD,
    WIKI_EXTRACT_PAYLOAD,
    WIKI_SEARCH_PAYLOAD,
    json_response,
)


class NasaServiceTests(TestCase):
    @patch("apod.services.nasa.http.get")
    def test_fetch_apod_sends_date_and_returns_payload(self, mock_get):
        mock_get.return_value = json_response(IMAGE_NASA_PAYLOAD)

        payload = fetch_apod(date(2024, 1, 1))

        self.assertEqual(payload, IMAGE_NASA_PAYLOAD)
        self.assertEqual(mock_get.call_args.kwargs["params"]["date"], "2024-01-01")
        self.assertIn("timeout", mock_get.call_args.kwargs)

    @patch("apod.services.nasa.http.get")
    def test_fetch_apod_omits_date_when_unspecified(self, mock_get):
        mock_get.return_value = json_response(IMAGE_NASA_PAYLOAD)

        fetch_apod(None)

        self.assertNotIn("date", mock_get.call_args.kwargs["params"])

    @patch("apod.services.nasa.http.get", side_effect=requests.Timeout)
    def test_fetch_apod_timeout(self, _mock_get):
        with self.assertRaises(NasaTimeoutError):
            fetch_apod(date(2024, 1, 1))

    @patch("apod.services.nasa.http.get")
    def test_fetch_apod_http_error(self, mock_get):
        mock_get.return_value = json_response({"msg": "no"}, status_code=403)

        with self.assertRaises(NasaHttpError):
            fetch_apod(date(2024, 1, 1))

    @patch("apod.services.nasa.http.get")
    def test_fetch_apod_incomplete_json(self, mock_get):
        mock_get.return_value = json_response({"title": "Missing most fields"})

        with self.assertRaises(NasaInvalidResponseError):
            fetch_apod(date(2024, 1, 1))


class WikipediaServiceTests(TestCase):
    @patch("apod.services.wikipedia.http.get")
    def test_successful_lookup_uses_title_search(self, mock_get):
        mock_get.side_effect = [
            json_response(WIKI_SEARCH_PAYLOAD),
            json_response(WIKI_EXTRACT_PAYLOAD),
        ]

        result = fetch_supplemental("NGC 1234: A Nearby Galaxy", "A spiral galaxy.")

        self.assertEqual(result["source"], "Wikipedia")
        self.assertEqual(result["page_title"], "Spiral galaxy")
        self.assertEqual(result["page_id"], 42481)
        self.assertIsNone(result.get("error"))
        search_params = mock_get.call_args_list[0].kwargs["params"]
        self.assertEqual(search_params["srsearch"], "NGC 1234: A Nearby Galaxy")
        self.assertIn("User-Agent", wikipedia_service.http.headers)

    @patch("apod.services.wikipedia.http.get")
    def test_fallback_search_uses_explanation_when_title_misses(self, mock_get):
        empty_search = {"query": {"searchinfo": {"totalhits": 0}, "search": []}}
        fallback_search = {
            "query": {
                "searchinfo": {"totalhits": 3},
                "search": [{"title": "Spiral galaxy", "pageid": 42481}],
            }
        }
        mock_get.side_effect = [
            json_response(empty_search),
            json_response(fallback_search),
            json_response(WIKI_EXTRACT_PAYLOAD),
        ]

        result = fetch_supplemental(
            "Unknown APOD Title XYZ",
            "Spiral galaxies contain stars. Additional explanation follows.",
        )

        self.assertEqual(result["page_title"], "Spiral galaxy")
        self.assertEqual(result["fallback_query"], "Spiral galaxies contain stars.")
        self.assertEqual(
            mock_get.call_args_list[1].kwargs["params"]["srsearch"],
            "Spiral galaxies contain stars.",
        )

    @patch("apod.services.wikipedia.http.get", side_effect=requests.Timeout)
    def test_timeout_returns_structured_error(self, _mock_get):
        result = fetch_supplemental("Andromeda", "The Andromeda Galaxy.")

        self.assertEqual(result["source"], "Wikipedia")
        self.assertIsNone(result["summary"])
        self.assertEqual(result["error"]["code"], "wikipedia_unavailable")

    @patch("apod.services.wikipedia.http.get")
    def test_no_results_returns_structured_error(self, mock_get):
        empty_search = {"query": {"searchinfo": {"totalhits": 0}, "search": []}}
        mock_get.return_value = json_response(empty_search)

        result = fetch_supplemental("zzzz-not-an-article", "zzzz-not-an-article either")

        self.assertIsNone(result["summary"])
        self.assertEqual(result["error"]["code"], "no_results")
