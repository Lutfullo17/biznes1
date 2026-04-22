import json
from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.utils import timezone
from django.db.models import F, Sum, Value, DecimalField
from django.db.models.functions import Coalesce
from unicodedata import category

from .models import Sale, SaleItem, Debt, Transaction
from products.models import ProductVariant, Product
from django.contrib import messages
from django.contrib.auth.decorators import login_required


@login_required
def sale_detail(request, pk):
    sale = get_object_or_404(
        Sale.objects.select_related('seller', 'debt_detail')
        .prefetch_related('items__product_variant__product'),
        pk=pk
    )
    return render(request, 'sales/sale_detail.html', {'sale': sale})


@login_required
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
    recent_sales = Sale.objects.select_related('seller', 'debt_detail').order_by('-date')[:5]
    debts = Debt.objects.select_related('sale').order_by('-sale__date')[:5]
    return render(request, 'sales/dashboard.html', {
        'sales_count': sales_count,
        'today_income': today_income,
        'total_debt': total_debt,
        'stock_balance': stock_balance,
        'products_count': products_count,
        'transactions': transactions,
        'recent_sales': recent_sales,
        'debts': debts,
    })

def sale_list(request):
    sales = Sale.objects.all().order_by('-date').select_related('seller', 'debt_detail')
    return render(request, 'sales/sale_list.html', {'sales': sales})


@login_required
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
            if sale_type == 'debt' and not client_name:
                return JsonResponse({'error': "Nasiya uchun mijoz ismi kiritilishi shart"}, status=400)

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
                    raise ValueError(
                        f"{variant.product.name} ({variant.color}) uchun "
                        f"omborda yetarli mahsulot yo'q. "
                        f"Mavjud: {variant.quantity}"
                    )
                SaleItem.objects.create(
                    sale=sale,
                    product_variant=variant,
                    quantity=quantity,
                    sell_price=item['price'],
                )
                ProductVariant.objects.filter(pk=variant.pk).update(
                    quantity=F('quantity') - quantity
                )

            if sale_type == 'debt':
                paid = float(paid_amount) if paid_amount else 0
                Debt.objects.create(
                    sale=sale,
                    client_name=client_name,
                    phone=phone,
                    total_amount=total_price,
                    paid_amount=paid,
                )

            return JsonResponse({'success': True, 'sale_id': sale.id})

        except ValueError as e:
            return JsonResponse({'error': str(e)}, status=400)
        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)

    products = Product.objects.prefetch_related('variants').filter(variants__quantity__gt=0).distinct()
    return render(request, 'sales/sale_create.html', {'products': products})




def debt_list(request):
    debts = Debt.objects.select_related('sale_seller').order_by('-sale__date')
    return render(request, 'sales/debt_list.html', {'debts':debts})



@login_required
@transaction.atomic
def debt_pay(request, pk):
    debt = get_object_or_404(Debt, pk=pk)
    remining = debt.total_amount - debt.paid_amount
    if request.method == 'POST':
        try:
            amount = float(request.POST.get('amount', 0))
            if amount <= 0:
                raise ValueError("To'lov 0 dan katta bulish kerak ")
            if amount > float(remining):
                raise ValueError(f"To'lov miqdori qarz qoldig'idan ({remining}) ko'p bo'lishi mumkin emas ")

            debt.paid_amount += amount
            debt.save(update_fields=['paid_amount'])

            Transaction.objects.create(type='income',category='Qarz to\'lovi', amount=amount,  description=f"{debt.client_name} dan qarz to'lovi (Sotuv #{debt.sale_id})",)
            messages.success(request, f"{amount:,.of} so'm qazr to'lovi qabul qilindi.")
            return redirect('debt_list')
        except ValueError as e:
            messages.error(request, str(e))

    return render(request, 'sales/debt_pay.html', {
        'debt': debt,
        'remaining': remining,
    })


@login_required
def transaction_list(request):
    transactions = Transaction.objects.order_by('-date')
    dec0 = Value(0, output_field=DecimalField(max_digits=12, decimal_places=2))
    total_income = transactions.filter(type='income').aggregate(
        t=Coalesce(Sum('amount'), dec0))['t']
    total_expense = transactions.filter(type='expense').aggregate(
        t=Coalesce(Sum('amount'), dec0))['t']
    return render(request, 'sales/transaction_list.html', {
        'transactions': transactions,
        'total_income': total_income,
        'total_expense': total_expense,
        'net': total_income - total_expense,
    })


@login_required
def transaction_create(request):
    if request.method == 'POST':
        t_type = request.POST.get('type')
        category = request.POST.get('category', '').strip()
        amount = request.POST.get('amount')
        description = request.POST.get('description', '').strip()

        try:
            if not category:
                raise ValueError("Kategoriya kiritilishi shart")
            amount = float(amount)
            if amount <= 0:
                raise ValueError("Miqdor 0 dan katta bo'lishi kerak")

            Transaction.objects.create(
                type=t_type,
                category=category,
                amount=amount,
                description=description,
            )
            messages.success(request, "Tranzaksiya muvaffaqiyatli qo'shildi.")
            return redirect('transaction_list')
        except ValueError as e:
            messages.error(request, str(e))

    return render(request, 'sales/transaction_form.html')