import django.core.validators
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('doctors', '0004_fee_grades'),
        ('clinic', '0002_clinic_tenants'),
        ('accounts', '0007_email_unique_per_clinic'),
    ]

    operations = [
        migrations.AddField(
            model_name='department', name='clinic',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name='departments', to='clinic.clinic'),
        ),
        migrations.AddField(
            model_name='feegrade', name='clinic',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name='fee_grades', to='clinic.clinic'),
        ),
        migrations.AddField(
            model_name='availability', name='clinic',
            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, related_name='+', to='clinic.clinic'),
        ),
        # Unique per clinic from now on (constraints added in 0007).
        migrations.AlterField(model_name='department', name='name', field=models.CharField(max_length=80)),
        migrations.AlterField(model_name='department', name='slug', field=models.SlugField(max_length=80)),
        migrations.AlterField(
            model_name='department', name='code',
            field=models.CharField(max_length=4, validators=[django.core.validators.RegexValidator('^[A-Z]{2,4}$', 'Use 2 to 4 capital letters, e.g. DRM.')]),
        ),
        migrations.AlterField(model_name='feegrade', name='name', field=models.CharField(max_length=60)),
    ]
