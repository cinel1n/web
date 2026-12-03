from django.core.management.base import BaseCommand
from django.db import connection

from shop.models import Order, Product


class Command(BaseCommand):
    help = "Планы выполнения основных запросов"

    def handle(self, *args, **options):
        queries = {
            "Товары дешевле 100": Product.objects.filter(price__lt=100).order_by("price"),
            "Заказы пользователя": Order.objects.filter(user_id=1).order_by("-created_at"),
        }
        extra = {"analyze": True} if connection.vendor == "postgresql" else {}
        for title, queryset in queries.items():
            self.stdout.write(f"\n== {title}\n{queryset.query}\n{queryset.explain(**extra)}")
