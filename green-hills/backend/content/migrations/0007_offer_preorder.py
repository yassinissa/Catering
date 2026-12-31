from django.db import migrations, models


def forwards(apps, schema_editor):
    """The homepage button now opens the pre-order page. A text already edited in the admin is kept."""
    text = apps.get_model('content', 'SiteText').objects.filter(key='offer.cta').first()
    if not text:
        return
    en, ar = 'Pre-order now', 'اطلب مسبقًا الآن'
    if text.en == text.default_en and text.ar == text.default_ar:
        text.en, text.ar = en, ar
    text.default_en, text.default_ar = en, ar
    text.save()


class Migration(migrations.Migration):
    dependencies = [('content', '0006_luma_ramadan_offer')]
    operations = [
        migrations.AddField('offeritem', 'size_en', models.CharField(blank=True, help_text='Optional. Example: serves 8 to 10', max_length=80, verbose_name='size (English)')),
        migrations.AddField('offeritem', 'size_ar', models.CharField(blank=True, max_length=80, verbose_name='size (Arabic)')),
        migrations.AddField('offeritem', 'allergens_en', models.CharField(blank=True, help_text='Needed before customers can pre-order it. Example: Milk, eggs, gluten, nuts. Write "None" if there are none.', max_length=200, verbose_name='allergens (English)')),
        migrations.AddField('offeritem', 'allergens_ar', models.CharField(blank=True, max_length=200, verbose_name='allergens (Arabic)')),
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
