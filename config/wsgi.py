"""WSGI config for the NASA APOD service."""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

application = get_wsgi_application()

# Vercel Functions are stateless. Apply migrations on cold start so SQLite in
# /tmp exists before the first request. Docker uses entrypoint.sh instead.
if os.environ.get("VERCEL"):
    from django.core.management import call_command

    call_command("migrate", interactive=False, verbosity=0)
