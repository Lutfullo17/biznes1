from django.db import models
from django.conf import settings
from products.models import ProductVariant


class Sale(models.Model):
    SALE_TYPES = (
        ('cash', 'Naqd'),
        ('debt', 'Nasiya'),
    )
    seller = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    total_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total_profit = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    type = models.CharField(max_length=10, choices=SALE_TYPES, default='cash')
    date = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date']

    def __str__(self):
        return f"Sale {self.id} - {self.get_type_display()} - {self.date.strftime('%Y-%m-%d %H:%M')}"


class SaleItem(models.Model):
    sale = models.ForeignKey(Sale, related_name='items', on_delete=models.CASCADE)
    product_variant = models.ForeignKey(ProductVariant, on_delete=models.CASCADE)
    quantity = models.IntegerField()
    sell_price = models.DecimalField(max_digits=12, decimal_places=2)
    cost_price = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    @property
    def line_total(self):
        return self.sell_price * self.quantity

    @property
    def line_profit(self):
        return (self.sell_price - self.cost_price) * self.quantity

    def __str__(self):
        return f"{self.quantity} x {self.product_variant} @ {self.sell_price}"


class Debt(models.Model):
    sale = models.OneToOneField(Sale, related_name='debt_detail', on_delete=models.CASCADE)
    client_name = models.CharField(max_length=255)
    phone = models.CharField(max_length=20, blank=True, null=True)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2)
    paid_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    @property
    def remaining(self):
        return self.total_amount - self.paid_amount

    @property
    def status(self):
        if self.paid_amount <= 0:
            return 'unpaid'
        if self.paid_amount >= self.total_amount:
            return 'paid'
        return 'partial'

    def __str__(self):
        return f"Debt for {self.client_name} - Sale {self.sale.id}"


class Transaction(models.Model):
    TRANSACTION_TYPES = (
        ('income', 'Kirim'),
        ('expense', 'Chiqim'),
    )
    type = models.CharField(max_length=10, choices=TRANSACTION_TYPES)
    category = models.CharField(max_length=100)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    description = models.TextField(blank=True, null=True)
    date = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date']

    def __str__(self):
        return f"{self.get_type_display()}: {self.amount} ({self.category})"
