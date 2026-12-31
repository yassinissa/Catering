from django.db import migrations

AREAS = [
    ('Capital', 'العاصمة'), ('Hawalli', 'حولي'), ('Farwaniya', 'الفروانية'),
    ('Mubarak Al-Kabeer', 'مبارك الكبير'), ('Ahmadi', 'الأحمدي'), ('Jahra', 'الجهراء'),
]


def seed(apps, schema_editor):
    """Drafts to fill in from the admin. Nothing here is visible to customers."""
    apps.get_model('luma', 'Offer').objects.get_or_create(pk=1)
    Box, Area = apps.get_model('luma', 'Box'), apps.get_model('luma', 'Area')
    for i in (1, 2, 3):
        Box.objects.create(name_en=f'DRAFT box {i}', position=i)
    for i, (en, ar) in enumerate(AREAS, 1):
        Area.objects.create(name_en=en, name_ar=ar, position=i)


class Migration(migrations.Migration):
    dependencies = [('luma', '0001_initial')]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
