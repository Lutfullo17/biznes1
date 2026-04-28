from django.shortcuts import render, redirect, get_object_or_404
from django.http import JsonResponse
from django.db.models import Q, Sum, Value, F, ExpressionWrapper, DecimalField
from django.db.models.functions import Coalesce
from django.contrib import messages
from django.contrib.auth.decorators import login_required

from .models import Product, ProductVariant
from .forms import ProductForms, ProductVariantFormSet
from users.decorators import admin_required


@login_required
def product_list(request):
    products = Product.objects.prefetch_related('variants').annotate(
        total_quantity=Coalesce(Sum('variants__quantity'), Value(0)),
        total_value=Coalesce(
            Sum(
                ExpressionWrapper(
                    F('variants__quantity') * F('variants__cost_price'),
                    output_field=DecimalField(max_digits=14, decimal_places=2),
                )
            ),
            Value(0, output_field=DecimalField(max_digits=14, decimal_places=2)),
        ),
    ).order_by('-created_at')
    return render(request, 'products/product_list.html', {'products': products})


# -------------search---------
@login_required
def search_products(request):
    query = request.GET.get('q', '')
    if len(query) < 2:
        return JsonResponse({'results': []})

    variants = ProductVariant.objects.filter(
        Q(product__name__icontains=query) | Q(color__icontains=query)
    ).select_related('product')[:10]

    results = []
    for v in variants:
        results.append({
            'id': v.id,
            'name': f"{v.product.name} ({v.color})",
            'quantity': v.quantity,
            'cost_price': str(v.cost_price),
        })

    return JsonResponse({'results': results})


# ------------create----------
@admin_required
def product_create(request):
    if request.method == 'POST':
        form = ProductForms(request.POST)
        formset = ProductVariantFormSet(request.POST)
        if form.is_valid() and formset.is_valid():
            product = form.save()
            formset.instance = product
            formset.save()
            messages.success(request, f'"{product.name}" muvaffaqiyatli qo\'shildi.')
            return redirect('product_list')
    else:
        form = ProductForms()
        formset = ProductVariantFormSet()

    return render(request, 'products/product_form.html', {
        'form': form,
        'formset': formset,
        'title': 'Yangi mahsulot qo\'shish',
        'btn_label': 'Saqlash',
    })


# --------------Update-----------------
@admin_required
def product_update(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == 'POST':
        form = ProductForms(request.POST, instance=product)
        formset = ProductVariantFormSet(request.POST, instance=product)
        if form.is_valid() and formset.is_valid():
            form.save()
            formset.save()
            messages.success(request, f'"{product.name}" muvaffaqiyatli yangilandi.')
            return redirect('product_list')
    else:
        form = ProductForms(instance=product)
        formset = ProductVariantFormSet(instance=product)

    return render(request, 'products/product_form.html', {
        'form': form,
        'formset': formset,
        'title': f'"{product.name}" ni tahrirlash',
        'btn_label': 'Yangilash',
        'product': product,
    })


# ----------------Delete------------------
@admin_required
def product_delete(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if request.method == "POST":
        name = product.name
        product.delete()
        messages.success(request, f'"{name}" o\'chirildi.')
        return redirect('product_list')
    return render(request, 'products/product_delete.html', {'product': product})
