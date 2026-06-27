from django.test import TestCase
from django.contrib.auth import get_user_model
from catalogue.models import Category, Work, Comment
from ..constants import CONTRIBUTOR_THRESHOLD

User = get_user_model()


class CatalogueSignalsTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='author',
            password='testpass123',
            email='author@example.com'
        )
        self.category = Category.objects.create(name='Test', slug='test')
        self.work = Work.objects.create(
            title='Oeuvre test',
            author=self.user,
            category=self.category,
            abstract='Abstract test',
            status='published'
        )
        self.reviewer = User.objects.create_user(
            username='reviewer',
            password='testpass123',
            email='reviewer@example.com'
        )
        self.commenter = User.objects.create_user(
            username='commenter',
            password='testpass123',
            email='commenter@example.com'
        )

    def test_review_status_pending_to_approved_increments_counter(self):
        self.assertEqual(self.reviewer.approved_reviews_count, 0)
        comment = Comment.objects.create(
            work=self.work,
            author=self.reviewer,
            content='Bien',
            rating=4,
            status='pending'
        )
        comment.status = 'approved'
        comment.save(update_fields=['status'])
        self.reviewer.refresh_from_db()
        self.assertEqual(self.reviewer.approved_reviews_count, 1)

    def test_comment_status_pending_to_approved_increments_counter(self):
        self.assertEqual(self.commenter.approved_comments_count, 0)
        comment = Comment.objects.create(
            work=self.work,
            author=self.commenter,
            content='Super',
            status='pending'
        )
        comment.status = 'approved'
        comment.save(update_fields=['status'])
        self.commenter.refresh_from_db()
        self.assertEqual(self.commenter.approved_comments_count, 1)

    def test_no_increment_if_already_approved(self):
        comment = Comment.objects.create(
            work=self.work,
            author=self.reviewer,
            content='Bien',
            rating=4,
            status='approved'
        )
        self.reviewer.refresh_from_db()
        count_after_creation = self.reviewer.approved_reviews_count
        comment.content = 'Mise à jour'
        comment.status = 'approved'
        comment.save(update_fields=['content', 'status'])
        self.reviewer.refresh_from_db()
        self.assertEqual(self.reviewer.approved_reviews_count, count_after_creation)
