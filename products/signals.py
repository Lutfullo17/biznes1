# Purchase yaratganda stokni signal orqali oshirish saqlanadi.
from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import PurchaseItem


@receiver(post_save, sender=PurchaseItem)
def update_stock_on_purchase(sender, instance, created, **kwargs):
    if created:
        variant = instance.product_variant
        variant.quantity += instance.quantity
        variant.save(update_fields=['quantity'])
