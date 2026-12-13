import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('doctors', '0006_move_rows_into_clinic'),
    ]

    operations = [
        migrations.AlterField(
            model_name='department', name='clinic',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='departments', to='clinic.clinic'),
        ),
        migrations.AlterField(
            model_name='feegrade', name='clinic',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='fee_grades', to='clinic.clinic'),
        ),
        migrations.AlterField(
            model_name='availability', name='clinic',
            field=models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='+', to='clinic.clinic'),
        ),
        migrations.AddConstraint(
            model_name='department',
            constraint=models.UniqueConstraint(fields=('clinic', 'slug'), name='unique_department_slug_per_clinic'),
        ),
        migrations.AddConstraint(
            model_name='department',
            constraint=models.UniqueConstraint(fields=('clinic', 'name'), name='unique_department_name_per_clinic'),
        ),
        migrations.AddConstraint(
            model_name='department',
            constraint=models.UniqueConstraint(fields=('clinic', 'code'), name='unique_department_code_per_clinic'),
        ),
        migrations.AddConstraint(
            model_name='feegrade',
            constraint=models.UniqueConstraint(fields=('clinic', 'name'), name='unique_fee_grade_name_per_clinic'),
        ),
    ]
