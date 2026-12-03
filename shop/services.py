from django.db import transaction

from .errors import Conflict, Forbidden, NotFound
from .models import Order


class ProductService:
    def __init__(self, products, cache):
        self.products = products
        self.cache = cache

    def list(self):
        return self.products.all()

    def search(self, text):
        return self.products.search(text)

    def get(self, pk):
        """Cache-aside: сначала кэш, при промахе БД и запись в кэш."""
        product = self.cache.get(pk)
        if product is None:
            product = self._find(pk)
            self.cache.set(product)
        return product

    def create(self, user, data):
        self._check_name(data["name"])
        return self.products.create(owner_id=user.id, **data)

    def update(self, user, pk, data):
        self._find_own(user, pk)
        self._check_name(data["name"], exclude_id=pk)
        data = dict(data)
        if not self.products.update(pk, data.pop("version"), data):
            raise Conflict("Товар уже изменён, получите актуальную версию")
        self.cache.delete(pk)
        return self._find(pk)

    def delete(self, user, pk):
        product = self._find_own(user, pk)
        if self.products.has_orders(product):
            raise Conflict("Нельзя удалить товар, который есть в заказах")
        self.products.delete(product)
        self.cache.delete(pk)

    def _find(self, pk):
        product = self.products.get(pk)
        if product is None:
            raise NotFound("Товар не найден")
        return product

    def _find_own(self, user, pk):
        product = self._find(pk)
        if product.owner_id != user.id and not user.is_staff:
            raise Forbidden("Изменять товар может только его владелец")
        return product

    def _check_name(self, name, exclude_id=None):
        if self.products.name_exists(name, exclude_id):
            raise Conflict("Товар с таким названием уже есть")


class OrderService:
    def __init__(self, orders, products, cache, notify, atomic=transaction.atomic):
        self.orders = orders
        self.products = products
        self.cache = cache
        self.notify = notify
        self.atomic = atomic

    def list(self, user):
        return self.orders.for_user(user.id)

    def get(self, user, pk):
        order = self.orders.get(pk, user.id)
        if order is None:
            raise NotFound("Заказ не найден")
        return order

    def create(self, user, items):
        with self.atomic():
            locked = self.products.lock([i["product_id"] for i in items])
            lines = []
            for item in items:
                product = locked.get(item["product_id"])
                if product is None:
                    raise NotFound(f"Товар {item['product_id']} не найден")
                if product.stock < item["quantity"]:
                    raise Conflict(f"Недостаточно товара «{product.name}», остаток: {product.stock}")
                lines.append((product, item["quantity"]))

            order = self.orders.create(user.id)
            self.orders.add_items(order, lines)
            for product, qty in lines:
                self.products.change_stock(product, -qty)
                self.cache.delete(product.id)
            order.total = sum(product.price * qty for product, qty in lines)
            self.orders.save(order)
            self.notify(order.id)
        return self.get(user, order.id)

    def cancel(self, user, pk):
        with self.atomic():
            order = self.orders.lock(pk, user.id)
            if order is None:
                raise NotFound("Заказ не найден")
            if order.status != Order.Status.NEW:
                raise Conflict("Заказ уже отменён")
            items = self.orders.items(order)
            locked = self.products.lock([i.product_id for i in items])
            for item in items:
                self.products.change_stock(locked[item.product_id], item.quantity)
                self.cache.delete(item.product_id)
            order.status = Order.Status.CANCELLED
            self.orders.save(order)
        return self.get(user, pk)


class UserService:
    def __init__(self, users):
        self.users = users

    def register(self, data):
        if self.users.exists(data["username"]):
            raise Conflict("Имя пользователя занято")
        return self.users.create(**data)

    def profile(self, user):
        return self.users.profile(user)

    def update_profile(self, user, data):
        profile = self.users.profile(user)
        for field, value in data.items():
            setattr(profile, field, value)
        self.users.save_profile(profile)
        return profile
