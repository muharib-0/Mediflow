from django.conf import settings
from django.core.mail import send_mail

try:
    from celery import shared_task
except ImportError:
    # Development-only compatibility path when `pip install -r requirements.txt`
    # has not yet been run. It preserves the .delay API but executes inline.
    def shared_task(*args, **kwargs):
        def decorate(func):
            func.delay = func
            return func
        return decorate


@shared_task(autoretry_for=(Exception,), retry_backoff=True, retry_kwargs={'max_retries': 3})
def send_verification_otp_email(email, code):
    """Deliver a short-lived registration code without storing it in plain text."""
    send_mail(
        subject='Your Mediflow verification code',
        message=(f'Your Mediflow email verification code is {code}. '
                 'It expires in 10 minutes. Do not share this code with anyone.'),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email],
        fail_silently=False,
    )
