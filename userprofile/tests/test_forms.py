from django.test import TestCase
from ..forms import CustomUserCreationForm, ProfileUpdateForm


class CustomUserCreationFormTest(TestCase):
    def test_valid_form(self):
        form_data = {
            'username': 'newuser',
            'email': 'newuser@example.com',
            'first_name': 'John',
            'last_name': 'Doe',
            'password1': 'SecurePass123!',
            'password2': 'SecurePass123!',
            'gdpr_consent': True,
        }
        form = CustomUserCreationForm(data=form_data)
        self.assertTrue(form.is_valid())

    def test_gdpr_required(self):
        form_data = {
            'username': 'newuser',
            'email': 'newuser@example.com',
            'password1': 'SecurePass123!',
            'password2': 'SecurePass123!',
            'gdpr_consent': False,
        }
        form = CustomUserCreationForm(data=form_data)
        self.assertFalse(form.is_valid())


class ProfileUpdateFormTest(TestCase):
    def test_valid_form(self):
        from django.contrib.auth import get_user_model
        User = get_user_model()
        user = User.objects.create_user(username='testuser', password='testpass')
        form = ProfileUpdateForm(data={'first_name': 'Updated', 'last_name': 'Name'}, instance=user)
        self.assertTrue(form.is_valid())