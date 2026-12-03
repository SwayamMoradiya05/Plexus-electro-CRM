from django.contrib.auth import get_user_model
from django.test import TestCase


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

    def test_logout_clears_session_and_redirects_to_login(self):
        self.client.force_login(self.user)

        response = self.client.post('/logout/')

        self.assertRedirects(response, '/login/')
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_login_page_has_no_registration_link(self):
        response = self.client.get('/login/')

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'crm/login.html')
        self.assertNotContains(response, 'register')
