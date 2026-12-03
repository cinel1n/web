from celery import shared_task
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from .models import Order


@shared_task(autoretry_for=(OSError,), retry_backoff=True, max_retries=5, acks_late=True)
def send_order_email(order_id):
    """Идемпотентный обработчик: повторный запуск не отправляет второе письмо."""
    with transaction.atomic():
        order = Order.objects.select_for_update().filter(pk=order_id).first()
        if order is None or order.email_sent_at:
            return False
        send_mail(f"Заказ №{order.id}", f"Сумма заказа: {order.total}", "shop@example.com", [order.user.email])
        order.email_sent_at = timezone.now()
        order.save(update_fields=["email_sent_at"])
    return True
