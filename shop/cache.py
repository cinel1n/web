from django.core.cache import cache
from django.db import transaction


class ProductCache:
    ttl = 60

    def get(self, pk):
        return cache.get(f"product:{pk}")

    def set(self, product):
        cache.set(f"product:{product.pk}", product, self.ttl)

    def delete(self, pk):
        # сбрасываем кэш только после успешного коммита
        transaction.on_commit(lambda: cache.delete(f"product:{pk}"))
