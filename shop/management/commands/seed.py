from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from shop.models import Product


class Command(BaseCommand):
    help = "Тестовые данные: пользователь demo и товары"

    def add_arguments(self, parser):
        parser.add_argument("--count", type=int, default=20)

    def handle(self, *args, count, **options):
        user, created = User.objects.get_or_create(username="demo", defaults={"email": "demo@example.com"})
        if created:
            user.set_password("demo-pass-123")
            user.save()
        Product.objects.bulk_create(
            (Product(owner=user, name=f"Товар {i}", price=10 + i % 500, stock=100) for i in range(1, count + 1)),
            ignore_conflicts=True,
        )
        self.stdout.write("Готово: demo / demo-pass-123")
