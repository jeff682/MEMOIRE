from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model
from django.utils import timezone

User = get_user_model()


class CustomAuthBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None:
            username = kwargs.get(User.USERNAME_FIELD)
        try:
            user = User._default_manager.get_by_natural_key(username)
        except User.DoesNotExist:
            user = None

        if user and user.check_password(password):
            if user.is_locked():
                return None
            user.failed_login_attempts = 0
            user.locked_at = None
            user.save(update_fields=['failed_login_attempts', 'locked_at'])
            return user

        if user:
            user.failed_login_attempts = (user.failed_login_attempts or 0) + 1
            if user.failed_login_attempts >= 5:
                user.locked_at = timezone.now()
            user.save(update_fields=['failed_login_attempts', 'locked_at'])
        return None
