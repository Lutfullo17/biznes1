from django.urls import path
from . import views



urlpatterns = [
    path('', views.product_list, name='product_list'),
    path('api/search/', views.search_products, name='search_products'),
]
