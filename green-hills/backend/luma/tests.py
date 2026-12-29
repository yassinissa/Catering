import json
import tempfile
from datetime import time, timedelta
from decimal import Decimal
from pathlib import Path

from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from content.models import OfferItem

from .models import Area, Offer, Order


class LumaTests(TestCase):
    def setUp(self):
        cache.clear()
        self.day = timezone.localdate() + timedelta(days=5)

    def fill(self):
        OfferItem.objects.filter(name_en__in=['Tiramisu Cake', 'Ice Latte']).update(allergens_en='Milk', allergens_ar='حليب')
        self.cake = OfferItem.objects.get(name_en='Tiramisu Cake')  # 17.000
        self.drink = OfferItem.objects.get(name_en='Ice Latte')  # 1.500
        self.area = Area.objects.first()
        self.area.fee = Decimal('1.500')
        self.area.save()
        o = Offer.load()
        o.daily_capacity, o.cutoff_days, o.cutoff_time = 5, 1, time(18)
        o.first_date, o.last_date, o.is_open = self.day, self.day + timedelta(days=2), True
        o.full_clean()
        o.save()
        return o

    def order(self, qty=2, **over):
        data = {
            'items': [{'item': self.cake.id, 'quantity': qty}], 'delivery_date': self.day.isoformat(), 'area': self.area.id,
            'address': 'Block 1, Street 5, House 3', 'full_name': 'Test Customer', 'phone': '+96555512345', 'notes': '',
            'language': 'ar', 'consent': True, 'total': f'{Decimal("17") * qty + Decimal("1.5"):.3f}',
        }
        data.update(over)
        return self.client.post('/api/luma/orders/', json.dumps(data), content_type='application/json')

    def test_starts_closed_and_hides_drafts(self):
        d = self.client.get('/api/luma/offer/').json()
        self.assertFalse(d['open'])
        self.assertEqual(d['items'], [])

    def test_cannot_open_while_data_is_missing(self):
        o = Offer.load()
        o.is_open = True
        with self.assertRaises(ValidationError):
            o.full_clean()

    def test_order_saved_with_server_total(self):
        self.fill()
        r = self.order()
        self.assertEqual(r.status_code, 201, r.content)
        o = Order.objects.get(reference=r.json()['reference'])
        self.assertEqual(o.total, Decimal('35.500'))
        self.assertEqual(o.items.get().quantity, 2)
        self.assertFalse(o.cash_collected)

    def test_wrong_total_refused(self):
        self.fill()
        r = self.order(total='1.000')
        self.assertEqual((r.status_code, r.json()['code']), (409, 'price'))

    def test_capacity_and_cancelled_orders(self):
        self.fill()
        self.assertEqual(self.order(4).status_code, 201)
        r = self.order(2)
        self.assertEqual((r.json()['code'], r.json()['left']), ('capacity', 1))
        self.assertEqual(self.order(1).status_code, 201)
        self.assertEqual(self.order(1).json()['left'], 0)  # cakes are gone, drinks still open
        Order.objects.update(status='cancelled')
        self.assertEqual(self.order(5).status_code, 201)

    def test_drinks_have_their_own_limit(self):
        o = self.fill()
        drinks = lambda n: self.order(items=[{'item': self.drink.id, 'quantity': n}], total=f'{Decimal("1.5") * n + Decimal("1.5"):.3f}')
        self.assertEqual(drinks(50).status_code, 201)  # no limit by default, and cakes stay free
        self.assertEqual(o.open_dates()[0][1], {'cake': 5, 'drink': None})
        o.drinks_capacity = 51
        o.save()
        self.assertEqual((drinks(2).json()['category'], drinks(2).json()['left']), ('drink', 1))
        o.daily_capacity = 1
        o.save()
        self.assertEqual(self.order(1).status_code, 201)
        self.assertEqual(drinks(1).status_code, 201)
        self.assertNotIn(self.day, dict(o.open_dates()))  # both gone: the day closes

    def test_page_carries_the_offer_safely(self):
        o = self.fill()
        o.text_en = '</script><b>'
        o.save()
        with tempfile.TemporaryDirectory() as d, self.settings(FRONTEND_DIST=Path(d)):
            (Path(d) / 'index.html').write_text('<html><head><title>x</title></head><body></body></html>', encoding='utf-8')
            html = self.client.get('/luma').content.decode()
        self.assertIn('<title>Luma · Ramadan delivery offer</title>', html)
        self.assertIn('Tiramisu Cake', html.split('__LUMA_OFFER__')[1])
        self.assertNotIn('</script><b>', html)

    def test_cutoff(self):
        o = self.fill()
        o.cutoff_days = 6  # deadline for the first day has passed
        o.save()
        self.assertEqual(self.order().json()['code'], 'date')
        self.assertNotIn(self.day, dict(o.open_dates()))

    def test_bad_items(self):
        self.fill()
        draft = OfferItem.objects.get(name_en='Cheese Cake')  # no allergens yet
        for items in ([], None, 'x', [{'item': draft.id, 'quantity': 1}], [{'item': self.cake.id, 'quantity': 0}],
                      [{'item': self.cake.id, 'quantity': True}], [{'item': [], 'quantity': 1}]):
            cache.clear()
            self.assertEqual(self.order(items=items).json()['code'], 'items', items)

    def test_bad_fields(self):
        self.fill()
        r = self.order(phone='123', address='', consent=False, area=Area.objects.last().id)
        self.assertEqual(set(r.json()['errors']), {'phone', 'address', 'consent', 'area'})

    def test_closed_refuses_orders(self):
        self.fill()
        Offer.objects.update(is_open=False)
        self.assertEqual(self.order().json()['code'], 'closed')
        self.assertEqual(Order.objects.count(), 0)

    def test_admin_pages_preview_and_exports(self):
        self.fill()
        self.order(full_name='=1+1')
        Offer.objects.update(is_open=False)
        User.objects.create_superuser('admin', 'a@a.com', 'pass12345')
        self.client.login(username='admin', password='pass12345')
        self.assertTrue(self.client.get('/api/luma/offer/').json()['preview'])
        o = Order.objects.get()
        for url in ('offer/1/change/', 'area/', 'order/', f'order/{o.id}/change/'):
            self.assertEqual(self.client.get(f'/admin/luma/{url}').status_code, 200, url)
        self.assertEqual(self.client.get('/admin/luma/offer/').status_code, 302)
        run = lambda a: self.client.post('/admin/luma/order/', {'action': a, '_selected_action': [o.id]})
        self.assertIn("'=1+1", run('export_csv').content.decode())
        self.assertIn('Tiramisu Cake,2', run('kitchen_list').content.decode())
        run('mark_delivered')
        o.refresh_from_db()
        self.assertEqual((o.status, o.cash_collected), ('delivered', True))
