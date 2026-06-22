from django.test import TestCase
from django.core.files.uploadedfile import SimpleUploadedFile
from catalogue.forms import WorkForm
from catalogue.models import Category


class WorkFormTest(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name='Test', slug='test')
        self.valid_data = {
            'title': 'Titre valide',
            'category': self.category.pk,
            'abstract': 'Résumé valide',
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
