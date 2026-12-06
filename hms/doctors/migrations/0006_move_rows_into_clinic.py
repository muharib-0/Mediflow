"""Existing departments, fee grades and slots join the install's one clinic.

On a fresh install there is no clinic yet: the global seed rows from 0003/0004
are removed, because every new clinic now gets its own copy
(clinic/defaults.py).
"""
from django.db import migrations


def move_rows(apps, schema_editor):
    Clinic = apps.get_model('clinic', 'Clinic')
    clinic = Clinic.objects.first()
    names = ('Department', 'FeeGrade', 'Availability')
    models = [apps.get_model('doctors', name) for name in names]
    if clinic is None:
        for model in models:
            model.objects.all().delete()
        return
    for model in models:
        model.objects.filter(clinic__isnull=True).update(clinic=clinic)


class Migration(migrations.Migration):

    dependencies = [
        ('doctors', '0005_clinic_columns'),
    ]

    operations = [
        migrations.RunPython(move_rows, migrations.RunPython.noop),
    ]
