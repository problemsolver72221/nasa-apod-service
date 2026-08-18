from __future__ import annotations

from rest_framework.response import Response
from rest_framework.views import APIView

from apod.dates import parse_optional_date
from apod.services.apod import retrieve_astronomy_picture


class AstronomyPictureView(APIView):
    """GET /api/apod/ with an optional ISO date query parameter."""

    def get(self, request) -> Response:
        requested_date = parse_optional_date(request.query_params.get("date"))
        payload = retrieve_astronomy_picture(requested_date)
        return Response(payload)
