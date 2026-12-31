"""
Adds the catering packages (live stations and Wok n Roll set menus), the full Wok n Roll menu and the section's texts.
The menus come from the two spreadsheets of December 2026, see seed/menus.json.
"""
import json
from decimal import Decimal
from pathlib import Path

from django.db import migrations
from django.db.models import F

SEED = Path(__file__).resolve().parent.parent / 'seed' / 'menus.json'

# Same order and wording as STRINGS.menus in frontend/src/content/strings.js
TEXTS = [
    ('menus.eyebrow', 'Menus & packages', 'القوائم والباقات'),
    ('menus.title', 'Pick a station, *or a whole sushi spread.*', 'اختر محطة حية، *أو مائدة سوشي كاملة.*'),
    ('menus.lead', 'Every package lists exactly what we bring for 20 guests. Tell us your number and we adjust the quantities.', 'كل باقة توضّح بالضبط ما نحضره لعشرين ضيفًا. أخبرنا بعدد ضيوفك ونعدّل الكميات.'),
    ('menus.live', 'Live BBQ & stations', 'الشواء والمحطات الحية'),
    ('menus.wnr', 'Wok n Roll', 'ووك أند رول'),
    ('menus.liveNote', 'Starting prices per guest.', 'الأسعار تبدأ من المبلغ المذكور للضيف.'),
    ('menus.wnrNote', 'Japanese and Chinese catering by our own restaurant, Wok n Roll.', 'تموين ياباني وصيني من مطعمنا ووك أند رول.'),
    ('menus.from', 'from', 'من'),
    ('menus.perGuest', 'per guest', 'للضيف'),
    ('menus.onRequest', 'Price on request', 'السعر عند الطلب'),
    ('menus.equipment', 'We bring', 'نحضر معنا'),
    ('menus.cta', 'Book this menu', 'احجز هذه القائمة'),
    ('menus.fullTitle', 'The full Wok n Roll menu', 'قائمة ووك أند رول الكاملة'),
    ('menus.fullLead', 'Build your own spread from every dish we cater, from soups and maki to teppanyaki and dessert.', 'كوّن مائدتك من كل الأطباق التي نقدّمها، من الشوربات والماكي إلى التيبانياكي والحلويات.'),
    ('menus.fullOpen', 'See every dish', 'تصفّح كل الأطباق'),
    ('menus.currency', 'KD', 'د.ك'),
]


def insert_texts(SiteText, after_key, section, texts):
    """Puts new texts right after an existing one in the admin list."""
    before = SiteText.objects.filter(key=after_key).first()
    start = before.position + 1 if before else 0
    SiteText.objects.filter(position__gte=start).update(position=F('position') + len(texts))
    for i, (key, en, ar) in enumerate(texts):
        SiteText.objects.get_or_create(
            key=key,
            defaults={'section': section, 'position': start + i, 'en': en, 'ar': ar, 'default_en': en, 'default_ar': ar},
        )


def forwards(apps, schema_editor):
    MenuPackage = apps.get_model('content', 'MenuPackage')
    PackageSection = apps.get_model('content', 'PackageSection')
    MenuCategory = apps.get_model('content', 'MenuCategory')
    MenuDish = apps.get_model('content', 'MenuDish')
    Cuisine = apps.get_model('content', 'Cuisine')
    SiteText = apps.get_model('content', 'SiteText')
    data = json.loads(SEED.read_text(encoding='utf-8'))
    cuisines = {c.slug: c for c in Cuisine.objects.all()}

    if not MenuPackage.objects.exists():
        for i, p in enumerate(data['packages']):
            package = MenuPackage.objects.create(
                order=i, group=p['group'], name_en=p['en'], name_ar=p['ar'], text_en=p['text_en'], text_ar=p['text_ar'],
                price=Decimal(p['price']), serves=p['serves'], min_guests=p['min_guests'],
                equipment_en=p['equipment_en'], equipment_ar=p['equipment_ar'], cuisine=cuisines.get(p['cuisine']),
            )
            PackageSection.objects.bulk_create(
                PackageSection(package=package, order=j, title_en=s['en'], title_ar=s['ar'], items_en=s['items_en'], items_ar=s['items_ar'])
                for j, s in enumerate(p['sections'])
            )

    if not MenuCategory.objects.exists():
        for i, c in enumerate(data['categories']):
            category = MenuCategory.objects.create(order=i, name_en=c['en'], name_ar=c['ar'])
            MenuDish.objects.bulk_create(
                MenuDish(
                    category=category, order=j, name_en=d['en'], name_ar=d['ar'],
                    price=Decimal(d['price']) if d['price'] else None, is_active=not d.get('hidden', False),
                )
                for j, d in enumerate(c['dishes'])
            )

    insert_texts(SiteText, 'nav.cuisines', 'nav', [('nav.menus', 'Menus', 'القوائم')])
    insert_texts(SiteText, 'services.title', 'menus', TEXTS)


class Migration(migrations.Migration):
    dependencies = [('content', '0008_menus')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
