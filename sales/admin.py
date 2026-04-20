from django.contrib import admin
from .models import Sale, SaleItem, Debt, Transaction

class SaleItemInline(admin.TabularInline):
    model = SaleItem
    extra = 1

class DebtInline(admin.StackedInline):
    model = Debt
    can_delete = False
    verbose_name_plural = 'Debt Details'

@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ('id', 'seller', 'total_price', 'type', 'date')
    list_filter = ('type', 'date', 'seller')
    inlines = [SaleItemInline, DebtInline]

@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ('type', 'category', 'amount', 'date')
    list_filter = ('type', 'category', 'date')
