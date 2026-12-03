from django.urls import path
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from . import views

urlpatterns = [
    path("health", views.HealthView.as_view()),
    path("auth/register", views.RegisterView.as_view()),
    path("auth/login", TokenObtainPairView.as_view()),
    path("auth/refresh", TokenRefreshView.as_view()),
    path("me", views.ProfileView.as_view()),
    path("products", views.ProductListView.as_view()),
    path("products/<int:pk>", views.ProductDetailView.as_view()),
    path("orders", views.OrderListView.as_view()),
    path("orders/<int:pk>", views.OrderDetailView.as_view()),
    path("orders/<int:pk>/cancel", views.OrderCancelView.as_view()),
]
