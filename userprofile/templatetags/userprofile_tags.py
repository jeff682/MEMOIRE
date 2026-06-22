from django import template
from ..constants import UserRole

register = template.Library()


@register.filter
def user_role(user):
    return user.get_role_display() if user.is_authenticated else 'Visiteur'


@register.filter
def is_contributor(user):
    return user.is_authenticated and user.role == UserRole.CONTRIBUTOR


@register.filter
def is_admin(user):
    return user.is_authenticated and user.is_staff