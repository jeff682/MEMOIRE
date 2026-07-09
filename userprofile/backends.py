from django.contrib.auth.backends import ModelBackend
from django.contrib.auth import get_user_model
from django.utils import timezone
from catalogue.models import APIKey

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


class APIKeyAuthBackend:
    """Authentication backend for API key authentication."""
    
    def authenticate(self, request, api_key=None, **kwargs):
        if api_key is None:
            return None
        key_obj = APIKey.get_by_raw_key(api_key, is_active=True)
        if not key_obj or not key_obj.is_valid:
            return None
        key_obj.register_use()
        return key_obj.user
    
    def get_user(self, user_id):
        try:
            return User._default_manager.get(pk=user_id)
        except User.DoesNotExist:
            return None
