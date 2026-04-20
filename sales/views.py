import json
from django.db import transaction
from django.shortcuts import render, redirect
from django.http import JsonResponse
from django.utils import timezone
from django.db.models import F, Sum, Value, DecimalField
from django.db.models.functions import Coalesce
from .models import Sale, SaleItem, Debt, Transaction
from products.models import ProductVariant, Product

def dashboard(request):
    decimal_zero = Value(0, output_field=DecimalField(max_digits=12, decimal_places=2))
    sales_count = Sale.objects.count()
    today = timezone.localdate()
    today_income = Sale.objects.filter(date__date=today).aggregate(
        total=Coalesce(Sum('total_price'), decimal_zero)
    )['total']
    total_debt = Debt.objects.aggregate(
        remaining=Coalesce(Sum(F('total_amount') - F('paid_amount')), decimal_zero)
    )['remaining']
    stock_balance = ProductVariant.objects.aggregate(
        total=Coalesce(Sum('quantity'), Value(0))
    )['total']
    products_count = Product.objects.count()
    transactions = Transaction.objects.order_by('-date')[:10]
    return render(request, 'sales/dashboard.html', {
        'sales_count': sales_count,
        'today_income': today_income,
        'total_debt': total_debt,
        'stock_balance': stock_balance,
        'products_count': products_count,
        'transactions': transactions
    })

def sale_list(request):
    sales = Sale.objects.all().order_by('-date').select_related('seller', 'debt_detail')
    return render(request, 'sales/sale_list.html', {'sales': sales})

@transaction.atomic
def sale_create(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            items = data.get('items', [])
            sale_type = data.get('type', 'cash')
            total_price = data.get('total_price', 0)
            
            # Debt details
            client_name = data.get('client_name', '')
            phone = data.get('phone', '')
            paid_amount = data.get('paid_amount', 0)

            if not items:
                return JsonResponse({'error': 'Savat bo\'sh'}, status=400)

            # Create Sale
            sale = Sale.objects.create(
                seller=request.user,
                total_price=total_price,
                type=sale_type
            )

            # Create SaleItems
            for item in items:
                variant = ProductVariant.objects.get(id=item['variant_id'])
                quantity = int(item['quantity'])
                if quantity <= 0:
                    raise ValueError("Miqdor 0 dan katta bo'lishi kerak")
                if variant.quantity < quantity:
                    raise ValueError(f"{variant.product.name} ({variant.color}) uchun qoldiq yetarli emas")

                SaleItem.objects.create(
                    sale=sale,
                    product_variant=variant,
                    quantity=quantity,
                    sell_price=item['price']
                )
                variant.quantity = F('quantity') - quantity
                variant.save(update_fields=['quantity'])

            # Create Debt if applicable
            if sale_type == 'debt':
                Debt.objects.create(
                    sale=sale,
                    client_name=client_name,
                    phone=phone,
                    total_amount=total_price,
                    paid_amount=paid_amount
                )

            return JsonResponse({'success': True, 'sale_id': sale.id})
        
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=400)

    return render(request, 'sales/sale_create.html')
