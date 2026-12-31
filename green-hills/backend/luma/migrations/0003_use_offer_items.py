from django.db import migrations, models
import django.core.validators
import django.db.models.deletion


class Migration(migrations.Migration):
    """The menu is now the website's own list of Luma cakes and drinks (content.OfferItem) instead of a second list."""

    dependencies = [('luma', '0002_starting_data'), ('content', '0007_offer_preorder')]

    operations = [
        migrations.RemoveField('orderitem', 'box'),
        migrations.DeleteModel('Box'),
        migrations.AddField('orderitem', 'item', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, to='content.offeritem')),
        migrations.AddField('orderitem', 'category', models.CharField(choices=[('cake', 'Whole cake'), ('drink', 'Iced drink')], default='cake', max_length=10), preserve_default=False),
        migrations.AddField('offer', 'drinks_capacity', models.PositiveIntegerField(blank=True, help_text='Optional. Empty = no limit.', null=True, validators=[django.core.validators.MinValueValidator(1)], verbose_name='drinks per day')),
        migrations.AlterField('offer', 'daily_capacity', models.PositiveIntegerField(blank=True, help_text='The most whole cakes the kitchen can prepare for one day. When they are gone, cakes close for that day.', null=True, validators=[django.core.validators.MinValueValidator(1)], verbose_name='cakes per day')),
        migrations.AlterModelOptions('area', {'ordering': ['position', 'name_en'], 'verbose_name': 'delivery area', 'verbose_name_plural': '2. Delivery areas'}),
        migrations.AlterModelOptions('order', {'ordering': ['-created_at'], 'verbose_name': 'order', 'verbose_name_plural': '3. Orders'}),
    ]
