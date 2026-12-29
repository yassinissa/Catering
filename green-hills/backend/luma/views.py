import json
import logging
import re

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import F
from django.http import JsonResponse
from django.templatetags.static import static
from django.utils.html import escape
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from bookings.views import _client_ip, _rate_limited, frontend

from .forms import OrderForm, clean_items
from .models import Area, Box, Offer, OrderItem

log = logging.getLogger('bookings')


def _pair(obj, field):
    en, ar = getattr(obj, f'{field}_en'), getattr(obj, f'{field}_ar')
    return {'en': en, 'ar': ar or en}


@never_cache
@require_GET
def offer(request):
    o = Offer.load()
    accepting = o.accepting
    # Signed-in staff see the page as it will look, before customers do
    preview = not accepting and request.user.is_staff
    data = {
        'open': accepting, 'preview': preview,
        'title': _pair(o, 'title'), 'text': _pair(o, 'text'), 'whatsapp': o.whatsapp,
        'window': _pair(o, 'delivery_window'), 'boxes': [], 'areas': [], 'dates': [],
    }
    if accepting or preview:
        data['boxes'] = [
            {
                'id': b.id, 'name': _pair(b, 'name'), 'size': _pair(b, 'size'), 'description': _pair(b, 'description'),
                'allergens': _pair(b, 'allergens'), 'price': None if b.price is None else str(b.price),
                'photo': b.photo.url if b.photo else '',
            }
            for b in Box.objects.filter(is_active=True) if preview or b.is_ready
        ]
        data['areas'] = [
            {'id': a.id, 'name': _pair(a, 'name'), 'fee': str(a.fee)}
            for a in Area.objects.filter(is_active=True, fee__isnull=False)
        ]
        data['dates'] = [{'date': d.isoformat(), 'left': left} for d, left in o.open_dates()]
    return JsonResponse(data)


def _notify(order):
    if not settings.BOOKING_NOTIFY_EMAILS:
        return
    lines = [
        f'Reference: {order.reference}', f'Delivery: {order.delivery_date:%A %d %B %Y}',
        f'Boxes: {order.items_display}', f'CASH to collect: {order.total} KWD (delivery {order.delivery_fee})', '',
        f'Name: {order.full_name}', f'Phone: {order.phone}', f'Area: {order.area}', f'Address: {order.address}',
        f'Notes: {order.notes or "—"}',
    ]
    try:
        send_mail(f'New Luma order {order.reference} · {order.total} KWD', '\n'.join(lines),
                  settings.DEFAULT_FROM_EMAIL, settings.BOOKING_NOTIFY_EMAILS)
    except Exception:  # never lose an order because email failed
        log.exception('Order %s saved but notification email failed', order.reference)


def _fail(code, status=400, **extra):
    return JsonResponse({'code': code, **extra}, status=status)


@csrf_exempt  # public JSON endpoint; protected by validation, honeypot and rate limit
@require_POST
def create_order(request):
    try:
        payload = json.loads(request.body.decode('utf-8') or '{}')
    except (ValueError, UnicodeDecodeError):
        return _fail('invalid')
    if not isinstance(payload, dict):
        return _fail('invalid')

    ip = _client_ip(request)
    if payload.get('website'):  # honeypot
        return JsonResponse({'reference': 'LM-000000-0000', 'total': '0.000'}, status=201)
    if _rate_limited(ip, 'luma-rate'):
        return _fail('rate', 429)

    with transaction.atomic():
        # Writing first locks the offer row, so two customers cannot both take the last box of a day
        Offer.objects.filter(pk=1).update(is_open=F('is_open'))
        o = Offer.load()
        if not o.accepting:
            return _fail('closed', 409)

        form = OrderForm(payload)
        if not form.is_valid():
            return _fail('fields', errors=form.errors)
        items = clean_items(payload.get('items'), {b.id: b for b in Box.objects.filter(is_active=True) if b.is_ready})
        if items is None:
            return _fail('items')

        left = dict(o.open_dates()).get(form.cleaned_data['delivery_date'])
        if left is None:
            return _fail('date', 409)
        if sum(q for _, q in items) > left:
            return _fail('capacity', 409, left=left)

        order = form.save(commit=False)
        order.delivery_fee = order.area.fee
        order.total = order.delivery_fee + sum(b.price * q for b, q in items)
        # The customer must pay exactly what the page showed
        if payload.get('total') != f'{order.total:.3f}':
            return _fail('price', 409)
        order.ip_address = ip
        order.save()
        OrderItem.objects.bulk_create([
            OrderItem(order=order, box=b, name=f'{b.name_en} ({b.size_en})', unit_price=b.price, quantity=q)
            for b, q in items
        ])

    log.info('New Luma order %s', order.reference)
    _notify(order)
    return JsonResponse({'reference': order.reference, 'total': f'{order.total:.3f}'}, status=201)


@never_cache
def page(request):
    """The React app, with Luma's own title and picture for WhatsApp / Instagram link previews."""
    response = frontend(request)
    if response.status_code != 200:
        return response
    o = Offer.load()
    title = escape(f'Luma · {o.title_en}')
    text = escape(o.text_en or 'Ramadan boxes from Luma, delivered to your door in Kuwait.')
    image = escape(request.build_absolute_uri(static('media/brands/luma.jpg')))
    html = response.content.decode('utf-8')
    for pattern, new in (
        (r'<title>.*?</title>', f'<title>{title}</title>'),
        (r'<meta name="description"[^>]*>', f'<meta name="description" content="{text}" />'),
        (r'<meta property="og:title"[^>]*>', f'<meta property="og:title" content="{title}" />\n    <meta property="og:image" content="{image}" />'),
        (r'<meta property="og:description"[^>]*>', f'<meta property="og:description" content="{text}" />'),
    ):
        html = re.sub(pattern, lambda _m, new=new: new, html, count=1, flags=re.S)
    response.content = html.encode('utf-8')
    return response
