"""Luma · Ramadan delivery offer. Everything the customer sees here is edited in /admin."""
import secrets
from datetime import datetime, time, timedelta

from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator, RegexValidator
from django.db import models
from django.db.models import Sum
from django.utils import timezone

from bookings.models import _ALPHABET

MAX_PHOTO_MB = 5


def validate_photo_size(f):
    if f.size > MAX_PHOTO_MB * 1024 * 1024:
        raise ValidationError(f'Photo is too large. Use a file under {MAX_PHOTO_MB} MB.')


class Offer(models.Model):
    """One single row (pk=1): the switch and the rules of the offer."""

    is_open = models.BooleanField(
        'accept orders', default=False,
        help_text='Turn on to open pre-orders. Only possible when nothing is missing in the checklist.',
    )
    title_en = models.CharField('title (English)', max_length=120, default='Ramadan delivery offer')
    title_ar = models.CharField('title (Arabic)', max_length=120, default='عرض رمضان للتوصيل')
    text_en = models.TextField('short text (English)', max_length=400, blank=True)
    text_ar = models.TextField('short text (Arabic)', max_length=400, blank=True)

    daily_capacity = models.PositiveIntegerField(
        'boxes per day', null=True, blank=True, validators=[MinValueValidator(1)],
        help_text='The most boxes the kitchen can prepare for one day. A day closes by itself when it is full.',
    )
    cutoff_days = models.PositiveSmallIntegerField(
        'order how many days before', null=True, blank=True, validators=[MaxValueValidator(30)],
        help_text='1 = order the day before delivery. 0 = same day.',
    )
    cutoff_time = models.TimeField(
        'cutoff time', null=True, blank=True,
        help_text='Example: 1 day before + 18:00 means orders for Friday close on Thursday at 6 PM.',
    )
    first_date = models.DateField('first delivery date', null=True, blank=True)
    last_date = models.DateField('last delivery date', null=True, blank=True)
    delivery_window_en = models.CharField('delivery hours (English)', max_length=120, blank=True, help_text='Optional. Example: 2 PM – 5 PM')
    delivery_window_ar = models.CharField('delivery hours (Arabic)', max_length=120, blank=True)
    whatsapp = models.CharField(
        'Luma WhatsApp', max_length=15, blank=True, validators=[RegexValidator(r'^\d{8,15}$', 'Digits only, e.g. 96512345678')],
        help_text='Optional. Digits only with country code, e.g. 96512345678. Shown to customers for questions.',
    )

    class Meta:
        verbose_name = 'offer settings'
        verbose_name_plural = '1. Offer settings'

    def __str__(self):
        return 'Luma Ramadan offer'

    @classmethod
    def load(cls):
        return cls.objects.get_or_create(pk=1)[0]

    def missing(self):
        """What still blocks opening, in plain words."""
        out = []
        if not any(b.is_ready for b in Box.objects.filter(is_active=True)):
            out.append('Menu: at least one box with names, sizes, price and allergens, ticked "Show on website"')
        if not self.daily_capacity:
            out.append('Orders: boxes per day')
        if self.cutoff_days is None:
            out.append('Orders: how many days before to order')
        if self.cutoff_time is None:
            out.append('Orders: cutoff time')
        if not self.first_date:
            out.append('Orders: first delivery date')
        if not self.last_date:
            out.append('Orders: last delivery date')
        if not Area.objects.filter(is_active=True, fee__isnull=False).exists():
            out.append('Delivery: at least one area with a fee (0 = free)')
        return out

    def clean(self):
        if self.first_date and self.last_date and self.last_date < self.first_date:
            raise ValidationError({'last_date': 'The last date must be after the first date.'})
        if self.is_open and self.missing():
            raise ValidationError({'is_open': ['Cannot open yet. Still missing:', *self.missing()]})

    @property
    def accepting(self):
        return self.is_open and not self.missing()

    def deadline(self, day):
        return timezone.make_aware(datetime.combine(day - timedelta(days=self.cutoff_days), self.cutoff_time or time(0)))

    def open_dates(self):
        """[(date, boxes left)] for every day that can still be ordered."""
        if None in (self.first_date, self.last_date, self.daily_capacity, self.cutoff_days, self.cutoff_time):
            return []
        now = timezone.now()
        booked = dict(
            OrderItem.objects.filter(order__delivery_date__range=(self.first_date, self.last_date))
            .exclude(order__status='cancelled')
            .values_list('order__delivery_date').annotate(n=Sum('quantity'))
        )
        out = []
        day = max(self.first_date, timezone.localdate())
        while day <= self.last_date:
            left = self.daily_capacity - booked.get(day, 0)
            if left > 0 and now < self.deadline(day):
                out.append((day, left))
            day += timedelta(days=1)
        return out


