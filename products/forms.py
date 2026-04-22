from django import forms
from django.forms import inlineformset_factory
from .models import Product, ProductVariant

class ProductForms(forms.ModelForm):
    class Meta:
        model = Product
        fields = ['name']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Mahsulot nomi'}),
        }



ProductVariantFormSet = inlineformset_factory(
    Product, ProductVariant,
    fields=['color', 'quantity', 'cost_price'],
    extra=1, can_delete=True,
    widgets={
        'color': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Rang'}),
        'quantity': forms.TextInput(attrs={'class': 'form-control', 'min': '0'}),
        'cost_price': forms.TextInput(attrs={'class': 'form-control', 'step': '0.01'})
    }

)