from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Sale, SaleItem, Transaction

@receiver(post_save, sender=SaleItem)
def update_stock_on_sale(sender, instance, created, **kwargs):
    if created:
        variant = instance.product_variant
        variant.quantity -= instance.quantity
        variant.save()

@receiver(post_save, sender=Sale)
def create_transaction_on_sale(sender, instance, created, **kwargs):
    if created:
        Transaction.objects.create(
            type='income',
            category='Sotuv',
            amount=instance.total_price,
            description=f"Sotuv #{instance.id} orqali tushum",
        )
