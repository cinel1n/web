"""Проверка на настоящей PostgreSQL (на SQLite пропускается)."""
from concurrent.futures import ThreadPoolExecutor

from django.contrib.auth.models import User
from django.db import connection
from django.test import TransactionTestCase, skipUnlessDBFeature

from shop.container import order_service
from shop.errors import Conflict
from shop.models import Order, Product


@skipUnlessDBFeature("has_select_for_update")
class ConcurrencyTests(TransactionTestCase):
    def test_last_item_is_sold_once(self):
        user = User.objects.create_user("anna", "anna@example.com", "strong-pass-123")
        product = Product.objects.create(owner=user, name="Чай", price=100, stock=1)

        def buy(_):
            try:
                order_service.create(user, [{"product_id": product.id, "quantity": 1}])
                return True
            except Conflict:
                return False
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(buy, range(5)))

        self.assertEqual(results.count(True), 1)
        self.assertEqual(Order.objects.count(), 1)
