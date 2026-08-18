from __future__ import annotations

from django.contrib import admin

from apod.models import AstronomyPicture


@admin.register(AstronomyPicture)
class AstronomyPictureAdmin(admin.ModelAdmin):
    list_display = (
        "apod_date",
        "title",
        "media_type",
        "supplemental_source",
        "updated_at",
    )
    search_fields = ("title", "apod_date")
    readonly_fields = ("created_at", "updated_at", "nasa_payload", "supplemental_payload")
    ordering = ("-apod_date",)
