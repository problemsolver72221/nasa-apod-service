from __future__ import annotations

from django.db import models


class AstronomyPicture(models.Model):
    """Persisted NASA APOD entry plus supplemental Wikipedia data."""

    apod_date = models.DateField(unique=True)
    title = models.CharField(max_length=500)
    explanation = models.TextField()
    media_type = models.CharField(max_length=32)
    nasa_url = models.CharField(max_length=2048)
    nasa_hdurl = models.CharField(max_length=2048, blank=True, null=True)
    copyright = models.TextField(blank=True, null=True)
    service_version = models.CharField(max_length=32, blank=True, null=True)
    nasa_payload = models.JSONField()
    supplemental_payload = models.JSONField()
    supplemental_source = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-apod_date",)
        verbose_name = "astronomy picture"
        verbose_name_plural = "astronomy pictures"

    def __str__(self) -> str:
        return f"{self.apod_date}: {self.title}"
