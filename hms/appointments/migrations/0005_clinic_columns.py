import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('appointments', '0004_patient_record_access_log'),
        ('clinic', '0002_clinic_tenants'),
        ('doctors', '0007_clinic_required'),
    ]

    operations = [
        migrations.AddField(
            model_name='appointment', name='clinic',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name='+', to='clinic.clinic'),
        ),
        migrations.AddField(
            model_name='patientrecordaccess', name='clinic',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name='+', to='clinic.clinic'),
        ),
    ]
