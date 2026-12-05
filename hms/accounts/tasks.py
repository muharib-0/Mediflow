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
