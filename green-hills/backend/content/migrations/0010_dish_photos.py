"""Adds the first Wok n Roll dish photos (frontend/public/media/dishes). A photo uploaded in the admin replaces them."""
import django.core.validators
from django.db import migrations, models

import content.models

PHOTOS = [
    ('3 bod Maki', '3-bod-maki'),
    ('California Maki', 'california-maki'),
    ('Cocktail Maki', 'cocktail-maki'),
    ('Crab Style Maki', 'crab-style-maki'),
    ('Crunchy Maki', 'crunchy-maki'),
    ('Dana Maki', 'dana-maki'),
    ('Dragon Maki', 'dragon-maki'),
    ('Greenada Maki', 'greenada-maki'),
    ('Hashem - Oto Maki', 'hashem-oto-maki'),
    ('Kani Kani', 'kani-kani'),
    ('M & M', 'm-m'),
    ('Party Maki', 'party-maki'),
    ('Salmon Avocado', 'salmon-avocado'),
    ('Salmon Jalapeño', 'salmon-jalapeno'),
    ('Shrimp Lovers', 'shrimp-lovers'),
    ('Spicy Caliva', 'spicy-caliva'),
]


def forwards(apps, schema_editor):
    MenuDish = apps.get_model('content', 'MenuDish')
    for name, photo in PHOTOS:
        MenuDish.objects.filter(name_en=name).update(image_builtin=f'dishes/{photo}.jpg')


class Migration(migrations.Migration):
    dependencies = [('content', '0009_menus_data')]
    operations = [
        migrations.AddField('menudish', 'image_builtin', models.CharField(blank=True, editable=False, max_length=200)),
        migrations.AlterField(
            model_name='menudish',
            name='image',
            field=models.FileField(blank=True, help_text='Optional. Square or landscape, about 900px wide. Also shown in the packages that include this dish.', max_length=255, upload_to='dishes', validators=[django.core.validators.FileExtensionValidator(['jpg', 'jpeg', 'png', 'webp']), content.models.MaxFileSize(10)], verbose_name='photo'),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
