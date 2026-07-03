from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages
from django.http import JsonResponse
from django.utils import timezone
from .constants import UserRole
from catalogue.models import APIKey


def contributor_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('userprofile:login')
        if request.user.role not in [UserRole.CONTRIBUTOR, UserRole.ADMIN]:
            messages.warning(request, 'Vous devez être contributeur pour accéder à cette page.')
            return redirect('userprofile:dashboard')
        return view_func(request, *args, **kwargs)
    return wrapper


def admin_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated or not request.user.is_staff:
            messages.error(request, 'Accès réservé aux administrateurs.')
            return redirect('/')
        return view_func(request, *args, **kwargs)
    return wrapper


def api_key_required(view_func):
    """Decorator to require API key authentication for views."""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        api_key = request.META.get('HTTP_X_API_KEY')
        if not api_key:
            return JsonResponse({'error': 'Clé API requise'}, status=401)
        try:
            key_obj = APIKey.objects.select_related('user').get(
                key=api_key,
                is_active=True
            )
            key_obj.last_used_at = timezone.now()
            key_obj.save(update_fields=['last_used_at'])
            request.api_user = key_obj.user
        except APIKey.DoesNotExist:
            return JsonResponse({'error': 'Clé API invalide'}, status=403)
        return view_func(request, *args, **kwargs)
    return wrapper