from .constants import UserRole


def get_user_status_badge_class(role):
    classes = {
        UserRole.USER: 'bg-blue-100 text-blue-800',
        UserRole.CONTRIBUTOR: 'bg-emerald-100 text-emerald-800',
        UserRole.ADMIN: 'bg-amber-100 text-amber-800',
    }
    return classes.get(role, 'bg-gray-100 text-gray-800')


def format_user_display_name(user):
    if user.first_name and user.last_name:
        return f"{user.first_name} {user.last_name}"
    return user.username