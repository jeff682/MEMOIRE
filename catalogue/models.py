from django.db import models
from django.utils import timezone
from django.utils.text import slugify
from django.urls import reverse


class Category(models.Model):
    """Domaine du savoir (ex: Littérature, Sciences, Philosophie…)"""
    name = models.CharField(max_length=100, verbose_name="Nom")
    slug = models.SlugField(max_length=100, unique=True, blank=True)
    description = models.TextField(blank=True, verbose_name="Description")
    icon = models.CharField(max_length=50, blank=True,
                           help_text="Nom de l'icône Font Awesome (ex: fa-feather-alt)")
    color = models.CharField(max_length=7, default="#0F4C3A",
                            help_text="Couleur hexadécimale")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Domaine'
        verbose_name_plural = 'Domaines'
        ordering = ['name']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Work(models.Model):
    STATUS_CHOICES = (
        ('draft', 'Brouillon'),
        ('pending', 'En attente'),
        ('published', 'Publié'),
        ('rejected', 'Rejeté'),
    )

    TYPE_CHOICES = (
        ('thesis', 'Thèse'),
        ('memoir', 'Mémoire'),
        ('article', 'Article'),
        ('essay', 'Essai'),
    )

    title = models.CharField(max_length=300)
    slug = models.SlugField(max_length=300, unique=True)
    author = models.ForeignKey('userprofile.CustomUser', on_delete=models.CASCADE, related_name='works')
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name='works')
    abstract = models.TextField()
    tags = models.CharField(max_length=300, blank=True, help_text="Mots-clés séparés par des virgules")
    language = models.CharField(max_length=10, default='fr', help_text="Code langue ISO 639-1")
    pages = models.PositiveIntegerField(null=True, blank=True)
    institution = models.CharField(max_length=200, blank=True)
    file = models.FileField(upload_to='works/', blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='draft')
    work_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='memoir')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(null=True, blank=True)
    views_count = models.PositiveIntegerField(default=0)
    downloads_count = models.PositiveIntegerField(default=0)

    class Meta:
        verbose_name = 'Œuvre'
        verbose_name_plural = 'Œuvres'
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse('catalogue:detail', kwargs={'slug': self.slug})


class Review(models.Model):
    STATUS_CHOICES = (
        ('pending', 'En attente'),
        ('approved', 'Approuvé'),
        ('rejected', 'Rejeté'),
    )

    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name='reviews')
    author = models.ForeignKey('userprofile.CustomUser', on_delete=models.CASCADE, related_name='reviews')
    content = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Critique'
        verbose_name_plural = 'Critiques'
        ordering = ['-created_at']

    def __str__(self):
        return f"Critique de {self.work.title}"


class Comment(models.Model):
    STATUS_CHOICES = (
        ('pending', 'En attente'),
        ('approved', 'Approuvé'),
        ('rejected', 'Rejeté'),
    )

    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey('userprofile.CustomUser', on_delete=models.CASCADE, related_name='comments')
    content = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Commentaire'
        verbose_name_plural = 'Commentaires'
        ordering = ['created_at']

    def __str__(self):
        return f"Commentaire sur {self.work.title}"


class WorkVersion(models.Model):
    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name='versions')
    file = models.FileField(upload_to='works/versions/')
    created_at = models.DateTimeField(auto_now_add=True)
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = 'Version d\'œuvre'
        verbose_name_plural = 'Versions d\'œuvre'
        ordering = ['-created_at']

    def __str__(self):
        return f"Version {self.created_at.strftime('%d/%m/%Y')} de {self.work.title}"


class WorkAssignment(models.Model):
    STATUS_CHOICES = (
        ('assigned', 'Assigné'),
        ('in_progress', 'En cours'),
        ('completed', 'Terminé'),
        ('declined', 'Refusé'),
    )

    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name='assignments')
    reviewer = models.ForeignKey('userprofile.CustomUser', on_delete=models.CASCADE, related_name='review_assignments')
    assigned_at = models.DateTimeField(auto_now_add=True)
    deadline = models.DateTimeField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='assigned')
    notes = models.TextField(blank=True)

    class Meta:
        verbose_name = 'Assignment de révision'
        verbose_name_plural = 'Assignments de révision'
        ordering = ['-assigned_at']
        unique_together = ('work', 'reviewer')

    def __str__(self):
        return f"Assignment {self.work.title} -> {self.reviewer.username}"


class ReviewDecision(models.Model):
    DECISION_CHOICES = (
        ('accept', 'Accepter'),
        ('minor_revision', 'Révision mineure'),
        ('major_revision', 'Révision majeure'),
        ('reject', 'Rejeter'),
    )

    assignment = models.OneToOneField(WorkAssignment, on_delete=models.CASCADE, related_name='decision')
    decision = models.CharField(max_length=20, choices=DECISION_CHOICES)
    comments = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Décision de révision'
        verbose_name_plural = 'Décisions de révision'
        ordering = ['-created_at']

    def __str__(self):
        return f"Décision {self.assignment.work.title}: {self.get_decision_display()}"
