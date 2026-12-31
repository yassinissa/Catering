from django import forms

from bookings.forms import BookingForm

from .models import Area, Order


class OrderForm(forms.ModelForm):
    area = forms.ModelChoiceField(Area.objects.filter(is_active=True, fee__isnull=False))
    consent = forms.BooleanField(required=True)

    class Meta:
        model = Order
        fields = ['delivery_date', 'area', 'address', 'full_name', 'phone', 'notes', 'language']

    clean_phone = BookingForm.clean_phone
    clean_full_name = BookingForm.clean_full_name


def clean_items(raw, menu):
    """[{item, quantity}] -> [(OfferItem, quantity)], or None when anything is not valid."""
    if not isinstance(raw, list) or not raw:
        return None
    out = {}
    for row in raw:
        if not isinstance(row, dict):
            return None
        item_id, qty = row.get('item'), row.get('quantity')
        if type(item_id) is not int or type(qty) is not int or not 1 <= qty <= 100:
            return None
        if item_id not in menu or item_id in out:
            return None
        out[item_id] = qty
    return [(menu[k], q) for k, q in out.items()]
