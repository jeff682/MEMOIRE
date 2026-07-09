from django.conf import settings
from django.core.validators import MinValueValidator, MaxValueValidator
from django.db import models
from django.db.models import F
from django.utils import timezone
from django.utils.text import slugify
from django.urls import reverse
from core.utils import sanitize_html
import hashlib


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
        if self.content:
            self.content = sanitize_html(self.content)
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
        return self.rating is not None and int(self.rating) > 0

    def save(self, *args, **kwargs):
        if self.content:
            self.content = sanitize_html(self.content)
        super().save(*args, **kwargs)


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
    key = models.CharField(max_length=64, unique=True, help_text='Clé API hachée')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    last_used_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True, verbose_name='Expire le')
    rate_limit = models.PositiveIntegerField(default=500, verbose_name='Limite de requêtes')
    requests_count = models.PositiveIntegerField(default=0, verbose_name='Requêtes utilisées')
    can_read = models.BooleanField(default=True, verbose_name='Lecture')
    can_write = models.BooleanField(default=False, verbose_name='Écriture')
    can_delete = models.BooleanField(default=False, verbose_name='Suppression')
    can_manage_users = models.BooleanField(default=False, verbose_name='Gestion utilisateurs')
    can_manage_works = models.BooleanField(default=False, verbose_name='Gestion œuvres')
    can_manage_reviews = models.BooleanField(default=False, verbose_name='Gestion critiques')

    class Meta:
        verbose_name = 'Clé API'
        verbose_name_plural = 'Clés API'
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} • {self.name}"

    def has_permission(self, permission):
        perms = {
            'read': self.can_read,
            'write': self.can_write,
            'delete': self.can_delete,
            'manage_users': self.can_manage_users,
            'manage_works': self.can_manage_works,
            'manage_reviews': self.can_manage_reviews,
        }
        return perms.get(permission, False)

    @property
    def permissions_list(self):
        perms = []
        if self.can_read:
            perms.append('read')
        if self.can_write:
            perms.append('write')
        if self.can_delete:
            perms.append('delete')
        if self.can_manage_users:
            perms.append('manage_users')
        if self.can_manage_works:
            perms.append('manage_works')
        if self.can_manage_reviews:
            perms.append('manage_reviews')
        return perms

    @property
    def rate_limit_remaining(self):
        return max(0, self.rate_limit - self.requests_count)

    @property
    def is_rate_limited(self):
        return self.requests_count >= self.rate_limit

    @property
    def is_expired(self):
        if self.expires_at is None:
            return False
        from django.utils import timezone
        return timezone.now() >= self.expires_at

    @property
    def is_valid(self):
        return self.is_active and not self.is_expired and not self.is_rate_limited

    @classmethod
    def generate_key(cls):
        import secrets
        return secrets.token_urlsafe(32)

    @classmethod
    def hash_key(cls, raw):
        """Retourne le hachage SHA-256 (hex) d'une clé API en clair."""
        return hashlib.sha256(raw.encode('utf-8')).hexdigest()

    @classmethod
    def get_by_raw_key(cls, raw, **filters):
        """Récupère une clé à partir de la valeur en clair (hachée à la volée).
        Repli temporaire sur la valeur en clair pour gérer les clés existantes
        non encore migrées."""
        try:
            return cls.objects.select_related('user').get(key=cls.hash_key(raw), **filters)
        except cls.DoesNotExist:
            try:
                return cls.objects.select_related('user').get(key=raw, **filters)
            except cls.DoesNotExist:
                return None

    def register_use(self):
        """Incrémente le compteur de requêtes et met à jour last_used_at
        (sans passer par save() pour ne pas re-hacher la clé)."""
        APIKey.objects.filter(pk=self.pk).update(
            requests_count=F('requests_count') + 1,
            last_used_at=timezone.now(),
        )

    def save(self, *args, **kwargs):
        # Hache la clé une seule fois (détecte une valeur déjà hachée : 64 hex).
        if self.key and not (len(self.key) == 64 and all(c in '0123456789abcdef' for c in self.key)):
            self.key = self.hash_key(self.key)
        super().save(*args, **kwargs)


class WorkFollow(models.Model):
    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name='followers')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='following_works')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Suivi d\'œuvre'
        verbose_name_plural = 'Suivis d\'œuvre'
        ordering = ['-created_at']
        unique_together = ('work', 'user')

    def __str__(self):
        return f"{self.user.username} suit {self.work.title}"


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
        ('pending', 'En attente'),
        ('processing', 'En cours'),
        ('success', 'Succès'),
        ('partial', 'Partiel'),
        ('error', 'Échec'),
    )
    import_type = models.CharField(max_length=10, choices=IMPORT_TYPE_CHOICES)
    performed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='import_logs')
    file_name = models.CharField(max_length=200, blank=True)
    file_size = models.PositiveIntegerField(default=0, help_text="Taille du fichier en octets")
    total_rows = models.PositiveIntegerField(default=0)
    imported_rows = models.PositiveIntegerField(default=0)
    error_rows = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    error_message = models.TextField(blank=True)
    error_details = models.TextField(blank=True, help_text="Détails des erreurs au format JSON")
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Log d'import"
        verbose_name_plural = "Logs d'import"
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.get_import_type_display()} par {self.performed_by.username} — {self.created_at.strftime('%d/%m/%Y %H:%M')}"

    def get_error_details_list(self):
        if not self.error_details:
            return []
        import json
        try:
            return json.loads(self.error_details)
        except (json.JSONDecodeError, TypeError):
            return []

    def set_error_details_list(self, details):
        import json
        self.error_details = json.dumps(details, ensure_ascii=False)

    @property
    def records_imported(self):
        return self.imported_rows

    @property
    def records_failed(self):
        return self.error_rows


class AuditLog(models.Model):
    ACTION_CHOICES = (
        ('login', 'Connexion'),
        ('logout', 'Déconnexion'),
        ('work_create', 'Création œuvre'),
        ('work_update', 'Modification œuvre'),
        ('work_delete', 'Suppression œuvre'),
        ('work_status', 'Changement statut œuvre'),
        ('comment_create', 'Création commentaire'),
        ('comment_approve', 'Approbation commentaire'),
        ('comment_reject', 'Rejet commentaire'),
        ('report_create', 'Création signalement'),
        ('report_resolve', 'Résolution signalement'),
        ('role_change', 'Changement de rôle'),
        ('import_csv', 'Import CSV'),
        ('api_key_create', 'Création clé API'),
        ('api_key_revoke', 'Révocation clé API'),
    )
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='audit_logs')
    action = models.CharField(max_length=30, choices=ACTION_CHOICES)
    target_type = models.CharField(max_length=50, blank=True)
    target_id = models.CharField(max_length=50, blank=True)
    description = models.TextField(blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Log d\'audit'
        verbose_name_plural = 'Logs d\'audit'
        ordering = ['-created_at']


class WorkView(models.Model):
    work = models.ForeignKey(Work, on_delete=models.CASCADE, related_name='unique_views')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    session_key = models.CharField(max_length=40, blank=True, db_index=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Vue unique'
        verbose_name_plural = 'Vues uniques'
        ordering = ['-created_at']
        unique_together = [('work', 'user', 'session_key')]

    def __str__(self):
        who = self.user.username if self.user else self.session_key or self.ip_address
        return f"{who} a vu {self.work.title}"

    def __str__(self):
        return f"{self.get_action_display()} par {self.user} — {self.created_at.strftime('%d/%m/%Y %H:%M')}"
