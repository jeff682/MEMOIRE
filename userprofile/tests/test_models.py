from django.test import TestCase
from django.contrib.auth import get_user_model
from ..constants import UserRole, CONTRIBUTOR_THRESHOLD

User = get_user_model()


class CustomUserModelTest(TestCase):
    def test_create_user(self):
        user = User.objects.create_user(
            username='testuser',
            email='test@example.com',
            password='testpass123'
        )
        self.assertEqual(user.username, 'testuser')
        self.assertEqual(user.role, UserRole.USER)
        self.assertFalse(user.is_contributor)

    def test_create_contributor(self):
        user = User.objects.create_user(
            username='contributor',
            email='contrib@example.com',
            password='testpass123'
        )
        user.role = UserRole.CONTRIBUTOR
        user.save()
        self.assertTrue(user.is_contributor)

    def test_create_superuser(self):
        admin = User.objects.create_superuser(
            username='admin',
            email='admin@example.com',
            password='adminpass123'
        )
        self.assertTrue(admin.is_staff)
        self.assertTrue(admin.is_superuser)

    def test_contributor_eligibility_not_eligible(self):
        user = User.objects.create_user(username='newbie', password='testpass123')
        self.assertFalse(user.check_contributor_eligibility())

    def test_contributor_eligibility_comments(self):
        user = User.objects.create_user(username='commenter', password='testpass123')
        user.approved_comments_count = CONTRIBUTOR_THRESHOLD['min_approved_comments']
        self.assertTrue(user.check_contributor_eligibility())

    def test_contributor_eligibility_reviews(self):
        user = User.objects.create_user(username='reviewer', password='testpass123')
        user.approved_reviews_count = CONTRIBUTOR_THRESHOLD['min_approved_reviews']
        self.assertTrue(user.check_contributor_eligibility())