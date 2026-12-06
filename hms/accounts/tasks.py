from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail


@shared_task(autoretry_for=(Exception,), retry_backoff=True, retry_kwargs={'max_retries': 3})
def send_verification_otp_email(email, code):
    """Deliver a short-lived registration code. Only its hash is stored in the database."""
    send_mail(
        subject='Your Mediflow verification code',
        message=(f'Your Mediflow email verification code is {code}. '
                 'It expires in 10 minutes. Do not share this code with anyone.'),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email],
        fail_silently=False,
    )


@shared_task(autoretry_for=(Exception,), retry_backoff=True, retry_kwargs={'max_retries': 3})
def send_doctor_invite_email(email, doctor_name, clinic_name, link):
    """The admin added this doctor: a link to set a password and join."""
    send_mail(
        subject=f'You have been invited to join {clinic_name} on Mediflow',
        message=(f'Hello {doctor_name},\n\n'
                 f'{clinic_name} has added you as a doctor on Mediflow. '
                 f'Set your password and finish your profile here:\n\n{link}\n\n'
                 'The link works once and expires in 3 days. If you were not expecting this, ignore this email.'),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email],
        fail_silently=False,
    )
