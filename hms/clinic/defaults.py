"""What a new clinic starts with. Admins edit everything afterwards."""

# slug, name, code, colour, patient label. Colours are dark enough for white text.
DEFAULT_DEPARTMENTS = [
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

# Typical designations in an Indian multi-specialty hospital: name, fee, suggested from N years.
DEFAULT_FEE_GRADES = [
    ('Consultant', '500.00', 0),
    ('Senior Consultant', '800.00', 8),
    ('Head of Department', '1200.00', 15),
]


def seed_clinic_defaults(clinic):
    """Departments for everyone (a solo doctor picks one as their specialty);
    fee grades only for hospitals, where the admin prices visits."""
    from doctors.models import Department, FeeGrade

    for order, (slug, name, code, color, label) in enumerate(DEFAULT_DEPARTMENTS):
        Department.objects.get_or_create(
            clinic=clinic, slug=slug,
            defaults={'name': name, 'code': code, 'color': color, 'patient_label': label, 'display_order': order},
        )
    if not clinic.is_solo:
        for order, (name, fee, years) in enumerate(DEFAULT_FEE_GRADES, start=1):
            FeeGrade.objects.get_or_create(
                clinic=clinic, name=name,
                defaults={'fee': fee, 'min_experience_years': years, 'display_order': order},
            )
