"""Everything the website shows that is editable in the admin, as one JSON-ready dict."""
from urllib.parse import quote_plus

from django.db.models import Prefetch

from .models import (
    Brand, Cuisine, EventType, MenuCategory, MenuDish, MenuPackage, OfferItem, RamadanPackage, Reel, Service, SiteSettings,
    SiteText, SocialLink, file_url,
)


def _bi(en, ar):
    return {'en': en, 'ar': ar}


def _maps(brand, branch):
    if branch.maps_url:
        return branch.maps_url
    return f'https://www.google.com/maps/search/?api=1&query={quote_plus(f"{brand.name} {branch.name_en}, Kuwait")}'


def _price(value):
    return None if value is None else str(value)


def _lines(text):
    return [line.strip() for line in text.splitlines() if line.strip()]


def _dish_photos():
    """English dish name → photo, for every visible dish that has one."""
    dishes = MenuDish.objects.filter(is_active=True, category__is_active=True).exclude(image='', image_builtin='')
    return {d.name_en: {'name': _bi(d.name_en, d.name_ar), 'image': file_url(d.image, d.image_builtin)} for d in dishes}


def _package(p, photos):
    # "3 × Dragon Maki" → the photo of Dragon Maki
    names = [line.split('×')[-1].strip() for s in p.sections.all() for line in _lines(s.items_en)] if p.group == p.ASIAN else []
    return {
        'photos': [photos[n] for n in dict.fromkeys(names) if n in photos],
        'id': p.pk, 'group': p.group, 'name': _bi(p.name_en, p.name_ar), 'text': _bi(p.text_en, p.text_ar),
        'price': _price(p.price), 'serves': p.serves, 'minGuests': p.min_guests, 'equipment': _bi(p.equipment_en, p.equipment_ar),
        'cuisine': p.cuisine.slug if p.cuisine and p.cuisine.is_active else None, 'image': file_url(p.image),
        'sections': [
            {'title': _bi(s.title_en, s.title_ar), 'items': _bi(_lines(s.items_en), _lines(s.items_ar))} for s in p.sections.all()
        ],
    }


def full_menu():
    """The whole Japanese & Chinese menu. Loaded only when a visitor opens it, because it is long."""
    dishes = Prefetch('dishes', MenuDish.objects.filter(is_active=True))
    categories = [
        {
            'id': c.pk, 'name': _bi(c.name_en, c.name_ar),
            'dishes': [
                {'id': d.pk, 'name': _bi(d.name_en, d.name_ar), 'price': _price(d.price), 'image': file_url(d.image, d.image_builtin)}
                for d in c.dishes.all()
            ],
        }
        for c in MenuCategory.objects.filter(is_active=True).prefetch_related(dishes)
    ]
    return {'categories': [c for c in categories if c['dishes']]}


def site_content():
    s = SiteSettings.load()
    dish_photos = _dish_photos()
    return {
        'texts': {t.key: _bi(t.en, t.ar) for t in SiteText.objects.all()},
        'contact': {'phone': s.phone, 'whatsapp': s.whatsapp, 'email': s.email},
        'logo': file_url(s.logo, s.LOGO_BUILTIN),
        'about': {
            'main': {'src': file_url(s.about_image, s.ABOUT_BUILTIN), 'alt': _bi(s.about_image_alt_en, s.about_image_alt_ar)},
            'small': {'src': file_url(s.about_image_small, s.ABOUT_SMALL_BUILTIN), 'alt': _bi(s.about_image_small_alt_en, s.about_image_small_alt_ar)},
        },
        'socials': [
            {'platform': x.platform, 'url': x.url, 'handle': x.handle}
            for x in SocialLink.objects.filter(is_active=True)
        ],
        'reels': [
            {'id': str(r.pk), 'src': r.video_url, 'poster': r.poster_url, 'label': _bi(r.label_en, r.label_ar), 'heroSlot': r.hero_slot}
            for r in Reel.objects.filter(is_active=True)
        ],
        'cuisines': [
            {
                'id': c.slug, 'name': _bi(c.name_en, c.name_ar), 'tagline': _bi(c.tagline_en, c.tagline_ar),
                'image': file_url(c.image, c.image_builtin),
                'dishes': [_bi(d.name_en, d.name_ar) for d in c.dishes.all()],
            }
            for c in Cuisine.objects.filter(is_active=True).prefetch_related('dishes')
        ],
        'services': [
            {'id': x.slug, 'icon': x.icon, 'name': _bi(x.name_en, x.name_ar), 'text': _bi(x.text_en, x.text_ar), 'image': file_url(x.image, x.image_builtin)}
            for x in Service.objects.filter(is_active=True)
        ],
        'events': [
            {'id': x.slug, 'icon': x.icon, 'name': _bi(x.name_en, x.name_ar), 'text': _bi(x.text_en, x.text_ar)}
            for x in EventType.objects.filter(is_active=True)
        ],
        'ramadan': [
            {'id': str(x.pk), 'name': _bi(x.name_en, x.name_ar), 'time': _bi(x.time_en, x.time_ar), 'text': _bi(x.text_en, x.text_ar), 'image': file_url(x.image, x.image_builtin)}
            for x in RamadanPackage.objects.filter(is_active=True)
        ],
        'packages': [
            _package(p, dish_photos)
            for p in MenuPackage.objects.filter(is_active=True).select_related('cuisine').prefetch_related('sections')
        ],
        'hasFullMenu': MenuDish.objects.filter(is_active=True, category__is_active=True).exists(),
        'offer': [
            {'id': str(x.pk), 'category': x.category, 'name': _bi(x.name_en, x.name_ar), 'price': str(x.price), 'image': file_url(x.image, x.image_builtin)}
            for x in OfferItem.objects.filter(is_active=True)
        ],
        'brands': [
            {
                'id': str(b.pk), 'name': b.name, 'logo': file_url(b.logo, b.logo_builtin),
                'instagram': b.instagram, 'handle': b.handle, 'hotline': b.hotline_list,
                'branches': [
                    {
                        'name': _bi(br.name_en, br.name_ar),
                        'hours': _bi(br.hours_en, br.hours_ar) if (br.hours_en or br.hours_ar) else '',
                        'phone': br.phone,
                        'maps': _maps(b, br),
                    }
                    for br in b.branches.all()
                ],
            }
            for b in Brand.objects.filter(is_active=True).prefetch_related('branches')
        ],
    }
