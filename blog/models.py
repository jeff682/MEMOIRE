from django.db import models
from django.utils import timezone
from django.utils.text import slugify
from django.urls import reverse
from django.conf import settings
from django.core.exceptions import ValidationError
from core.utils import sanitize_html


class BlogPost(models.Model):
    TYPE_CHOICES = (
        ('event', 'Annonce d\'événement'),
        ('editorial', 'Expression libre'),
    )
    STATUS_CHOICES = (
        ('draft', 'Brouillon'),
        ('published', 'Publié'),
    )

    title = models.CharField(max_length=300, verbose_name='Titre')
    slug = models.SlugField(max_length=300, unique=True, blank=True)
    post_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='editorial', verbose_name='Type')
    content = models.TextField(verbose_name='Contenu')
    excerpt = models.TextField(blank=True, verbose_name='Extrait', help_text='Résumé court affiché en liste')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='blog_posts')

    # Champs spécifiques aux annonces d'événements
    event_date = models.DateTimeField(null=True, blank=True, verbose_name='Date de l\'événement')
    event_location = models.CharField(max_length=200, blank=True, verbose_name='Lieu')
    event_program = models.TextField(blank=True, verbose_name='Programme')
    external_link = models.URLField(blank=True, verbose_name='Lien externe')

    # Lien facultatif vers une œuvre
    related_work = models.ForeignKey(
        'catalogue.Work',
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='blog_posts',
        verbose_name='Œuvre liée (optionnel)'
    )

    # Catégorie (domaine du savoir)
    category = models.ForeignKey(
        'catalogue.Category',
        on_delete=models.SET_NULL,
        null=True, blank=True,
        related_name='blog_posts',
        verbose_name='Catégorie'
    )

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    cover_image = models.ImageField(upload_to='blog/covers/', null=True, blank=True, verbose_name='Image de couverture')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Article de blog'
        verbose_name_plural = 'Articles de blog'
        ordering = ['-published_at', '-created_at']

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)
            slug = base
            n = 1
            while BlogPost.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base}-{n}'
                n += 1
            self.slug = slug
        if self.status == 'published' and not self.published_at:
            self.published_at = timezone.now()
        if self.content:
            self.content = sanitize_html(self.content)
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        if self.external_link:
            lowered = self.external_link.lower()
            if not (lowered.startswith('http://') or lowered.startswith('https://')):
                raise ValidationError({
                    'external_link': 'Le lien externe doit commencer par http:// ou https://.',
                })

    def get_absolute_url(self):
        return reverse('blog:detail', kwargs={'slug': self.slug})

    def __str__(self):
        return f'[{self.get_post_type_display()}] {self.title}'

    @property
    def is_event(self):
        return self.post_type == 'event'
