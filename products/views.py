from django.shortcuts import render
from django.http import JsonResponse
from django.db.models import Q, Sum, Value
from django.db.models.functions import Coalesce
from .models import Product, ProductVariant

def product_list(request):
    products = Product.objects.prefetch_related('variants').annotate(
        total_quantity=Coalesce(Sum('variants__quantity'), Value(0))
    ).order_by('-created_at')
    return render(request, 'products/product_list.html', {'products': products})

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
