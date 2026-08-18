from __future__ import annotations

from datetime import date, timedelta
from unittest.mock import patch

import requests
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apod.models import AstronomyPicture
from apod.tests.helpers import (
    IMAGE_NASA_PAYLOAD,
    VIDEO_NASA_PAYLOAD,
    WIKI_EXTRACT_PAYLOAD,
    WIKI_SEARCH_PAYLOAD,
    json_response,
)

NASA_GET = "apod.services.nasa.http.get"
WIKI_GET = "apod.services.wikipedia.http.get"


class AstronomyPictureAPITests(TestCase):
    def setUp(self) -> None:
        self.client = APIClient()

    def _mock_success(
        self,
        mock_nasa_get,
        mock_wiki_get,
        nasa_payload=None,
    ) -> None:
        mock_nasa_get.return_value = json_response(nasa_payload or IMAGE_NASA_PAYLOAD)
        mock_wiki_get.side_effect = [
            json_response(WIKI_SEARCH_PAYLOAD),
            json_response(WIKI_EXTRACT_PAYLOAD),
        ]

    @patch(WIKI_GET)
    @patch(NASA_GET)
    def test_valid_explicit_date_returns_200(self, mock_nasa_get, mock_wiki_get):
        self._mock_success(mock_nasa_get, mock_wiki_get)

        response = self.client.get("/api/apod/", {"date": "2024-01-01"})

        self.assertEqual(response.status_code, 200)
        mock_nasa_get.assert_called_once()
        params = mock_nasa_get.call_args.kwargs["params"]
        self.assertEqual(params["date"], "2024-01-01")
        self.assertNotIn("DEMO_KEY", response.content.decode())

    @patch(WIKI_GET)
    @patch(NASA_GET)
    def test_request_without_date_returns_200(self, mock_nasa_get, mock_wiki_get):
        self._mock_success(mock_nasa_get, mock_wiki_get)

        response = self.client.get("/api/apod/")

        self.assertEqual(response.status_code, 200)
        params = mock_nasa_get.call_args.kwargs["params"]
        self.assertNotIn("date", params)

    @patch(WIKI_GET)
    @patch(NASA_GET)
    def test_response_contains_required_fields(self, mock_nasa_get, mock_wiki_get):
        self._mock_success(mock_nasa_get, mock_wiki_get)

        response = self.client.get("/api/apod/", {"date": "2024-01-01"})
        body = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertIn("media_url", body)
        self.assertIn("nasa", body)
        self.assertIn("supplemental", body)
        self.assertIn("cached", body)
        self.assertEqual(body["nasa"], IMAGE_NASA_PAYLOAD)
        self.assertEqual(body["nasa"]["resource"], {"type": "image", "extra": "preserve-me"})
        self.assertEqual(body["cached"], False)

    def test_malformed_date_returns_400(self):
        response = self.client.get("/api/apod/", {"date": "01-01-2024"})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "invalid_date")

    def test_impossible_calendar_date_returns_400(self):
        response = self.client.get("/api/apod/", {"date": "2024-02-30"})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "invalid_date")

    def test_date_before_apod_start_returns_400(self):
        response = self.client.get("/api/apod/", {"date": "1995-06-15"})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "unsupported_date")

    def test_future_date_returns_400(self):
        future = timezone.localdate() + timedelta(days=1)

        response = self.client.get("/api/apod/", {"date": future.isoformat()})

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "future_date")

    @patch(WIKI_GET)
    @patch(NASA_GET)
    def test_image_response_prefers_hdurl(self, mock_nasa_get, mock_wiki_get):
        self._mock_success(mock_nasa_get, mock_wiki_get)

        response = self.client.get("/api/apod/", {"date": "2024-01-01"})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["media_url"],
            IMAGE_NASA_PAYLOAD["hdurl"],
        )

    @patch(WIKI_GET)
    @patch(NASA_GET)
    def test_video_response_works_without_hdurl(self, mock_nasa_get, mock_wiki_get):
        self._mock_success(mock_nasa_get, mock_wiki_get, nasa_payload=VIDEO_NASA_PAYLOAD)

        response = self.client.get("/api/apod/", {"date": "2024-02-01"})
        body = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["media_url"], VIDEO_NASA_PAYLOAD["url"])
        self.assertEqual(body["nasa"]["media_type"], "video")
        self.assertNotIn("hdurl", body["nasa"])

    @patch(NASA_GET, side_effect=requests.Timeout)
    def test_nasa_timeout_returns_502(self, _mock_nasa_get):
        response = self.client.get("/api/apod/", {"date": "2024-01-01"})

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"]["code"], "nasa_timeout")

    @patch(NASA_GET, side_effect=requests.ConnectionError("connection failed"))
    def test_nasa_connection_error_returns_502(self, _mock_nasa_get):
        response = self.client.get("/api/apod/", {"date": "2024-01-01"})

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"]["code"], "nasa_connection_error")

    @patch(NASA_GET)
    def test_nasa_non_success_returns_502(self, mock_nasa_get):
        mock_nasa_get.return_value = json_response({"error": "unavailable"}, status_code=500)

        response = self.client.get("/api/apod/", {"date": "2024-01-01"})

        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json()["error"]["code"], "nasa_http_error")

    @patch(WIKI_GET)
    @patch(NASA_GET)
    def test_wikipedia_success_is_persisted_and_returned(
        self, mock_nasa_get, mock_wiki_get
    ):
        self._mock_success(mock_nasa_get, mock_wiki_get)

        response = self.client.get("/api/apod/", {"date": "2024-01-01"})
        body = response.json()
        record = AstronomyPicture.objects.get(apod_date=date(2024, 1, 1))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["supplemental"]["source"], "Wikipedia")
        self.assertEqual(body["supplemental"]["page_title"], "Spiral galaxy")
        self.assertEqual(
            body["supplemental"]["summary"],
            "A spiral galaxy is a type of galaxy characterized by a spiral structure.",
        )
        self.assertEqual(record.supplemental_payload, body["supplemental"])
        self.assertEqual(record.supplemental_source, "Wikipedia")

    @patch(WIKI_GET, side_effect=requests.Timeout)
    @patch(NASA_GET)
    def test_wikipedia_failure_still_returns_nasa_data(
        self, mock_nasa_get, _mock_wiki_get
    ):
        mock_nasa_get.return_value = json_response(IMAGE_NASA_PAYLOAD)

        response = self.client.get("/api/apod/", {"date": "2024-01-01"})
        body = response.json()
        record = AstronomyPicture.objects.get(apod_date=date(2024, 1, 1))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(body["nasa"], IMAGE_NASA_PAYLOAD)
        self.assertIsNone(body["supplemental"]["summary"])
        self.assertEqual(body["supplemental"]["error"]["code"], "wikipedia_unavailable")
        self.assertEqual(record.nasa_payload, IMAGE_NASA_PAYLOAD)
        self.assertEqual(
            record.supplemental_payload["error"]["code"],
            "wikipedia_unavailable",
        )

    @patch(WIKI_GET)
    @patch(NASA_GET)
    def test_second_explicit_date_request_uses_cache(
        self, mock_nasa_get, mock_wiki_get
    ):
        self._mock_success(mock_nasa_get, mock_wiki_get)

        first = self.client.get("/api/apod/", {"date": "2024-01-01"})
        second = self.client.get("/api/apod/", {"date": "2024-01-01"})

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)
        self.assertFalse(first.json()["cached"])
        self.assertTrue(second.json()["cached"])
        self.assertEqual(second.json()["nasa"], IMAGE_NASA_PAYLOAD)
        self.assertEqual(mock_nasa_get.call_count, 1)
        self.assertEqual(mock_wiki_get.call_count, 2)

    @patch(WIKI_GET)
    @patch(NASA_GET)
    def test_complete_nasa_payload_is_persisted(self, mock_nasa_get, mock_wiki_get):
        self._mock_success(mock_nasa_get, mock_wiki_get)

        response = self.client.get("/api/apod/", {"date": "2024-01-01"})
        record = AstronomyPicture.objects.get(apod_date=date(2024, 1, 1))

        self.assertEqual(record.nasa_payload, IMAGE_NASA_PAYLOAD)
        self.assertEqual(
            record.nasa_payload["resource"]["extra"],
            "preserve-me",
        )
        self.assertEqual(response.json()["nasa"]["resource"]["extra"], "preserve-me")
