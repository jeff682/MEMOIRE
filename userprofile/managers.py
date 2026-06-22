from django.contrib.auth.models import UserManager
from django.db import models
from .constants import UserRole


class CustomUserManager(UserManager):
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