from decimal import Decimal

from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers


class ProductSerializer(serializers.Serializer):
    id = serializers.IntegerField(read_only=True)
    owner_id = serializers.IntegerField(read_only=True)
    name = serializers.CharField(min_length=2, max_length=100)
    description = serializers.CharField(max_length=2000, allow_blank=True, default="")
    price = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))
    stock = serializers.IntegerField(min_value=0, max_value=1_000_000)
    version = serializers.IntegerField(read_only=True)


class ProductUpdateSerializer(ProductSerializer):
    version = serializers.IntegerField(min_value=1)


class OrderItemInputSerializer(serializers.Serializer):
    product_id = serializers.IntegerField(min_value=1, max_value=2**31)
    quantity = serializers.IntegerField(min_value=1, max_value=1000)


class OrderInputSerializer(serializers.Serializer):
    items = OrderItemInputSerializer(many=True, allow_empty=False)

    def validate_items(self, items):
        ids = [item["product_id"] for item in items]
        if len(ids) != len(set(ids)):
            raise serializers.ValidationError("Товары в заказе не должны повторяться")
        return items


class OrderItemSerializer(serializers.Serializer):
    product_id = serializers.IntegerField()
    product_name = serializers.CharField(source="product.name")
    quantity = serializers.IntegerField()
    price = serializers.DecimalField(max_digits=10, decimal_places=2)


class OrderSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    status = serializers.CharField()
    total = serializers.DecimalField(max_digits=14, decimal_places=2)
    created_at = serializers.DateTimeField()
    items = OrderItemSerializer(many=True, source="items.all")


class RegisterSerializer(serializers.Serializer):
    username = serializers.RegexField(r"^[\w.-]+$", min_length=3, max_length=30)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, max_length=128)

    def validate(self, data):
        validate_password(data["password"], User(username=data["username"], email=data["email"]))
        return data


class ProfileSerializer(serializers.Serializer):
    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    phone = serializers.RegexField(r"^\+?\d{7,15}$", required=False, allow_blank=True)
    address = serializers.CharField(max_length=200, required=False, allow_blank=True)
