"""ClinicSettings (one row for the whole install) becomes Clinic (one row per customer).

An install that already has data gets one clinic, built from its old
settings, and the next migrations move every existing row into it. A fresh
install starts with no clinics: the provider creates them.
"""
from django.db import migrations, models
from django.utils import timezone
from django.utils.text import slugify


def create_default_clinic(apps, schema_editor):
    Clinic = apps.get_model('clinic', 'Clinic')
    ClinicSettings = apps.get_model('clinic', 'ClinicSettings')
    User = apps.get_model('accounts', 'User')
    old = ClinicSettings.objects.filter(pk=1).first()
    if not User.objects.exists() and not (old and old.practice_type):
        return
    name = (old.name if old and old.name else '') or 'My clinic'
    Clinic.objects.create(
        name=name,
        slug=slugify(name)[:40].strip('-') or 'default',
        practice_type=(old.practice_type if old and old.practice_type else 'hospital'),
        status='active',
        activated_at=timezone.now(),
    )


class Migration(migrations.Migration):

    dependencies = [
        ('clinic', '0001_initial'),
        ('accounts', '0004_admin_role'),
    ]

    operations = [
        migrations.CreateModel(
            name='Clinic',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=120)),
                ('slug', models.SlugField(unique=True)),
                ('practice_type', models.CharField(choices=[('hospital', 'Hospital or clinic with several doctors'), ('solo', 'Solo practice')], max_length=10)),
                ('status', models.CharField(choices=[('pending', 'Waiting for setup'), ('active', 'Active'), ('suspended', 'Suspended')], default='pending', max_length=10)),
                ('contact_email', models.EmailField(blank=True, max_length=254)),
                ('setup_code_hash', models.CharField(blank=True, db_index=True, max_length=64)),
                ('setup_code_expires_at', models.DateTimeField(blank=True, null=True)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('activated_at', models.DateTimeField(blank=True, null=True)),
            ],
            options={'db_table': 'clinics', 'ordering': ['name']},
        ),
        migrations.RunPython(create_default_clinic, migrations.RunPython.noop),
        migrations.DeleteModel(name='ClinicSettings'),
    ]
