from functools import wraps
from django.shortcuts import redirect
from django.contrib import messages
from .constants import UserRole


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
            return redirect('core:home')
        return view_func(request, *args, **kwargs)
    return wrapper