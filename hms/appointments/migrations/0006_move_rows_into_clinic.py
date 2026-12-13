from django.db import migrations


def move_rows(apps, schema_editor):
    Clinic = apps.get_model('clinic', 'Clinic')
    clinic = Clinic.objects.first()
    if clinic is None:
        return  # fresh install: no appointments yet
    for name in ('Appointment', 'PatientRecordAccess'):
        apps.get_model('appointments', name).objects.filter(clinic__isnull=True).update(clinic=clinic)


class Migration(migrations.Migration):

    dependencies = [
        ('appointments', '0005_clinic_columns'),
    ]

    operations = [
        migrations.RunPython(move_rows, migrations.RunPython.noop),
    ]
