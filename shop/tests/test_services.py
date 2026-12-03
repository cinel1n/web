"""Unit-тесты бизнес-логики: без БД, зависимости заменены моками."""
from contextlib import nullcontext
from decimal import Decimal
from unittest.mock import Mock

from django.test import SimpleTestCase

from shop.errors import Conflict, Forbidden, NotFound
from shop.services import OrderService, ProductService


class ProductServiceTests(SimpleTestCase):
    def setUp(self):
        self.repo, self.cache = Mock(), Mock()
        self.service = ProductService(self.repo, self.cache)
        self.user = Mock(id=1, is_staff=False)

    def test_get_uses_cache(self):
        self.cache.get.return_value = "cached"
        self.assertEqual(self.service.get(1), "cached")
        self.repo.get.assert_not_called()

    def test_get_fills_cache_on_miss(self):
        self.cache.get.return_value = None
        product = self.service.get(1)
        self.cache.set.assert_called_once_with(product)

    def test_missing_product(self):
        self.cache.get.return_value = None
        self.repo.get.return_value = None
        with self.assertRaises(NotFound):
            self.service.get(1)

    def test_duplicate_name(self):
        self.repo.name_exists.return_value = True
        with self.assertRaises(Conflict):
            self.service.create(self.user, {"name": "Чай"})
        self.repo.create.assert_not_called()

    def test_cannot_delete_foreign_product(self):
        self.repo.get.return_value = Mock(owner_id=2)
        with self.assertRaises(Forbidden):
            self.service.delete(self.user, 1)


class OrderServiceTests(SimpleTestCase):
    def setUp(self):
        self.orders, self.products, self.notify = Mock(), Mock(), Mock()
        self.service = OrderService(self.orders, self.products, Mock(), self.notify, atomic=nullcontext)
        self.product = Mock(id=1, stock=5, price=Decimal("10.00"))
        self.products.lock.return_value = {1: self.product}
        self.orders.create.return_value = Mock(id=7)

    def test_order_all_stock(self):
        self.service.create(Mock(id=1), [{"product_id": 1, "quantity": 5}])
        self.products.change_stock.assert_called_once_with(self.product, -5)
        self.notify.assert_called_once_with(7)

    def test_not_enough_stock(self):
        with self.assertRaises(Conflict):
            self.service.create(Mock(id=1), [{"product_id": 1, "quantity": 6}])
        self.orders.create.assert_not_called()
        self.notify.assert_not_called()
