"""WSGI config for CMDBWork project."""

import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "CMDBWork.wsgi")
application = get_wsgi_application()
