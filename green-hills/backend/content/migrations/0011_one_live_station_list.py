"""
Shows the Japanese & Chinese packages in the same list as the other live stations, without the restaurant's name.
Names and texts already changed in the admin are kept.
"""
from django.db import migrations, models

PACKAGES = [
    ('Wok n Roll 15 KD menu', 'قائمة ووك أند رول ١٥ د.ك', 'Japanese & Chinese Live Station', 'المحطة اليابانية والصينية الحية'),
    ('Wok n Roll 20 KD menu', 'قائمة ووك أند رول ٢٠ د.ك', 'Classic Japanese & Chinese Live Station', 'المحطة اليابانية والصينية الكلاسيكية'),
    ('Wok n Roll 25 KD menu', 'قائمة ووك أند رول ٢٥ د.ك', 'Signature Japanese & Chinese Live Station', 'المحطة اليابانية والصينية المميزة'),
    ('Wok n Roll 30 KD menu', 'قائمة ووك أند رول ٣٠ د.ك', 'Premium Japanese & Chinese Live Station', 'المحطة اليابانية والصينية الفاخرة'),
]
# Same wording as STRINGS.menus in frontend/src/content/strings.js
TEXTS = [
    ('menus.title', 'Pick your *live station.*', 'اختر *محطتك الحية.*'),
    ('menus.fullTitle', 'The full Japanese & Chinese menu', 'القائمة اليابانية والصينية الكاملة'),
]
UNUSED = ['menus.live', 'menus.wnr', 'menus.liveNote', 'menus.wnrNote']  # labels of the two tabs that are gone


def forwards(apps, schema_editor):
    MenuPackage = apps.get_model('content', 'MenuPackage')
    SiteText = apps.get_model('content', 'SiteText')

    MenuPackage.objects.filter(group='wnr').update(group='asian')
    for old_en, old_ar, en, ar in PACKAGES:
        MenuPackage.objects.filter(name_en=old_en).update(name_en=en)
        MenuPackage.objects.filter(name_ar=old_ar).update(name_ar=ar)

    for key, en, ar in TEXTS:
        for text in SiteText.objects.filter(key=key):
            if text.en == text.default_en:
                text.en = en
            if text.ar == text.default_ar:
                text.ar = ar
            text.default_en, text.default_ar = en, ar
            text.save()
    SiteText.objects.filter(key__in=UNUSED).delete()


class Migration(migrations.Migration):
    dependencies = [('content', '0010_dish_photos')]
    operations = [
        migrations.AlterModelOptions('menucategory', {
            'ordering': ['order', 'id'], 'abstract': False,
            'verbose_name': 'Japanese & Chinese menu category', 'verbose_name_plural': 'Japanese & Chinese menu categories',
        }),
        migrations.AlterModelOptions('menudish', {
            'ordering': ['category__order', 'category_id', 'order', 'id'],
            'verbose_name': 'Japanese & Chinese dish', 'verbose_name_plural': 'Japanese & Chinese dishes',
        }),
        migrations.AlterModelOptions('menupackage', {'ordering': ['order', 'id'], 'abstract': False, 'verbose_name': 'menu package'}),
        migrations.AlterField('menupackage', 'group', models.CharField(
            'type', max_length=10,
            choices=[
                ('live', 'BBQ & other stations (price shown as "from")'),
                ('asian', 'Japanese & Chinese (fixed price, with dish photos)'),
            ],
        )),
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
