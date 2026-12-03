from django.contrib.auth.models import User
from django.db.models import F

from .models import Order, OrderItem, Product, Profile


class ProductRepository:
    def all(self):
        return Product.objects.all()

    def get(self, pk):
        return Product.objects.filter(pk=pk).first()

    def search(self, text):
        # сырой SQL с параметром: ввод пользователя не склеивается с запросом
        sql = "SELECT * FROM shop_product WHERE LOWER(name) LIKE LOWER(%s) ORDER BY id LIMIT 50"
        return list(Product.objects.raw(sql, [f"%{text}%"]))

    def name_exists(self, name, exclude_id=None):
        return Product.objects.filter(name=name).exclude(pk=exclude_id).exists()

    def create(self, **data):
        return Product.objects.create(**data)

    def update(self, pk, version, data):
        """Оптимистичная блокировка: обновляем, только если версия не изменилась."""
        return Product.objects.filter(pk=pk, version=version).update(**data, version=F("version") + 1) == 1

    def lock(self, ids):
        """SELECT ... FOR UPDATE. Сортировка по id защищает от взаимных блокировок."""
        return {p.id: p for p in Product.objects.select_for_update().filter(id__in=ids).order_by("id")}

    def change_stock(self, product, delta):
        product.stock += delta
        product.version += 1
        product.save(update_fields=["stock", "version"])

    def has_orders(self, product):
        return product.order_items.exists()

    def delete(self, product):
        product.delete()


class OrderRepository:
    def for_user(self, user_id):
        # без prefetch_related было бы N+1 запросов
        return Order.objects.filter(user_id=user_id).prefetch_related("items__product")

    def get(self, pk, user_id):
        return self.for_user(user_id).filter(pk=pk).first()

    def lock(self, pk, user_id):
        return Order.objects.select_for_update().filter(pk=pk, user_id=user_id).first()

    def create(self, user_id):
        return Order.objects.create(user_id=user_id)

    def add_items(self, order, lines):
        OrderItem.objects.bulk_create(
            OrderItem(order=order, product=product, quantity=qty, price=product.price) for product, qty in lines
        )

    def items(self, order):
        return list(order.items.all())

    def save(self, order):
        order.save()


class UserRepository:
    def exists(self, username):
        return User.objects.filter(username__iexact=username).exists()

    def create(self, **data):
        return User.objects.create_user(**data)

    def profile(self, user):
        return Profile.objects.get_or_create(user=user)[0]

    def save_profile(self, profile):
        profile.save()
