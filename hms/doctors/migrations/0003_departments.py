"""Replace the hard-coded DoctorProfile.specialization choices with a Department table.

Order matters: create departments and the new FK, copy every doctor's old
specialization across, and only then drop the old column.
"""
import django.core.validators
import django.db.models.deletion
from django.db import migrations, models

import doctors.models

# The old SPECIALIZATION_CHOICES, with the department details the new design
# needs. Code colours are dark enough for white text (see validate_code_colour).
DEFAULT_DEPARTMENTS = [
    # slug, name, code, colour, patient label
    ('general', 'General Medicine', 'GEN', '#475569', 'Fever, cough & check-ups'),
    ('cardiology', 'Cardiology', 'CRD', '#c0392b', 'Heart'),
    ('dermatology', 'Dermatology', 'DRM', '#a15c07', 'Skin & hair'),
    ('neurology', 'Neurology', 'NEU', '#6d3fc4', 'Brain & nerves'),
    ('orthopedics', 'Orthopedics', 'ORT', '#0e7490', 'Bones & joints'),
    ('pediatrics', 'Pediatrics', 'PED', '#1d5fd0', 'Children'),
    ('psychiatry', 'Psychiatry', 'PSY', '#86198f', 'Mental health'),
    ('gynecology', 'Gynecology', 'GYN', '#be185d', "Women's health"),
    ('ophthalmology', 'Ophthalmology', 'EYE', '#0f766e', 'Eyes'),
    ('ent', 'ENT (Ear, Nose, Throat)', 'ENT', '#b45309', 'Ear, nose & throat'),
    ('dentistry', 'Dentistry', 'DEN', '#3730a3', 'Teeth'),
    ('other', 'Other', 'OTH', '#4b5563', 'Something else'),
]


def create_departments_and_move_doctors(apps, schema_editor):
    Department = apps.get_model('doctors', 'Department')
    DoctorProfile = apps.get_model('doctors', 'DoctorProfile')
    by_slug = {}
    for order, (slug, name, code, color, label) in enumerate(DEFAULT_DEPARTMENTS):
        by_slug[slug], _ = Department.objects.get_or_create(
            slug=slug,
            defaults={'name': name, 'code': code, 'color': color, 'patient_label': label, 'display_order': order},
        )
    for profile in DoctorProfile.objects.all():
        profile.department = by_slug.get(profile.specialization) or by_slug['other']
        profile.save(update_fields=['department'])


def move_doctors_back(apps, schema_editor):
    DoctorProfile = apps.get_model('doctors', 'DoctorProfile')
    for profile in DoctorProfile.objects.select_related('department'):
        profile.specialization = profile.department.slug if profile.department_id else 'general'
        profile.save(update_fields=['specialization'])


class Migration(migrations.Migration):

    dependencies = [
        ('doctors', '0002_doctor_verification'),
    ]

    operations = [
        migrations.CreateModel(
            name='Department',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('name', models.CharField(max_length=80, unique=True)),
                ('slug', models.SlugField(max_length=80, unique=True)),
                ('code', models.CharField(max_length=4, unique=True, validators=[django.core.validators.RegexValidator('^[A-Z]{2,4}$', 'Use 2 to 4 capital letters, e.g. DRM.')])),
                ('color', models.CharField(max_length=7, validators=[django.core.validators.RegexValidator('^#[0-9a-fA-F]{6}$', 'Use a hex colour like #1d5fd0.'), doctors.models.validate_code_colour])),
                ('patient_label', models.CharField(blank=True, max_length=80)),
                ('location', models.CharField(blank=True, max_length=120)),
                ('description', models.TextField(blank=True)),
                ('is_active', models.BooleanField(default=True)),
                ('display_order', models.PositiveIntegerField(default=0)),
            ],
            options={
                'db_table': 'departments',
                'ordering': ['display_order', 'name'],
            },
        ),
        migrations.AddField(
            model_name='doctorprofile',
            name='room',
            field=models.CharField(blank=True, max_length=40),
        ),
        migrations.AddField(
            model_name='doctorprofile',
            name='department',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name='doctors', to='doctors.department'),
        ),
        migrations.RunPython(create_departments_and_move_doctors, move_doctors_back),
        migrations.RemoveField(
            model_name='doctorprofile',
            name='specialization',
        ),
    ]
