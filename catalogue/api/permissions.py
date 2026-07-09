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
            key_obj = APIKey.get_by_raw_key(api_key, is_active=True)
            if key_obj and key_obj.is_valid:
                request.user = key_obj.user
                request.auth = key_obj
                key_obj.register_use()
                return True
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
