from django.contrib import admin
from django.urls import path, include
from django.views.generic import RedirectView

urlpatterns = [
    path('admin/', admin.site.urls),
    path('users/', include('users.urls')),
    path('products/', include('products.urls')),
    path('sales/', include('sales.urls')),
    path('', RedirectView.as_view(pattern_name='sales:dashboard'), name='home'),
]
