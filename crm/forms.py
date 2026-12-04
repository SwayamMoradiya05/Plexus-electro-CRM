from django import forms
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.core.exceptions import ValidationError
from django.db.models import Q

from .models import Registration


class BootstrapForm(forms.Form):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs['class'] = 'form-control'


class EmailOrUsernameAuthenticationForm(AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['username'].widget.attrs.update(
            placeholder='you@company.com',
            autocomplete='username',
        )
        self.fields['password'].widget.attrs['autocomplete'] = 'current-password'

    def clean_username(self):
        username = self.cleaned_data.get('username')
        if username and '@' in username:
            return username.strip().lower()
        return username


class RegistrationForm(BootstrapForm):
    name = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={'autocomplete': 'name', 'placeholder': 'Your full name'}),
    )
    email = forms.EmailField(
        max_length=150,
        widget=forms.EmailInput(
            attrs={'autocomplete': 'email', 'placeholder': 'you@company.com'},
        ),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )
    confirm_password = forms.CharField(
        label='Confirm password',
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        user_model = get_user_model()
        if (
            Registration.objects.filter(email__iexact=email).exists()
            or user_model.objects.filter(
                Q(username__iexact=email) | Q(email__iexact=email)
            ).exists()
        ):
            raise ValidationError('An account with this email already exists.')
        return email

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        confirm_password = cleaned_data.get('confirm_password')

        if password and confirm_password and password != confirm_password:
            self.add_error('confirm_password', 'The passwords do not match.')
        if password:
            user_model = get_user_model()
            user = user_model(
                username=cleaned_data.get('email', ''),
                email=cleaned_data.get('email', ''),
                first_name=cleaned_data.get('name', ''),
            )
            try:
                password_validation.validate_password(password, user=user)
            except ValidationError as error:
                self.add_error('password', error)

        return cleaned_data


class PasswordResetRequestForm(BootstrapForm):
    email = forms.EmailField(
        max_length=150,
        widget=forms.EmailInput(
            attrs={'autocomplete': 'email', 'placeholder': 'you@company.com'},
        ),
    )


class PasswordResetForm(BootstrapForm):
    otp = forms.RegexField(
        regex=r'^\d{6}$',
        label='Email verification code',
        widget=forms.TextInput(
            attrs={
                'autocomplete': 'one-time-code',
                'inputmode': 'numeric',
                'maxlength': '6',
                'placeholder': '000000',
            },
        ),
        error_messages={'invalid': 'Enter the 6-digit code from your email.'},
    )
    new_password = forms.CharField(
        label='New password',
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )
    confirm_password = forms.CharField(
        label='Confirm new password',
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned_data = super().clean()
        new_password = cleaned_data.get('new_password')
        confirm_password = cleaned_data.get('confirm_password')

        if new_password and confirm_password and new_password != confirm_password:
            self.add_error('confirm_password', 'The passwords do not match.')
        if new_password:
            try:
                password_validation.validate_password(
                    new_password,
                    user=self.user,
                )
            except ValidationError as error:
                self.add_error('new_password', error)

        return cleaned_data
