import json
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.utils import timezone
from django.db.models import F, Sum, Value, DecimalField, Count
from django.db.models.functions import Coalesce, TruncDate, TruncMonth
from django.contrib import messages
from django.contrib.auth.decorators import login_required

from .models import Sale, SaleItem, Debt, Transaction
from products.models import ProductVariant, Product
from users.decorators import admin_required


DEC0 = Value(0, output_field=DecimalField(max_digits=14, decimal_places=2))


def _to_decimal(value, default='0'):
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError):
        return Decimal(default)


@login_required
def sale_detail(request, pk):
    qs = Sale.objects.select_related('seller').prefetch_related(
        'items__product_variant__product'
    )
    if not request.user.is_admin or request.session.get('current_role') == 'seller':
        qs = qs.filter(seller=request.user)
    sale = get_object_or_404(qs, pk=pk)
    debt = getattr(sale, 'debt_detail', None)
    return render(request, 'sales/sale_detail.html', {'sale': sale, 'debt': debt})


@login_required
def dashboard(request):
    today = timezone.localdate()
    role = request.session.get('current_role') or ('admin' if request.user.is_admin else 'seller')

    # Sotuvchi paneli — faqat o'z statistikasi
    if role == 'seller':
        my_sales = Sale.objects.filter(seller=request.user)
        today_income = my_sales.filter(date__date=today).aggregate(
            t=Coalesce(Sum('total_price'), DEC0))['t']
        today_profit = my_sales.filter(date__date=today).aggregate(
            t=Coalesce(Sum('total_profit'), DEC0))['t']
        my_debts = Debt.objects.filter(sale__seller=request.user).aggregate(
            r=Coalesce(Sum(F('total_amount') - F('paid_amount')), DEC0))['r']
        recent_sales = my_sales.select_related('debt_detail').order_by('-date')[:8]
        return render(request, 'sales/dashboard.html', {
            'role': 'seller',
            'today_income': today_income,
            'today_profit': today_profit,
            'my_debts': my_debts,
            'today_count': my_sales.filter(date__date=today).count(),
            'recent_sales': recent_sales,
        })

    # Admin paneli
    sales_count = Sale.objects.count()
    today_income = Sale.objects.filter(date__date=today).aggregate(
        t=Coalesce(Sum('total_price'), DEC0))['t']
    today_profit = Sale.objects.filter(date__date=today).aggregate(
        t=Coalesce(Sum('total_profit'), DEC0))['t']
    total_debt = Debt.objects.aggregate(
        r=Coalesce(Sum(F('total_amount') - F('paid_amount')), DEC0))['r']
    stock_balance = ProductVariant.objects.aggregate(
        total=Coalesce(Sum('quantity'), Value(0)))['total']
    products_count = Product.objects.count()
    transactions = Transaction.objects.order_by('-date')[:10]
    recent_sales = Sale.objects.select_related('seller', 'debt_detail').order_by('-date')[:5]
    debts = Debt.objects.select_related('sale').order_by('-sale__date')[:5]
    return render(request, 'sales/dashboard.html', {
        'role': 'admin',
        'sales_count': sales_count,
        'today_income': today_income,
        'today_profit': today_profit,
        'total_debt': total_debt,
        'stock_balance': stock_balance,
        'products_count': products_count,
        'transactions': transactions,
        'recent_sales': recent_sales,
        'debts': debts,
    })


@login_required
def sale_list(request):
    sales = Sale.objects.select_related('seller', 'debt_detail').prefetch_related(
        'items__product_variant__product'
    ).order_by('-date')
    role = request.session.get('current_role') or ('admin' if request.user.is_admin else 'seller')
    if role == 'seller':
        sales = sales.filter(seller=request.user)
    return render(request, 'sales/sale_list.html', {'sales': sales})


