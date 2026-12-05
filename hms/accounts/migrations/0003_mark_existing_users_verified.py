from django.db import migrations


def mark_existing_users_verified(apps, schema_editor):
    """Accounts created before email verification existed were never sent a code.

    They are already active, so treat them as verified instead of leaving them
    in a state where the resend endpoint can keep emailing them codes.
    """
    User = apps.get_model('accounts', 'User')
    User.objects.filter(is_active=True, email_verified=False).update(email_verified=True)


class Migration(migrations.Migration):
    dependencies = [('accounts', '0002_email_verification')]

    operations = [
        migrations.RunPython(mark_existing_users_verified, migrations.RunPython.noop),
    ]
