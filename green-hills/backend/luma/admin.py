import csv
from collections import Counter

from django.contrib import admin, messages
from django.http import HttpResponse, HttpResponseRedirect
from django.urls import reverse
from django.utils.html import format_html, format_html_join

from .models import Area, Box, Offer, Order, OrderItem


def _csv(filename):
    resp = HttpResponse(content_type='text/csv; charset=utf-8')
    resp['Content-Disposition'] = f'attachment; filename="{filename}"'
    resp.write('\ufeff')  # BOM so Excel opens Arabic text correctly
    return resp, csv.writer(resp)


def _safe(text):
    """Customer text must never run as an Excel formula."""
    text = str(text)
    return f"'{text}" if text[:1] in ('=', '+', '-', '@', '\t', '\r') else text


@admin.register(Offer)
class OfferAdmin(admin.ModelAdmin):
    readonly_fields = ('checklist', 'payment')
    fieldsets = (
        ('Status', {'fields': ('checklist', 'is_open')}),
        ('Orders', {'fields': ('daily_capacity', 'cutoff_days', 'cutoff_time', 'first_date', 'last_date')}),
        ('Delivery & payment', {'fields': ('delivery_window_en', 'delivery_window_ar', 'payment', 'whatsapp')}),
        ('Page text', {'fields': ('title_en', 'title_ar', 'text_en', 'text_ar')}),
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        return HttpResponseRedirect(reverse('admin:luma_offer_change', args=[Offer.load().pk]))

    @admin.display(description='Still missing')
    def checklist(self, obj):
        missing = obj.missing()
        if not missing:
            return 'Nothing. You can open pre-orders.'
        return format_html('<ul style="margin:0;padding:0">{}</ul>', format_html_join('', '<li>{}</li>', ((m,) for m in missing)))

    @admin.display(description='Payment')
    def payment(self, obj):
        return 'Cash on delivery only'


@admin.register(Box)
class BoxAdmin(admin.ModelAdmin):
    list_display = ('name_en', 'name_ar', 'size_en', 'price', 'is_active', 'position', 'still_missing')
    list_editable = ('price', 'is_active', 'position')
    fieldsets = (
        (None, {'fields': ('is_active', 'position', 'price', 'photo')}),
        ('English', {'fields': ('name_en', 'size_en', 'description_en', 'allergens_en')}),
        ('Arabic', {'fields': ('name_ar', 'size_ar', 'description_ar', 'allergens_ar')}),
    )

    @admin.display(description='Still missing')
    def still_missing(self, obj):
        return ', '.join(obj.missing() + ([] if obj.photo else ['photo (optional)'])) or 'Complete'


@admin.register(Area)
class AreaAdmin(admin.ModelAdmin):
    list_display = ('name_en', 'name_ar', 'fee', 'is_active', 'position')
    list_editable = ('fee', 'is_active', 'position')


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    fields = readonly_fields = ('name', 'quantity', 'unit_price')
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('reference', 'status', 'delivery_date', 'full_name', 'phone', 'area', 'items_display', 'total', 'cash_collected')
    list_display_links = ('reference', 'full_name')
    list_filter = ('status', 'cash_collected', 'delivery_date', 'area')
    search_fields = ('reference', 'full_name', 'phone', 'address')
    date_hierarchy = 'delivery_date'
    inlines = [OrderItemInline]
    readonly_fields = ('reference', 'whatsapp_link', 'delivery_fee', 'total', 'language', 'created_at')
    actions = ('mark_confirmed', 'mark_preparing', 'mark_out', 'mark_delivered', 'mark_cancelled', 'kitchen_list', 'export_csv')
    fieldsets = (
        ('Status', {'fields': ('reference', 'status', 'cash_collected', 'internal_notes')}),
        ('Delivery', {'fields': ('delivery_date', 'area', 'address')}),
        ('Customer', {'fields': ('full_name', 'phone', 'whatsapp_link', 'notes', 'language')}),
        ('Cash to collect', {'fields': ('delivery_fee', 'total', 'created_at')}),
    )

    def has_add_permission(self, request):
        return False

    def get_queryset(self, request):
        return super().get_queryset(request).select_related('area').prefetch_related('items')

    @admin.display(description='Boxes')
    def items_display(self, obj):
        return obj.items_display

    @admin.display(description='WhatsApp')
    def whatsapp_link(self, obj):
        return format_html('<a href="https://wa.me/{}" target="_blank" rel="noopener">Open chat with {}</a>', obj.phone.lstrip('+'), obj.phone)

    def _set(self, request, qs, **values):
        self.message_user(request, f'{qs.update(**values)} order(s) updated.', messages.SUCCESS)

    @admin.action(description='Mark as confirmed')
    def mark_confirmed(self, request, qs): self._set(request, qs, status='confirmed')

    @admin.action(description='Mark as preparing')
    def mark_preparing(self, request, qs): self._set(request, qs, status='preparing')

    @admin.action(description='Mark as out for delivery')
    def mark_out(self, request, qs): self._set(request, qs, status='out')

    @admin.action(description='Mark as delivered + cash collected')
    def mark_delivered(self, request, qs): self._set(request, qs, status='delivered', cash_collected=True)

    @admin.action(description='Mark as cancelled')
    def mark_cancelled(self, request, qs): self._set(request, qs, status='cancelled')

    @admin.action(description='Kitchen list: total boxes per day (CSV)')
    def kitchen_list(self, request, qs):
        totals = Counter()
        for o in qs.exclude(status='cancelled'):
            for i in o.items.all():
                totals[o.delivery_date, i.name] += i.quantity
        resp, w = _csv('luma-kitchen-list.csv')
        w.writerow(['Delivery date', 'Box', 'Quantity'])
        for (day, name), n in sorted(totals.items()):
            w.writerow([day, _safe(name), n])
        return resp

    @admin.action(description='Export selected to Excel (CSV)')
    def export_csv(self, request, qs):
        resp, w = _csv('luma-orders.csv')
        w.writerow(['Reference', 'Status', 'Delivery date', 'Boxes', 'Total KWD', 'Delivery fee', 'Cash collected',
                    'Name', 'Phone', 'Area', 'Address', 'Notes', 'Team notes'])
        for o in qs:
            w.writerow([o.reference, o.get_status_display(), o.delivery_date, _safe(o.items_display), o.total, o.delivery_fee,
                        'Yes' if o.cash_collected else 'No', _safe(o.full_name), o.phone.lstrip('+'), _safe(o.area),
                        _safe(o.address), _safe(o.notes), _safe(o.internal_notes)])
        return resp
