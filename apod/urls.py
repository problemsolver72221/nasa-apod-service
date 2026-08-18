from django.urls import path

from apod.views import AstronomyPictureView

urlpatterns = [
    path("", AstronomyPictureView.as_view(), name="apod"),
]
