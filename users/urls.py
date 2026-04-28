from django.urls import path
from .views import (
    register_view, login_view, logout_view,
    switch_to_admin, switch_to_seller,
)

urlpatterns = [
    path("register/", register_view, name="register"),
    path("", login_view, name="login"),
    path("logout/", logout_view, name="logout"),
    path("switch/admin/", switch_to_admin, name="switch_to_admin"),
    path("switch/seller/", switch_to_seller, name="switch_to_seller"),
]
