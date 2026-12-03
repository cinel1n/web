"""Dependency Injection: все зависимости собираются в одном месте."""
from django.db import transaction

from .cache import ProductCache
from .repositories import OrderRepository, ProductRepository, UserRepository
from .services import OrderService, ProductService, UserService
from .tasks import send_order_email


def notify_order_created(order_id):
    # задача уходит в очередь только после коммита транзакции
    transaction.on_commit(lambda: send_order_email.delay(order_id), robust=True)


product_service = ProductService(ProductRepository(), ProductCache())
order_service = OrderService(OrderRepository(), ProductRepository(), ProductCache(), notify_order_created)
user_service = UserService(UserRepository())
