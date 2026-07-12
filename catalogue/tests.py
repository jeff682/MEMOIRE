from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from datetime import timedelta
from django.utils import timezone

from catalogue.models import Category, Work, Comment, WorkAssignment, ReviewDecision, APIKey, WorkFollow, WorkView, Report, WorkSpoiler, WorkVersion
from catalogue.forms import WorkForm, CommentForm, WorkAssignmentForm
from blog.models import BlogPost

User = get_user_model()


class CategoryModelTest(TestCase):
    def test_create_category(self):
        cat = Category.objects.create(name='Littérature', description='Littérature générale')
        self.assertEqual(cat.slug, 'litterature')
        self.assertTrue(cat.is_active)

    def test_category_str(self):
        cat = Category.objects.create(name='Philosophie')
        self.assertEqual(str(cat), 'Philosophie')

    def test_category_get_absolute_url(self):
        cat = Category.objects.create(name='Sciences', slug='sciences')
        url = cat.get_absolute_url()
        self.assertEqual(url, reverse('catalogue:domain_detail', kwargs={'slug': 'sciences'}))


class WorkModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='author', password='testpass123')
        self.category = Category.objects.create(name='Test', slug='test')

    def test_create_work(self):
        work = Work.objects.create(
            title='Test Work',
            author=self.user,
            category=self.category,
            abstract='Abstract test',
            status='published',
            work_type='article',
        )
        self.assertEqual(work.slug, 'test-work')
        self.assertEqual(work.status, 'published')
        self.assertTrue(work.content is None or work.content == '')

    def test_work_str(self):
        work = Work.objects.create(
            title='Mon Article', author=self.user, category=self.category,
            abstract='Abstract', status='draft', work_type='article'
        )
        self.assertEqual(str(work), 'Mon Article')

    def test_work_sanitizes_content(self):
        work = Work.objects.create(
            title='Sanitize Test',
            author=self.user,
            category=self.category,
            abstract='Abstract',
            status='draft',
            work_type='article',
            content='<script>alert("xss")</script><p>safe</p>',
        )
        self.assertNotIn('<script>', work.content)
        self.assertIn('<p>safe</p>', work.content)

    def test_work_status_choices(self):
        for status, _ in Work.STATUS_CHOICES:
            work = Work.objects.create(
                title=f'Work {status}',
                author=self.user,
                category=self.category,
                abstract='Abstract',
                status=status,
                work_type='article',
            )
            self.assertEqual(work.status, status)


class CommentModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='author', password='testpass123')
        self.category = Category.objects.create(name='Test', slug='test')
        self.work = Work.objects.create(
            title='Test Work', author=self.user, category=self.category,
            abstract='Abstract', status='published', work_type='article'
        )

    def test_create_comment(self):
        comment = Comment.objects.create(
            work=self.work,
            author=self.user,
            content='Great article!',
            status='approved',
        )
        self.assertFalse(comment.is_review)
        self.assertEqual(str(comment), f'💬 {self.user.username}: Great article!')

    def test_create_review(self):
        review = Comment.objects.create(
            work=self.work,
            author=self.user,
            content='Excellent critique',
            rating=5,
            status='approved',
        )
        self.assertTrue(review.is_review)
        self.assertIn('⭐', str(review))

    def test_comment_sanitizes_content(self):
        comment = Comment.objects.create(
            work=self.work,
            author=self.user,
            content='<img src=x onerror=alert(1)>safe',
            status='approved',
        )
        self.assertNotIn('onerror', comment.content)

    def test_nested_comment(self):
        parent = Comment.objects.create(
            work=self.work, author=self.user, content='Parent', status='approved'
        )
        reply = Comment.objects.create(
            work=self.work, author=self.user, content='Reply',
            parent=parent, status='approved'
        )
        self.assertEqual(parent.replies.count(), 1)
        self.assertEqual(parent.replies.first(), reply)


class WorkAssignmentModelTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='author', password='testpass123')
        self.reviewer = User.objects.create_user(username='reviewer', password='testpass123', role='contributor')
        self.category = Category.objects.create(name='Test', slug='test')
        self.work = Work.objects.create(
            title='Test Work', author=self.user, category=self.category,
            abstract='Abstract', status='pending', work_type='article'
        )

    def test_create_assignment(self):
        assignment = WorkAssignment.objects.create(
            work=self.work,
            reviewer=self.reviewer,
            deadline=timezone.now() + timedelta(days=7),
            notes='Please review',
        )
        self.assertEqual(assignment.status, 'assigned')
        self.assertEqual(
            str(assignment),
            f"Assignment {self.work.title} -> {self.reviewer.username}"
        )

    def test_unique_together(self):
        WorkAssignment.objects.create(
            work=self.work,
            reviewer=self.reviewer,
            deadline=timezone.now() + timedelta(days=7),
        )
        with self.assertRaises(Exception):
            WorkAssignment.objects.create(
                work=self.work,
                reviewer=self.reviewer,
                deadline=timezone.now() + timedelta(days=14),
            )


class WorkFormTest(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Test', slug='test')
        self.user = User.objects.create_user(username='testuser', password='testpass123')
        self.category = Category.objects.create(name='Test', slug='test')
        self.valid_data = {
            'title': 'Titre valide',
            'category': self.category.pk,
            'abstract': 'Résumé valide pour le formulaire',
            'work_type': 'article',
        }

    def test_valid_pdf_upload(self):
        pdf = SimpleUploadedFile('test.pdf', b'%PDF-1.4 fake content', content_type='application/pdf')
        data = dict(self.valid_data, tags='tag1, tag2', language='fr', pages=10, institution='Univ')
        form = WorkForm(data=data, files={'file': pdf})
        self.assertTrue(form.is_valid())

    def test_non_pdf_rejected(self):
        txt = SimpleUploadedFile('test.txt', b'hello', content_type='text/plain')
        data = dict(self.valid_data, tags='', language='fr', pages=10, institution='Univ')
        form = WorkForm(data=data, files={'file': txt})
        self.assertFalse(form.is_valid())
        self.assertIn('file', form.errors)

    def test_oversized_file_rejected(self):
        oversized = SimpleUploadedFile('big.pdf', b'x' * (50 * 1024 * 1024 + 1), content_type='application/pdf')
        data = dict(self.valid_data, tags='', language='fr', pages=10, institution='Univ')
        form = WorkForm(data=data, files={'file': oversized})
        self.assertFalse(form.is_valid())
        self.assertIn('file', form.errors)


class CommentFormTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='testuser', password='testpass123')
        self.category = Category.objects.create(name='Test', slug='test')
        self.work = Work.objects.create(
            title='Test Work', author=self.user, category=self.category,
            abstract='Abstract', status='published', work_type='article'
        )

    def test_valid_comment_form(self):
        form = CommentForm(data={'content': 'Un commentaire valide de plus de dix caracteres'})
        self.assertTrue(form.is_valid())

    def test_comment_too_short_rejected(self):
        form = CommentForm(data={'content': 'trop court'})
        self.assertFalse(form.is_valid())

    def test_review_with_rating(self):
        form = CommentForm(data={'content': 'Une critique avec plus de dix caracteres', 'rating': 4})
        self.assertTrue(form.is_valid())


class WorkAssignmentFormTest(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Test', slug='test')
        self.author = User.objects.create_user(username='author', password='testpass123')
        self.reviewer = User.objects.create_user(username='reviewer', password='testpass123', role='contributor')
        self.work = Work.objects.create(
            title='Test Work', author=self.author, category=self.category,
            abstract='Abstract', status='pending', work_type='article'
        )

    def test_assignment_form_valid(self):
        form = WorkAssignmentForm(data={
            'work': self.work.id,
            'reviewer': self.reviewer.id,
            'deadline': (timezone.now() + timedelta(days=7)).strftime('%Y-%m-%dT%H:%M'),
            'notes': 'Please review',
        })
        self.assertTrue(form.is_valid())


class WorkViewSetIntegrationTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username='testuser', password='testpass123', role='contributor')
        self.category = Category.objects.create(name='Test', slug='test')
        self.api_key = APIKey.objects.create(
            user=self.user,
            name='Test Key',
            key=APIKey.generate_key(),
            can_read=True,
        )

    def test_api_works_list(self):
        response = self.client.get('/catalogue/api/works/', HTTP_X_API_KEY=self.api_key.key)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('works', data)
        self.assertIn('count', data)

    def test_api_key_invalid(self):
        response = self.client.get('/catalogue/api/works/', HTTP_X_API_KEY='invalidkey')
        self.assertEqual(response.status_code, 403)

    def test_api_suggestions(self):
        response = self.client.get('/catalogue/api/suggestions/?q=tes')
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn('suggestions', data)


class WorkFollowTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='follower', password='testpass123')
        self.author = User.objects.create_user(username='author', password='testpass123')
        self.category = Category.objects.create(name='Test', slug='test')
        self.work = Work.objects.create(
            title='Followed Work', author=self.author, category=self.category,
            abstract='Abstract', status='published', work_type='article'
        )

    def test_follow_work(self):
        follow = WorkFollow.objects.create(user=self.user, work=self.work)
        self.assertEqual(
            str(follow),
            f'{self.user.username} suit {self.work.title}'
        )
        self.assertTrue(WorkFollow.objects.filter(user=self.user, work=self.work).exists())

    def test_unique_follow(self):
        WorkFollow.objects.create(user=self.user, work=self.work)
        with self.assertRaises(Exception):
            WorkFollow.objects.create(user=self.user, work=self.work)


class WorkViewTrackingTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='viewer', password='testpass123')
        self.author = User.objects.create_user(username='author', password='testpass123')
        self.category = Category.objects.create(name='Test', slug='test')
        self.work = Work.objects.create(
            title='Viewed Work', author=self.author, category=self.category,
            abstract='Abstract', status='published', work_type='article'
        )

    def test_unique_view_created(self):
        WorkView.objects.create(work=self.work, user=self.user, session_key='abc', ip_address='127.0.0.1')
        self.assertEqual(WorkView.objects.filter(work=self.work).count(), 1)

    def test_unique_together_constraint(self):
        WorkView.objects.create(work=self.work, user=self.user, session_key='abc')
        with self.assertRaises(Exception):
            WorkView.objects.create(work=self.work, user=self.user, session_key='abc')


class WorkVersionTest(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='author', password='testpass123')
        self.category = Category.objects.create(name='Test', slug='test')
        self.work = Work.objects.create(
            title='Versioned Work', author=self.user, category=self.category,
            abstract='Abstract', status='published', work_type='article'
        )

    def test_create_version(self):
        version = WorkVersion.objects.create(
            work=self.work,
            file=SimpleUploadedFile('v2.pdf', b'%PDF-1.4 version 2', content_type='application/pdf'),
            note='Correction mineure',
        )
        self.assertIn('Version', str(version))
        self.assertEqual(version.work, self.work)


class BlogModelTest(TestCase):
    def test_create_event_post(self):
        post = BlogPost.objects.create(
            title='Conférence sur la littérature',
            post_type='event',
            content='Venez assister à notre conférence.',
            status='published',
            event_date=timezone.now() + timedelta(days=30),
            event_location='Université de Dakar',
        )
        self.assertEqual(post.post_type, 'event')
        self.assertEqual(str(post), 'Conférence sur la littérature')

    def test_create_editorial_post(self):
        post = BlogPost.objects.create(
            title='Éditorial : La recherche en 2026',
            post_type='editorial',
            content='Analyse des tendances.',
            status='published',
        )
        self.assertEqual(post.post_type, 'editorial')
        self.assertIn('éditorial', str(post).lower())

    def test_related_work(self):
        author = User.objects.create_user(username='author', password='testpass123')
        category = Category.objects.create(name='Littérature', slug='litterature')
        work = Work.objects.create(
            title='Related Work', author=author, category=category,
            abstract='Abstract', status='published', work_type='article'
        )
        post = BlogPost.objects.create(
            title='Article lié',
            post_type='editorial',
            content='Texte',
            status='published',
            related_work=work,
            related_category=category,
        )
        self.assertEqual(post.related_work, work)
        self.assertEqual(post.related_category, category)
