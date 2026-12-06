import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('appointments', '0006_move_rows_into_clinic'),
    ]

    operations = [
        migrations.AlterField(
            model_name='appointment', name='clinic',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='+', to='clinic.clinic'),
        ),
        migrations.AlterField(
            model_name='patientrecordaccess', name='clinic',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='+', to='clinic.clinic'),
        ),
    ]
