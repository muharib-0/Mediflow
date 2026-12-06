"""Every existing account moves into the install's one clinic (see clinic 0002).

Existing superusers become that clinic's admins. Mediflow's own provider
account is created afterwards with `createsuperuser` (no clinic).
"""
from django.db import migrations


def move_users(apps, schema_editor):
    Clinic = apps.get_model('clinic', 'Clinic')
    User = apps.get_model('accounts', 'User')
    clinic = Clinic.objects.first()
    if clinic is None:
        return
    User.objects.filter(clinic__isnull=True).update(clinic=clinic)
    # The old marker for a solo practice's owner was is_staff on a doctor.
    User.objects.filter(role='doctor', is_staff=True).update(manages_clinic=True)


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0005_user_clinic'),
    ]

    operations = [
        migrations.RunPython(move_users, migrations.RunPython.noop),
    ]
