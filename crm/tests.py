import re

from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import check_password
from django.core import mail
from django.test import TestCase
from django.test.utils import override_settings

from .models import PasswordResetOTP, Registration


class AdminAuthenticationTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='admin',
            password='test-password-123',
        )

    def test_dashboard_redirects_to_login_when_unauthenticated(self):
        response = self.client.get('/')

        self.assertRedirects(response, '/login/?next=/')

    def test_login_authenticates_and_redirects_to_dashboard(self):
        response = self.client.post(
            '/login/',
            {'username': 'admin', 'password': 'test-password-123'},
        )

        self.assertRedirects(response, '/')
        self.assertIn('_auth_user_id', self.client.session)

    def test_dashboard_is_available_after_login(self):
        self.client.force_login(self.user)

        response = self.client.get('/')

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'crm/dashboard.html')
        self.assertContains(response, 'bootstrap@5.3.3')
        self.assertContains(response, 'class="navbar navbar-expand')
        self.assertContains(response, 'offcanvas-lg offcanvas-start')
        self.assertContains(response, 'crm/css/app.css')
        self.assertContains(response, 'Sample data')
        self.assertContains(response, 'Pipeline performance')

    def test_logout_clears_session_and_redirects_to_login(self):
        self.client.force_login(self.user)

        response = self.client.post('/logout/')

        self.assertRedirects(response, '/login/')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_login_page_links_to_registration_and_password_reset(self):
        response = self.client.get('/login/')

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'crm/login.html')
        self.assertContains(response, 'Create an account')
        self.assertContains(response, 'Forgot password?')
        self.assertContains(response, 'A clearer view of every customer conversation.')
        self.assertContains(response, 'crm/css/app.css')


class RegistrationAndPasswordResetTests(TestCase):
    password = 'D7!zQp9#Lm2@rT8'

    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='customer@example.com',
            email='customer@example.com',
            password=self.password,
        )
        self.registration = Registration.objects.create(
            user=self.user,
            name='CRM Customer',
            email='customer@example.com',
        )

    def test_registration_creates_user_with_hashed_password_and_profile(self):
        response = self.client.post(
            '/register/',
            {
                'name': 'New Customer',
                'email': 'new.customer@example.com',
                'password': self.password,
                'confirm_password': self.password,
            },
        )

        self.assertRedirects(response, '/login/')
        user = get_user_model().objects.get(username='new.customer@example.com')
        self.assertTrue(user.check_password(self.password))
        self.assertNotEqual(user.password, self.password)
        self.assertEqual(user.registration.name, 'New Customer')
        self.assertEqual(user.registration.email, 'new.customer@example.com')
        response = self.client.post(
            '/login/',
            {'username': 'NEW.CUSTOMER@EXAMPLE.COM', 'password': self.password},
        )
        self.assertRedirects(response, '/')

    def test_registration_rejects_mismatched_passwords(self):
        response = self.client.post(
            '/register/',
            {
                'name': 'New Customer',
                'email': 'new.customer@example.com',
                'password': self.password,
                'confirm_password': 'A-different-password-73!',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'The passwords do not match.')
        self.assertFalse(
            get_user_model().objects.filter(email='new.customer@example.com').exists()
        )

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_forgot_password_sends_hashed_otp_to_registered_email(self):
        response = self.client.post(
            '/forgot-password/',
            {'email': self.registration.email},
        )

        self.assertRedirects(response, '/verify-otp/')
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.registration.email])
        otp = re.search(r'\b\d{6}\b', mail.outbox[0].body).group()
        reset_otp = PasswordResetOTP.objects.get(registration=self.registration)
        self.assertTrue(check_password(otp, reset_otp.otp_hash))
        self.assertNotIn(otp, reset_otp.otp_hash)
        self.assertIn('password_reset_registration_id', self.client.session)

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_otp_resets_password_and_cannot_be_reused(self):
        self.client.post('/forgot-password/', {'email': self.registration.email})
        otp = re.search(r'\b\d{6}\b', mail.outbox[0].body).group()
        new_password = 'N3w!Secure-Phrase-74'
        response = self.client.post(
            '/verify-otp/',
            {
                'otp': otp,
                'new_password': new_password,
                'confirm_password': new_password,
            },
        )

        self.assertRedirects(response, '/login/')
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_password))
        reset_otp = PasswordResetOTP.objects.get(registration=self.registration)
        self.assertIsNotNone(reset_otp.used_at)

        response = self.client.post(
            '/verify-otp/',
            {
                'otp': otp,
                'new_password': self.password,
                'confirm_password': self.password,
            },
        )
        self.assertRedirects(response, '/forgot-password/')
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new_password))

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_forgot_password_does_not_disclose_unknown_email(self):
        response = self.client.post(
            '/forgot-password/',
            {'email': 'unknown@example.com'},
        )

        self.assertRedirects(response, '/verify-otp/')
        self.assertEqual(len(mail.outbox), 0)
        response = self.client.get('/verify-otp/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            'Use the 6-digit code sent to your registered email',
        )
