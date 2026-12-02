import os

from celery import Celery

# Production overrides this through the environment.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("nexus")

# Every Celery setting lives in Django settings, prefixed with CELERY_.
app.config_from_object("django.conf:settings", namespace="CELERY")

# Finds the tasks.py module of every installed app.
app.autodiscover_tasks()
