"""WSGI-точка входа для Gunicorn."""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "tapsite.settings")
application = get_wsgi_application()