class Box(models.Model):
    name_en = models.CharField('name (English)', max_length=80)
    name_ar = models.CharField('name (Arabic)', max_length=80, blank=True)
    size_en = models.CharField('size (English)', max_length=80, blank=True, help_text='Example: 24 pieces')
    size_ar = models.CharField('size (Arabic)', max_length=80, blank=True)
    price = models.DecimalField('price (KWD)', max_digits=7, decimal_places=3, null=True, blank=True, validators=[MinValueValidator(0.001)])
    photo = models.ImageField(upload_to='luma/', max_length=255, blank=True, validators=[validate_photo_size], help_text='JPG, PNG or WebP under 5 MB.')
    description_en = models.CharField('what is inside (English)', max_length=300, blank=True)
    description_ar = models.CharField('what is inside (Arabic)', max_length=300, blank=True)
    allergens_en = models.CharField('allergens (English)', max_length=200, blank=True, help_text='Example: Nuts, dairy, gluten. Write "None" if there are none.')
    allergens_ar = models.CharField('allergens (Arabic)', max_length=200, blank=True)
    is_active = models.BooleanField('show on website', default=False)
    position = models.PositiveSmallIntegerField('order on page', default=0)

    class Meta:
        ordering = ['position', 'id']
        verbose_name = 'box'
        verbose_name_plural = '2. Menu boxes'

    def __str__(self):
        return self.name_en

    def missing(self):
        fields = {
            'Arabic name': self.name_ar, 'size (English)': self.size_en, 'size (Arabic)': self.size_ar,
            'price': self.price, 'allergens (English)': self.allergens_en, 'allergens (Arabic)': self.allergens_ar,
        }
        return [label for label, value in fields.items() if not value]

    @property
    def is_ready(self):
        return not self.missing()


class Area(models.Model):
    name_en = models.CharField('name (English)', max_length=80)
    name_ar = models.CharField('name (Arabic)', max_length=80)
    fee = models.DecimalField(
        'delivery fee (KWD)', max_digits=6, decimal_places=3, null=True, blank=True, validators=[MinValueValidator(0)],
        help_text='0 = free delivery. While empty, customers cannot choose this area.',
    )
    is_active = models.BooleanField('we deliver here', default=True)
    position = models.PositiveSmallIntegerField('order in list', default=0)

    class Meta:
        ordering = ['position', 'name_en']
        verbose_name = 'delivery area'
        verbose_name_plural = '3. Delivery areas'

    def __str__(self):
        return self.name_en


class Order(models.Model):
    STATUSES = [
        ('new', 'New'), ('confirmed', 'Confirmed'), ('preparing', 'Preparing'),
        ('out', 'Out for delivery'), ('delivered', 'Delivered'), ('cancelled', 'Cancelled'),
    ]
    reference = models.CharField(max_length=20, unique=True, editable=False)
    status = models.CharField(max_length=12, choices=STATUSES, default='new', db_index=True)
    cash_collected = models.BooleanField(default=False)

    delivery_date = models.DateField(db_index=True)
    area = models.ForeignKey(Area, on_delete=models.PROTECT)
    address = models.CharField(max_length=250)
    full_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=20)
    notes = models.TextField(max_length=500, blank=True)
    language = models.CharField(max_length=2, choices=[('en', 'English'), ('ar', 'Arabic')], default='en')

    # Saved at order time, so later price changes never alter old orders
    delivery_fee = models.DecimalField(max_digits=6, decimal_places=3)
    total = models.DecimalField('total (KWD)', max_digits=9, decimal_places=3)

    internal_notes = models.TextField('team notes', blank=True, help_text='Only visible to staff.')
    ip_address = models.GenericIPAddressField(null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'order'
        verbose_name_plural = '4. Orders'

    def __str__(self):
        return f'{self.reference} · {self.full_name}'

    def save(self, *args, **kwargs):
        while not self.reference:
            ref = f"LM-{timezone.localdate():%y%m%d}-{''.join(secrets.choice(_ALPHABET) for _ in range(4))}"
            if not Order.objects.filter(reference=ref).exists():
                self.reference = ref
        super().save(*args, **kwargs)

    @property
    def items_display(self):
        return ', '.join(f'{i.quantity} × {i.name}' for i in self.items.all()) or '—'


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name='items', on_delete=models.CASCADE)
    box = models.ForeignKey(Box, null=True, on_delete=models.SET_NULL)
    name = models.CharField(max_length=170)
    unit_price = models.DecimalField(max_digits=7, decimal_places=3)
    quantity = models.PositiveIntegerField()

    def __str__(self):
        return f'{self.quantity} × {self.name}'
