"""Tarefas agendadas. Funcionam com Celery (se instalado) ou chamadas diretamente."""
import logging

from .sisprinter.services import run_sync
from .sisprinter.services.runner import AlreadyRunning

log = logging.getLogger("integrations")

try:
    from celery import shared_task
except ImportError:  # Celery é opcional em desenvolvimento
    def shared_task(*a, **kw):
        def deco(fn):
            fn.delay = fn
            return fn
        return deco


def _sync(entity):
    try:
        return run_sync(entity, trigger="schedule").id
    except AlreadyRunning:
        log.info("Sincronização %s já em execução; ignorada", entity)


@shared_task(name="integrations.sync_products", autoretry_for=(Exception,), retry_backoff=True, retry_jitter=True, max_retries=5)
def sync_products_task():
    return _sync("products")


@shared_task(name="integrations.sync_inventory", autoretry_for=(Exception,), retry_backoff=True, retry_jitter=True, max_retries=5)
def sync_inventory_task():
    return _sync("inventory")


@shared_task(name="integrations.sync_sales", autoretry_for=(Exception,), retry_backoff=True, retry_jitter=True, max_retries=5)
def sync_sales_task():
    return _sync("sales")
