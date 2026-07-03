from rest_framework import permissions
from rest_framework.permissions import BasePermission


class APIKeyOrJWT(BasePermission):
    message = 'Authentification requise via JWT ou clé API valide.'

    def has_permission(self, request, view):
        if request.user and request.user.is_authenticated:
            return True
        api_key = request.META.get('HTTP_X_API_KEY')
        if api_key:
            from catalogue.models import APIKey
            try:
                key_obj = APIKey.objects.select_related('user').get(key=api_key, is_active=True)
                if not key_obj.is_expired and not key_obj.is_rate_limited:
                    request.user = key_obj.user
                    return True
            except Exception:
                pass
        return False


class IsContributorOrReadOnly(BasePermission):
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user.is_authenticated and (
            request.user.is_staff or getattr(request.user, 'role', '') in ('contributor', 'admin')
        )


class IsAuthorOrAdmin(BasePermission):
    def has_object_permission(self, request, view, obj):
        return request.user.is_staff or obj.author == request.user
