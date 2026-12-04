import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils import timezone

from .forms import PasswordResetForm, PasswordResetRequestForm, RegistrationForm
from .models import PasswordResetOTP, Registration

OTP_LENGTH = 6
OTP_LIFETIME = timedelta(minutes=10)
OTP_RESEND_DELAY = timedelta(seconds=60)
OTP_MAX_ATTEMPTS = 5


@login_required
def dashboard(request):
    return render(request, 'crm/dashboard.html')


def register(request):
    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            name = form.cleaned_data['name']
            email = form.cleaned_data['email']
            password = form.cleaned_data['password']
            user_model = get_user_model()
            with transaction.atomic():
                user = user_model.objects.create_user(
                    username=email,
                    email=email,
                    first_name=name,
                    password=password,
                )
                Registration.objects.create(user=user, name=name, email=email)
            messages.success(request, 'Your account has been created. Please sign in.')
            return redirect('login')
    else:
        form = RegistrationForm()

    return render(request, 'crm/register.html', {'form': form})


def forgot_password(request):
    if request.method == 'POST':
        request.session.pop('password_reset_registration_id', None)
        form = PasswordResetRequestForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email'].strip().lower()

            with transaction.atomic():
                registration = Registration.objects.select_for_update().filter(
                    email__iexact=email,
                ).first()
                if registration:
                    now = timezone.now()
                    reset_otp = PasswordResetOTP.objects.select_for_update().filter(
                        registration=registration,
                    ).first()
                    should_send = not (
                        reset_otp
                        and reset_otp.used_at is None
                        and reset_otp.expires_at > now
                        and reset_otp.created_at > now - OTP_RESEND_DELAY
                    )

                    if should_send:
                        otp = f'{secrets.randbelow(10 ** OTP_LENGTH):0{OTP_LENGTH}d}'
                        if reset_otp is None:
                            reset_otp = PasswordResetOTP(registration=registration)
                        reset_otp.otp_hash = make_password(otp)
                        reset_otp.created_at = now
                        reset_otp.expires_at = now + OTP_LIFETIME
                        reset_otp.attempts = 0
                        reset_otp.used_at = None
                        reset_otp.save()

                        sent_count = send_mail(
                            subject='Your Plexus Electro CRM password reset code',
                            message=(
                                f'Your verification code is {otp}. '
                                'It expires in 10 minutes. If you did not request '
                                'a password reset, you can ignore this email.'
                            ),
                            from_email=settings.DEFAULT_FROM_EMAIL,
                            recipient_list=[registration.email],
                            fail_silently=False,
                        )
                        if sent_count != 1:
                            raise RuntimeError('The password reset email was not sent.')

                    request.session['password_reset_registration_id'] = registration.pk

            messages.success(
                request,
                'If an account exists for that email, a verification code has been sent.',
            )
            return redirect('verify_otp')
    else:
        request.session.pop('password_reset_registration_id', None)
        form = PasswordResetRequestForm()

    return render(request, 'crm/forgot_password.html', {'form': form})


def verify_otp(request):
    registration_id = request.session.get('password_reset_registration_id')
    registration = Registration.objects.filter(pk=registration_id).first()
    form = PasswordResetForm(user=registration.user if registration else None)

    if request.method == 'POST':
        if registration is None:
            messages.error(request, 'This reset request is invalid or has expired.')
            return redirect('forgot_password')

        form = PasswordResetForm(
            request.POST,
            user=registration.user,
        )
        if form.is_valid():
            now = timezone.now()
            reset_succeeded = False
            with transaction.atomic():
                reset_otp = PasswordResetOTP.objects.select_for_update().filter(
                    registration=registration,
                ).first()
                if (
                    reset_otp
                    and reset_otp.used_at is None
                    and reset_otp.expires_at > now
                    and reset_otp.attempts < OTP_MAX_ATTEMPTS
                ):
                    if check_password(form.cleaned_data['otp'], reset_otp.otp_hash):
                        user_model = get_user_model()
                        user = user_model.objects.select_for_update().get(
                            pk=registration.user_id,
                        )
                        user.set_password(form.cleaned_data['new_password'])
                        user.save(update_fields=['password'])
                        reset_otp.used_at = now
                        reset_otp.save(update_fields=['used_at'])
                        reset_succeeded = True
                    else:
                        reset_otp.attempts += 1
                        reset_otp.save(update_fields=['attempts'])

            if reset_succeeded:
                request.session.pop('password_reset_registration_id', None)
                messages.success(request, 'Your password has been reset. Please sign in.')
                return redirect('login')

            form.add_error(
                None,
                'The code is invalid, expired, or has reached its attempt limit.',
            )

    return render(request, 'crm/verify_otp.html', {'form': form})
