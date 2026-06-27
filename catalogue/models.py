from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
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
        self.slug = slugify(self.name)
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse('catalogue:domain_detail', kwargs={'slug': self.slug})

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
    content = models.TextField(blank=True, verbose_name='Contenu')
    tags = models.CharField(max_length=300, blank=True, help_text="Mots-clés séparés par des virgules")
    language = models.CharField(max_length=10, default='fr', help_text="Code langue ISO 639-1")
    pages = models.PositiveIntegerField(null=True, blank=True)
    institution = models.CharField(max_length=200, blank=True)
    file = models.FileField(upload_to='works/', blank=True, null=True)
    reviewer = models.ForeignKey('userprofile.CustomUser', on_delete=models.SET_NULL, null=True, blank=True, related_name='assigned_works', verbose_name="Réviseur assigné")
    assigned_at = models.DateTimeField(null=True, blank=True)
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
        self.slug = slugify(self.title)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse('catalogue:detail', kwargs={'slug': self.slug})


class Comment(models.Model):
    """Commentaire unifié — inclut les critiques (avec note)"""
    STATUS_CHOICES = (
        ('pending', 'En attente'),
        ('approved', 'Approuvé'),
        ('rejected', 'Rejeté'),
    )

    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey('userprofile.CustomUser', on_delete=models.CASCADE, related_name='comments')
    content = models.TextField()

    # Critique
    rating = models.IntegerField(
        null=True, blank=True,
        validators=[MinValueValidator(0), MaxValueValidator(5)],
        verbose_name='Note'
    )

    # Réponse à un autre commentaire
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True, blank=True,
        related_name='replies'
    )

    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Commentaire'
        verbose_name_plural = 'Commentaires'
        ordering = ['-created_at']

    def __str__(self):
        if self.rating:
            return f"⭐ {self.rating}/5 — {self.author.username}: {self.content[:50]}"
        return f"💬 {self.author.username}: {self.content[:50]}"

    @property
    def is_review(self):
        return self.rating is not None and self.rating > 0


class WorkVersion(models.Model):
    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name='versions')
    file = models.FileField(upload_to='works/versions/')
    created_at = models.DateTimeField(auto_now_add=True)
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        verbose_name = "Version d'œuvre"
        verbose_name_plural = "Versions d'œuvre"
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


class Report(models.Model):
    STATUS_CHOICES = (
        ('pending', 'En attente'),
        ('resolved', 'Résolu'),
        ('dismissed', 'Rejeté'),
    )
    REASON_CHOICES = (
        ('spam', 'Spam'),
        ('harassment', 'Harcèlement'),
        ('spoiler', 'Spoiler non signalé'),
        ('plagiarism', 'Plagiat'),
        ('other', 'Autre'),
    )
    comment = models.ForeignKey(Comment, on_delete=models.CASCADE, related_name='reports')
    reporter = models.ForeignKey('userprofile.CustomUser', on_delete=models.CASCADE, related_name='reports_made')
    reason = models.CharField(max_length=20, choices=REASON_CHOICES)
    detail = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Signalement'
        verbose_name_plural = 'Signalements'
        ordering = ['-created_at']
        unique_together = ('comment', 'reporter')

    def __str__(self):
        return f"Signalement #{self.id} - {self.get_reason_display()}"


class WorkSpoiler(models.Model):
    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name='spoiler_flags')
    reporter = models.ForeignKey('userprofile.CustomUser', on_delete=models.CASCADE, related_name='spoiler_flags')
    reason = models.TextField()
    status = models.CharField(max_length=20, choices=Report.STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Signalement spoiler'
        verbose_name_plural = 'Signalements spoiler'
        ordering = ['-created_at']
        unique_together = ('work', 'reporter')

    def __str__(self):
        return f"Spoiler signalé: {self.work.title}"


class APIKey(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='api_keys')
    name = models.CharField(max_length=100, default='Default Key')
    key = models.CharField(max_length=64, unique=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Clé API'
        verbose_name_plural = 'Clés API'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} • {self.name}"


class ExternalSubmission(models.Model):
    work = models.OneToOneField(Work, on_delete=models.CASCADE, related_name='external_submission')
    submitter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='external_submissions')
    note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Soumission externe'
        verbose_name_plural = 'Soumissions externes'
        ordering = ['-created_at']

    def __str__(self):
        return f"Soumission: {self.work.title}"


class APIImportLog(models.Model):
    IMPORT_TYPE_CHOICES = (
        ('csv', 'Import CSV'),
        ('api', 'Import API'),
    )
    STATUS_CHOICES = (
        ('success', 'Succès'),
        ('error', 'Erreur'),
        ('partial', 'Partiel'),
    )
    import_type = models.CharField(max_length=10, choices=IMPORT_TYPE_CHOICES)
    performed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='import_logs')
    records_imported = models.PositiveIntegerField(default=0)
    records_failed = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='success')
    error_message = models.TextField(blank=True)
    file_name = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Log d'import"
        verbose_name_plural = "Logs d'import"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.get_import_type_display()} par {self.performed_by.username} — {self.created_at.strftime('%d/%m/%Y %H:%M')}"
