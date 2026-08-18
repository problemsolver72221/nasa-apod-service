"""Root URL configuration."""

from django.http import JsonResponse
from django.contrib import admin
from django.urls import include, path


def root(_request):
    return JsonResponse(
        {
            "service": "NASA Astronomy Picture of the Day API",
            "endpoint": "/api/apod/",
            "optional_query": "date=YYYY-MM-DD",
            "examples": ["/api/apod/", "/api/apod/?date=2024-01-01"],
        }
    )


urlpatterns = [
    path("", root, name="root"),
    path("admin/", admin.site.urls),
    path("api/apod/", include("apod.urls")),
]
