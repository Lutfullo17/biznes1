from django.urls import path
from . import views

urlpatterns = [
    path('dashboard/',            views.dashboard,          name='dashboard'),
    path('list/',                 views.sale_list,          name='sale_list'),
    path('<int:pk>/',             views.sale_detail,        name='sale_detail'),
    path('create/',               views.sale_create,        name='sale_create'),
    path('debts/',                views.debt_list,          name='debt_list'),
    path('debts/<int:pk>/pay/',   views.debt_pay,           name='debt_pay'),
    path('transactions/',         views.transaction_list,   name='transaction_list'),
    path('transactions/add/',     views.transaction_create, name='transaction_create'),
    path('reports/',              views.reports,            name='reports'),
]
