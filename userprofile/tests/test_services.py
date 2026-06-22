from django.test import TestCase
from unittest.mock import patch
from django.contrib.auth import get_user_model
from ..services import check_and_promote_to_contributor, export_user_data
from ..constants import UserRole, CONTRIBUTOR_THRESHOLD

User = get_user_model()


class ServicesTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='regularuser',
            password='testpass123',
            email='user@example.com'
        )

    @patch('userprofile.services.send_mail')
    def test_promote_user_to_contributor(self, mock_send_mail):
        self.user.approved_comments_count = CONTRIBUTOR_THRESHOLD['min_approved_comments']
        promoted = check_and_promote_to_contributor(self.user)
        self.assertTrue(promoted)
        self.user.refresh_from_db()
        self.assertEqual(self.user.role, UserRole.CONTRIBUTOR)
        mock_send_mail.assert_called_once()

    def test_no_promotion_if_already_contributor(self):
        self.user.role = UserRole.CONTRIBUTOR
        self.user.save()
        promoted = check_and_promote_to_contributor(self.user)
        self.assertFalse(promoted)

    def test_export_user_data(self):
        data = export_user_data(self.user)
        self.assertIn('username', data)
        self.assertIn('email', data)
        self.assertEqual(data['username'], 'regularuser')