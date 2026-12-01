from apps.integrations.tasks import shared_task

from .services import expire_reservations


@shared_task(name="orders.expire_reservations")
def expire_reservations_task():
    return expire_reservations()
