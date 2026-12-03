"""Handlers: разбирают запрос, вызывают сервис, формируют ответ."""
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework.pagination import LimitOffsetPagination
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response
from rest_framework.views import APIView

from .container import order_service, product_service, user_service
from .serializers import (
    OrderInputSerializer,
    OrderSerializer,
    ProductSerializer,
    ProductUpdateSerializer,
    ProfileSerializer,
    RegisterSerializer,
)


def validated(serializer_class, request, **kwargs):
    serializer = serializer_class(data=request.data, **kwargs)
    serializer.is_valid(raise_exception=True)
    return serializer.validated_data


def paginated(request, items, serializer_class):
    paginator = LimitOffsetPagination()
    paginator.default_limit = 20
    paginator.max_limit = 100
    page = paginator.paginate_queryset(items, request)
    return paginator.get_paginated_response(serializer_class(page, many=True).data)


class HealthView(APIView):
    @extend_schema(responses={200: dict})
    def get(self, request):
        return Response({"status": "ok"})


class ProductListView(APIView):
    permission_classes = [IsAuthenticatedOrReadOnly]

    @extend_schema(parameters=[OpenApiParameter("search", str)], responses=ProductSerializer(many=True))
    def get(self, request):
        text = request.query_params.get("search", "")[:100]
        items = product_service.search(text) if text else product_service.list()
        return paginated(request, items, ProductSerializer)

    @extend_schema(request=ProductSerializer, responses={201: ProductSerializer})
    def post(self, request):
        product = product_service.create(request.user, validated(ProductSerializer, request))
        headers = {"Location": f"/api/products/{product.id}"}
        return Response(ProductSerializer(product).data, status=201, headers=headers)


class ProductDetailView(APIView):
    permission_classes = [IsAuthenticatedOrReadOnly]

    @extend_schema(responses=ProductSerializer)
    def get(self, request, pk):
        return Response(ProductSerializer(product_service.get(pk)).data)

    @extend_schema(request=ProductUpdateSerializer, responses=ProductSerializer)
    def put(self, request, pk):
        product = product_service.update(request.user, pk, validated(ProductUpdateSerializer, request))
        return Response(ProductSerializer(product).data)

    @extend_schema(responses={204: None})
    def delete(self, request, pk):
        product_service.delete(request.user, pk)
        return Response(status=204)


class OrderListView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OrderSerializer(many=True))
    def get(self, request):
        return paginated(request, order_service.list(request.user), OrderSerializer)

    @extend_schema(request=OrderInputSerializer, responses={201: OrderSerializer})
    def post(self, request):
        data = validated(OrderInputSerializer, request)
        order = order_service.create(request.user, data["items"])
        return Response(OrderSerializer(order).data, status=201)


class OrderDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=OrderSerializer)
    def get(self, request, pk):
        return Response(OrderSerializer(order_service.get(request.user, pk)).data)


class OrderCancelView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(request=None, responses=OrderSerializer)
    def post(self, request, pk):
        return Response(OrderSerializer(order_service.cancel(request.user, pk)).data)


class RegisterView(APIView):
    authentication_classes = []

    @extend_schema(request=RegisterSerializer, responses={201: RegisterSerializer})
    def post(self, request):
        user = user_service.register(validated(RegisterSerializer, request))
        return Response(RegisterSerializer(user).data, status=201)


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=ProfileSerializer)
    def get(self, request):
        return Response(ProfileSerializer(user_service.profile(request.user)).data)

    @extend_schema(request=ProfileSerializer, responses=ProfileSerializer)
    def patch(self, request):
        data = validated(ProfileSerializer, request, partial=True)
        return Response(ProfileSerializer(user_service.update_profile(request.user, data)).data)
