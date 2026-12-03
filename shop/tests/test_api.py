"""Integration-тесты API: настоящие маршруты и БД."""
from django.contrib.auth.models import User
from django.core import mail
from django.core.cache import cache
from django.db import connection
from django.test.utils import CaptureQueriesContext
from rest_framework.test import APITestCase

from shop.models import Order, Product
from shop.tasks import send_order_email


class ApiTestCase(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("anna", "anna@example.com", "strong-pass-123")
        self.other = User.objects.create_user("boris", "boris@example.com", "strong-pass-123")
        self.product = Product.objects.create(owner=self.user, name="Чай", price="100.00", stock=10)
        self.client.force_authenticate(self.user)

    def order(self, quantity=1):
        data = {"items": [{"product_id": self.product.id, "quantity": quantity}]}
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.post("/api/orders", data, format="json")


class ProductApiTests(ApiTestCase):
    def test_create(self):
        response = self.client.post("/api/products", {"name": "Кофе", "price": "250", "stock": 3}, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["owner_id"], self.user.id)

    def test_validation_error(self):
        response = self.client.post("/api/products", {"name": "К", "price": "-1", "stock": -5}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(set(response.data["error"]["details"]), {"name", "price", "stock"})

    def test_anonymous_cannot_create(self):
        self.client = self.client_class()
        self.assertEqual(self.client.post("/api/products", {}, format="json").status_code, 401)

    def test_stale_version(self):
        url = f"/api/products/{self.product.id}"
        data = {"name": "Чай", "price": "120", "stock": 10, "version": 1}
        self.assertEqual(self.client.put(url, data, format="json").status_code, 200)
        self.assertEqual(self.client.put(url, data, format="json").status_code, 409)

    def test_update_invalidates_cache(self):
        url = f"/api/products/{self.product.id}"
        self.client.get(url)
        data = {"name": "Чай", "price": "120", "stock": 10, "version": 1}
        with self.captureOnCommitCallbacks(execute=True):
            self.client.put(url, data, format="json")
        self.assertEqual(self.client.get(url).data["price"], "120.00")

    def test_foreign_product(self):
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.delete(f"/api/products/{self.product.id}").status_code, 403)

    def test_delete(self):
        self.assertEqual(self.client.delete(f"/api/products/{self.product.id}").status_code, 204)
        self.assertEqual(self.client.get(f"/api/products/{self.product.id}").status_code, 404)

    def test_sql_injection_is_just_text(self):
        response = self.client.get("/api/products", {"search": "' OR 1=1 --"})
        self.assertEqual(response.data["count"], 0)

    def test_request_id(self):
        response = self.client.get("/api/products/999", headers={"X-Request-ID": "abc-123"})
        self.assertEqual(response["X-Request-ID"], "abc-123")
        self.assertEqual(response.data["error"]["request_id"], "abc-123")


class OrderApiTests(ApiTestCase):
    def test_create_changes_stock_and_sends_email(self):
        response = self.order(3)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["total"], "300.00")
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 7)
        self.assertEqual(len(mail.outbox), 1)

    def test_email_is_sent_once(self):
        order_id = self.order().data["id"]
        self.assertFalse(send_order_email(order_id))
        self.assertEqual(len(mail.outbox), 1)

    def test_not_enough_stock(self):
        self.assertEqual(self.order(11).status_code, 409)
        self.assertFalse(Order.objects.exists())

    def test_cancel_returns_stock_once(self):
        url = f"/api/orders/{self.order(4).data['id']}/cancel"
        self.assertEqual(self.client.post(url).status_code, 200)
        self.assertEqual(self.client.post(url).status_code, 409)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 10)

    def test_foreign_order_is_hidden(self):
        order_id = self.order().data["id"]
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(f"/api/orders/{order_id}").status_code, 404)

    def test_no_n_plus_one(self):
        def count_queries():
            with CaptureQueriesContext(connection) as queries:
                self.client.get("/api/orders")
            return len(queries)

        self.order()
        one = count_queries()
        self.order()
        self.order()
        self.assertEqual(count_queries(), one)


class AuthApiTests(APITestCase):
    def test_register_login_profile(self):
        user = {"username": "vera", "email": "vera@example.com", "password": "strong-pass-123"}
        self.assertEqual(self.client.post("/api/auth/register", user, format="json").status_code, 201)
        tokens = self.client.post("/api/auth/login", user, format="json").data
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {tokens['access']}")
        response = self.client.patch("/api/me", {"phone": "+79001234567"}, format="json")
        self.assertEqual(response.data["phone"], "+79001234567")

    def test_weak_password(self):
        user = {"username": "vera", "email": "vera@example.com", "password": "123"}
        self.assertEqual(self.client.post("/api/auth/register", user, format="json").status_code, 400)
