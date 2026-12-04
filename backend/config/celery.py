"""Celery app. Background jobs (reminders, exports) start in Phase 2."""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("stockpulse")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()
