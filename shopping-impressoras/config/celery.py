"""Celery é opcional no desenvolvimento (CELERY_TASK_ALWAYS_EAGER=true)."""
import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
app = Celery("shopping")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

# Frequências iniciais (seção 7.2) — hipóteses para o piloto.
app.conf.beat_schedule = {
    "sync-inventory": {"task": "integrations.sync_inventory", "schedule": 120.0},
    "sync-products": {"task": "integrations.sync_products", "schedule": 600.0},
    "sync-sales": {"task": "integrations.sync_sales", "schedule": 300.0},
    "expire-reservations": {"task": "orders.expire_reservations", "schedule": 60.0},
}