@login_required
@transaction.atomic
def sale_create(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            items = data.get('items', [])
            sale_type = data.get('type', 'cash')
            client_name = (data.get('client_name') or '').strip()
            phone = (data.get('phone') or '').strip()
            paid_amount = _to_decimal(data.get('paid_amount', 0))

            if not items:
                return JsonResponse({'error': "Savat bo'sh"}, status=400)
            if sale_type == 'debt' and not client_name:
                return JsonResponse({'error': "Nasiya uchun mijoz ismi kiritilishi shart"}, status=400)

            sale = Sale.objects.create(
                seller=request.user,
                total_price=Decimal('0'),
                total_profit=Decimal('0'),
                type=sale_type,
            )

            total_price = Decimal('0')
            total_profit = Decimal('0')

            for item in items:
                variant = ProductVariant.objects.select_for_update().get(id=item['variant_id'])
                quantity = int(item['quantity'])
                sell_price = _to_decimal(item.get('price', 0))

                if quantity <= 0:
                    raise ValueError("Miqdor 0 dan katta bo'lishi kerak.")
                if sell_price <= 0:
                    raise ValueError("Sotuv narxi 0 dan katta bo'lishi kerak.")
                if variant.quantity < quantity:
                    raise ValueError(
                        f"{variant.product.name} ({variant.color}) — "
                        f"omborda yetarli emas. Mavjud: {variant.quantity}"
                    )

                SaleItem.objects.create(
                    sale=sale,
                    product_variant=variant,
                    quantity=quantity,
                    sell_price=sell_price,
                    cost_price=variant.cost_price,
                )
                ProductVariant.objects.filter(pk=variant.pk).update(
                    quantity=F('quantity') - quantity
                )
                total_price += sell_price * quantity
                total_profit += (sell_price - variant.cost_price) * quantity

            sale.total_price = total_price
            sale.total_profit = total_profit
            sale.save(update_fields=['total_price', 'total_profit'])

            if sale_type == 'debt':
                if paid_amount < 0:
                    raise ValueError("Oldindan to'lov manfiy bo'lmaydi.")
                if paid_amount > total_price:
                    raise ValueError("Oldindan to'lov umumiy summadan oshmaydi.")
                Debt.objects.create(
                    sale=sale,
                    client_name=client_name,
                    phone=phone,
                    total_amount=total_price,
                    paid_amount=paid_amount,
                )
                if paid_amount > 0:
                    Transaction.objects.create(
                        type='income',
                        category='Nasiya (oldindan)',
                        amount=paid_amount,
                        description=f"Sotuv #{sale.id} — {client_name} oldindan to'lovi",
                    )
            else:
                Transaction.objects.create(
                    type='income',
                    category='Sotuv',
                    amount=total_price,
                    description=f"Sotuv #{sale.id} (naqd)",
                )

            return JsonResponse({'success': True, 'sale_id': sale.id})

        except ValueError as e:
            transaction.set_rollback(True)
            return JsonResponse({'error': str(e)}, status=400)
        except ProductVariant.DoesNotExist:
            transaction.set_rollback(True)
            return JsonResponse({'error': "Mahsulot topilmadi."}, status=400)
        except Exception as e:
            transaction.set_rollback(True)
            return JsonResponse({'error': str(e)}, status=500)

    products = Product.objects.prefetch_related('variants').filter(
        variants__quantity__gt=0
    ).distinct()
    return render(request, 'sales/sale_create.html', {'products': products})


@login_required
def debt_list(request):
    debts = Debt.objects.select_related('sale__seller').order_by('-sale__date')
    role = request.session.get('current_role') or ('admin' if request.user.is_admin else 'seller')
    if role == 'seller':
        debts = debts.filter(sale__seller=request.user)
    return render(request, 'sales/debt_list.html', {'debts': debts})


@login_required
@transaction.atomic
def debt_pay(request, pk):
    debt = get_object_or_404(Debt.objects.select_related('sale'), pk=pk)
    remaining = debt.total_amount - debt.paid_amount
    if request.method == 'POST':
        try:
            amount = _to_decimal(request.POST.get('amount', 0))
            if amount <= 0:
                raise ValueError("To'lov 0 dan katta bo'lishi kerak.")
            if amount > remaining:
                raise ValueError(
                    f"To'lov qarz qoldig'idan ({remaining}) ko'p bo'lmasin."
                )

            debt.paid_amount = F('paid_amount') + amount
            debt.save(update_fields=['paid_amount'])

            Transaction.objects.create(
                type='income',
                category="Qarz to'lovi",
                amount=amount,
                description=f"{debt.client_name} dan qarz to'lovi (Sotuv #{debt.sale_id})",
            )
            messages.success(request, f"{amount:,.0f} so'm qarz to'lovi qabul qilindi.")
            return redirect('debt_list')
        except ValueError as e:
            messages.error(request, str(e))

    return render(request, 'sales/debt_pay.html', {
        'debt': debt,
        'remaining': remaining,
    })


@login_required
def transaction_list(request):
    transactions = Transaction.objects.order_by('-date')
    total_income = transactions.filter(type='income').aggregate(
        t=Coalesce(Sum('amount'), DEC0))['t']
    total_expense = transactions.filter(type='expense').aggregate(
        t=Coalesce(Sum('amount'), DEC0))['t']
    return render(request, 'sales/transaction_list.html', {
        'transactions': transactions,
        'total_income': total_income,
        'total_expense': total_expense,
        'net': total_income - total_expense,
    })


@admin_required
def transaction_create(request):
    if request.method == 'POST':
        t_type = request.POST.get('type')
        category = (request.POST.get('category') or '').strip()
        amount_raw = request.POST.get('amount')
        description = (request.POST.get('description') or '').strip()

        try:
            if t_type not in ('income', 'expense'):
                raise ValueError("Tranzaksiya turi noto'g'ri.")
            if not category:
                raise ValueError("Kategoriya kiritilishi shart.")
            amount = _to_decimal(amount_raw)
            if amount <= 0:
                raise ValueError("Miqdor 0 dan katta bo'lishi kerak.")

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


@admin_required
def reports(request):
    today = timezone.localdate()
    month_start = today.replace(day=1)

    today_income = Sale.objects.filter(date__date=today).aggregate(
        t=Coalesce(Sum('total_price'), DEC0))['t']
    today_profit = Sale.objects.filter(date__date=today).aggregate(
        t=Coalesce(Sum('total_profit'), DEC0))['t']
    month_income = Sale.objects.filter(date__date__gte=month_start).aggregate(
        t=Coalesce(Sum('total_price'), DEC0))['t']
    month_profit = Sale.objects.filter(date__date__gte=month_start).aggregate(
        t=Coalesce(Sum('total_profit'), DEC0))['t']

    daily = (
        Sale.objects.filter(date__date__gte=month_start)
        .annotate(d=TruncDate('date'))
        .values('d')
        .annotate(income=Sum('total_price'), profit=Sum('total_profit'), cnt=Count('id'))
        .order_by('-d')
    )

    monthly = (
        Sale.objects
        .annotate(m=TruncMonth('date'))
        .values('m')
        .annotate(income=Sum('total_price'), profit=Sum('total_profit'), cnt=Count('id'))
        .order_by('-m')[:12]
    )

    top_products = (
        SaleItem.objects
        .values(
            'product_variant__product__name',
            'product_variant__color',
        )
        .annotate(
            qty=Sum('quantity'),
            revenue=Sum(F('sell_price') * F('quantity'), output_field=DecimalField(max_digits=14, decimal_places=2)),
            profit=Sum((F('sell_price') - F('cost_price')) * F('quantity'), output_field=DecimalField(max_digits=14, decimal_places=2)),
        )
        .order_by('-qty')[:10]
    )

    sellers = (
        Sale.objects
        .values('seller__id', 'seller__username')
        .annotate(
            cnt=Count('id'),
            revenue=Coalesce(Sum('total_price'), DEC0),
            profit=Coalesce(Sum('total_profit'), DEC0),
        )
        .order_by('-revenue')
    )

    low_stock = ProductVariant.objects.select_related('product').filter(
        quantity__lte=5
    ).order_by('quantity')[:20]

    debtors = Debt.objects.select_related('sale').annotate(
        rem=F('total_amount') - F('paid_amount')
    ).filter(rem__gt=0).order_by('-rem')[:20]

    return render(request, 'sales/reports.html', {
        'today_income': today_income,
        'today_profit': today_profit,
        'month_income': month_income,
        'month_profit': month_profit,
        'daily': daily,
        'monthly': monthly,
        'top_products': top_products,
        'sellers': sellers,
        'low_stock': low_stock,
        'debtors': debtors,
    })
