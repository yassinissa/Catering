import json
import logging
import re

from django.conf import settings
from django.core.mail import send_mail
from django.db import DatabaseError, transaction
from django.db.models import F
from django.http import JsonResponse
from django.templatetags.static import static
from django.utils.html import escape
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from bookings.views import _client_ip, _rate_limited, frontend
from content.models import OfferItem, file_url

from .forms import OrderForm, clean_items
from .models import Area, Offer, OrderItem

log = logging.getLogger('bookings')


def _pair(obj, field):
    en, ar = getattr(obj, f'{field}_en'), getattr(obj, f'{field}_ar')
    return {'en': en, 'ar': ar or en}


def _offer_data(request):
    o = Offer.load()
    accepting = o.accepting
    # Signed-in staff see the page as it will look, before customers do
    preview = not accepting and request.user.is_staff
    data = {
        'open': accepting, 'preview': preview,
        'title': _pair(o, 'title'), 'text': _pair(o, 'text'), 'whatsapp': o.whatsapp,
        'window': _pair(o, 'delivery_window'), 'items': [], 'areas': [], 'dates': [],
    }
    if accepting or preview:
        data['items'] = [
            {
                'id': i.id, 'category': i.category, 'name': _pair(i, 'name'), 'size': _pair(i, 'size'),
                'allergens': _pair(i, 'allergens'), 'price': f'{i.price:.3f}', 'image': file_url(i.image, i.image_builtin),
                'ready': i.can_order,
            }
            for i in OfferItem.objects.filter(is_active=True) if preview or i.can_order
        ]
        data['areas'] = [
            {'id': a.id, 'name': _pair(a, 'name'), 'fee': str(a.fee)}
            for a in Area.objects.filter(is_active=True, fee__isnull=False)
        ]
        data['dates'] = [{'date': d.isoformat(), **left} for d, left in o.open_dates()]
    return data


@never_cache
@require_GET
def offer(request):
    return JsonResponse(_offer_data(request))


def _notify(order):
    if not settings.BOOKING_NOTIFY_EMAILS:
        return
    lines = [
        f'Reference: {order.reference}', f'Delivery: {order.delivery_date:%A %d %B %Y}',
        f'Order: {order.items_display}', f'CASH to collect: {order.total} KWD (delivery {order.delivery_fee})', '',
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
        items = clean_items(payload.get('items'), {i.id: i for i in OfferItem.objects.all() if i.can_order})
        if items is None:
            return _fail('items')

        left = dict(o.open_dates()).get(form.cleaned_data['delivery_date'])
        if left is None:
            return _fail('date', 409)
        for category, n in left.items():
            if n is not None and sum(q for i, q in items if i.category == category) > n:
                return _fail('capacity', 409, category=category, left=n)

        order = form.save(commit=False)
        order.delivery_fee = order.area.fee
        order.total = order.delivery_fee + sum(i.price * q for i, q in items)
        # The customer must pay exactly what the page showed
        if payload.get('total') != f'{order.total:.3f}':
            return _fail('price', 409)
        order.ip_address = ip
        order.save()
        OrderItem.objects.bulk_create([
            OrderItem(order=order, item=i, category=i.category, name=i.name_en, unit_price=i.price, quantity=q)
            for i, q in items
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
    try:
        data = _offer_data(request)
    except DatabaseError:  # the page itself then tells the customer it could not load the offer
        log.exception('Could not load the Luma offer')
        return response
    title = escape(f"Luma · {data['title']['en']}")
    text = escape(data['text']['en'] or 'Whole cakes and iced drinks from Luma, delivered to your door in Kuwait.')
    image = escape(request.build_absolute_uri(static('media/brands/luma.jpg')))
    html = response.content.decode('utf-8')
    for pattern, new in (
        (r'<title>.*?</title>', f'<title>{title}</title>'),
        (r'<meta name="description"[^>]*>', f'<meta name="description" content="{text}" />'),
        (r'<meta property="og:title"[^>]*>', f'<meta property="og:title" content="{title}" />\n    <meta property="og:image" content="{image}" />'),
        (r'<meta property="og:description"[^>]*>', f'<meta property="og:description" content="{text}" />'),
    ):
        html = re.sub(pattern, lambda _m, new=new: new, html, count=1, flags=re.S)
    # The offer travels with the page, so customers never wait for a second request ("<" escaped: admin text cannot close the tag)
    script = '<script>window.__LUMA_OFFER__=' + json.dumps(data).replace('<', '\\u003c') + '</script>'
    html = html.replace('</head>', script + '</head>', 1)
    response.content = html.encode('utf-8')
    return response
