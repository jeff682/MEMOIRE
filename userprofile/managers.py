from django.contrib.auth.models import UserManager
from django.db import models
from .constants import UserRole


class CustomUserManager(UserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('role', UserRole.ADMIN)
        return super().create_superuser(username, email, password, **extra_fields)

    def create_user(self, username, email=None, password=None, **extra_fields):
        extra_fields.setdefault('role', UserRole.USER)
        return super().create_user(username, email, password, **extra_fields)

    def contributors(self):
        return self.filter(role=UserRole.CONTRIBUTOR)

    def simple_users(self):
        return self.filter(role=UserRole.USER)

    def admins(self):
        return self.filter(role=UserRole.ADMIN, is_staff=True)

    def eligible_for_contributor(self):
        from .constants import CONTRIBUTOR_THRESHOLD
        return self.filter(
            role=UserRole.USER
        ).filter(
            models.Q(approved_comments_count__gte=CONTRIBUTOR_THRESHOLD['min_approved_comments']) |
            models.Q(approved_reviews_count__gte=CONTRIBUTOR_THRESHOLD['min_approved_reviews'])
        )