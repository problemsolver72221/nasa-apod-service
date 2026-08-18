from __future__ import annotations

from datetime import date

from django.db import IntegrityError, transaction
from django.test import TestCase

from apod.models import AstronomyPicture
from apod.tests.helpers import IMAGE_NASA_PAYLOAD, make_picture


class AstronomyPictureModelTests(TestCase):
    def test_apod_date_is_unique(self):
        make_picture(apod_date=date(2024, 1, 1))

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                make_picture(apod_date=date(2024, 1, 1), title="Duplicate")

        self.assertEqual(AstronomyPicture.objects.filter(apod_date=date(2024, 1, 1)).count(), 1)

    def test_complete_nasa_json_is_persisted_without_dropping_extra_fields(self):
        record = make_picture(nasa_payload=IMAGE_NASA_PAYLOAD)
        record.refresh_from_db()

        self.assertEqual(record.nasa_payload, IMAGE_NASA_PAYLOAD)
        self.assertEqual(record.nasa_payload["resource"]["extra"], "preserve-me")
        self.assertEqual(record.nasa_payload["copyright"], "Example Observer")
