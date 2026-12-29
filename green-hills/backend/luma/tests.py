import json
from datetime import time, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from .models import Area, Box, Offer, Order


class LumaTests(TestCase):
    def setUp(self):
        cache.clear()
        self.day = timezone.localdate() + timedelta(days=5)

    def fill(self):
        self.box = Box.objects.create(
            name_en='Test box', name_ar='صندوق', size_en='12 pieces', size_ar='١٢ قطعة', price=Decimal('7.500'),
            allergens_en='Nuts', allergens_ar='مكسرات', is_active=True,
        )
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
            'items': [{'box': self.box.id, 'quantity': qty}], 'delivery_date': self.day.isoformat(), 'area': self.area.id,
            'address': 'Block 1, Street 5, House 3', 'full_name': 'Test Customer', 'phone': '+96555512345', 'notes': '',
            'language': 'ar', 'consent': True, 'total': f'{Decimal("7.5") * qty + Decimal("1.5"):.3f}',
        }
        data.update(over)
        return self.client.post('/api/luma/orders/', json.dumps(data), content_type='application/json')

    def test_starts_closed_and_hides_drafts(self):
        d = self.client.get('/api/luma/offer/').json()
        self.assertFalse(d['open'])
        self.assertEqual(d['boxes'], [])
        self.assertEqual(Box.objects.filter(is_active=True).count(), 0)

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
        self.assertEqual(o.total, Decimal('16.500'))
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
        self.assertEqual(self.order(1).json()['code'], 'date')  # day is full
        Order.objects.update(status='cancelled')
        self.assertEqual(self.order(5).status_code, 201)

    def test_cutoff(self):
        o = self.fill()
        o.cutoff_days = 6  # deadline for the first day has passed
        o.save()
        self.assertEqual(self.order().json()['code'], 'date')
        self.assertNotIn(self.day, dict(o.open_dates()))

    def test_bad_items(self):
        self.fill()
        draft = Box.objects.filter(is_active=False).first()
        for items in ([], None, 'x', [{'box': draft.id, 'quantity': 1}], [{'box': self.box.id, 'quantity': 0}],
                      [{'box': self.box.id, 'quantity': True}], [{'box': [], 'quantity': 1}]):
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
        for url in ('offer/1/change/', 'box/', f'box/{self.box.id}/change/', 'box/add/', 'area/', 'order/', f'order/{o.id}/change/'):
            self.assertEqual(self.client.get(f'/admin/luma/{url}').status_code, 200, url)
        self.assertEqual(self.client.get('/admin/luma/offer/').status_code, 302)
        run = lambda a: self.client.post('/admin/luma/order/', {'action': a, '_selected_action': [o.id]})
        self.assertIn("'=1+1", run('export_csv').content.decode())
        self.assertIn('Test box (12 pieces),2', run('kitchen_list').content.decode())
        run('mark_delivered')
        o.refresh_from_db()
        self.assertEqual((o.status, o.cash_collected), ('delivered', True))
