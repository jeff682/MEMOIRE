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