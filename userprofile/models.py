from datetime import timedelta

from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone
from .constants import ROLE_CHOICES, UserRole
from .managers import CustomUserManager


class CustomUser(AbstractUser):
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default=UserRole.USER,
        verbose_name='Rôle'
    )
    bio = models.TextField(blank=True, verbose_name='Biographie')
    avatar = models.ImageField(upload_to='avatars/', null=True, blank=True)
    phone = models.CharField(max_length=15, blank=True)

    gdpr_consent = models.BooleanField(default=False, verbose_name='Consentement RGPD')
    gdpr_consent_date = models.DateTimeField(null=True, blank=True)
    account_deletion_requested = models.BooleanField(default=False)

    approved_comments_count = models.PositiveIntegerField(default=0)
    approved_reviews_count = models.PositiveIntegerField(default=0)
    last_activity = models.DateTimeField(null=True, blank=True)

    failed_login_attempts = models.PositiveIntegerField(default=0)
    locked_at = models.DateTimeField(null=True, blank=True)

    objects = CustomUserManager()

    class Meta:
        verbose_name = 'Utilisateur'
        verbose_name_plural = 'Utilisateurs'

    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"

    @property
    def is_contributor(self):
        return self.role == UserRole.CONTRIBUTOR

    @property
    def is_simple_user(self):
        return self.role == UserRole.USER

    def is_locked(self):
        if self.locked_at and timezone.now() < self.locked_at + timedelta(minutes=15):
            return True
        return False

    def check_contributor_eligibility(self):
        from .constants import CONTRIBUTOR_THRESHOLD
        return (
            self.approved_comments_count >= CONTRIBUTOR_THRESHOLD['min_approved_comments']
            or self.approved_reviews_count >= CONTRIBUTOR_THRESHOLD['min_approved_reviews']
        )


class Profile(models.Model):
    user = models.OneToOneField(
        'userprofile.CustomUser',
        on_delete=models.CASCADE,
        related_name='profile'
    )
    website = models.URLField(blank=True)
    location = models.CharField(max_length=100, blank=True)
    birth_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Profil'
        verbose_name_plural = 'Profils'

    def __str__(self):
        return f"Profil de {self.user.username}"


class EmailVerificationToken(models.Model):
    user = models.ForeignKey('userprofile.CustomUser', on_delete=models.CASCADE, related_name='email_tokens')
    token = models.CharField(max_length=64, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Token de vérification email'
        verbose_name_plural = 'Tokens de vérification email'

    def is_valid(self):
        return self.verified_at is None and self.created_at >= timezone.now() - timedelta(hours=24)

    def __str__(self):
        return f"Token pour {self.user.username}"


class Notification(models.Model):
    NOTIFICATION_TYPES = (
        ('status_change', 'Changement de statut'),
        ('review', 'Nouvelle critique'),
        ('comment', 'Nouveau commentaire'),
        ('moderation', 'Modération'),
        ('system', 'Système'),
        ('promotion', 'Promotion'),
    )
    user = models.ForeignKey('userprofile.CustomUser', on_delete=models.CASCADE, related_name='notifications')
    notification_type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES, default='system')
    title = models.CharField(max_length=200)
    message = models.TextField(blank=True)
    link = models.CharField(max_length=500, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Notification'
        verbose_name_plural = 'Notifications'
        ordering = ['-created_at']

    def __str__(self):
        return f"Notification #{self.id} - {self.title}"

    @property
    def read(self):
        return self.is_read

    @property
    def time(self):
        return self.created_at
