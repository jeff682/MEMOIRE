import logging
from django.utils import timezone

logger = logging.getLogger(__name__)


class APIKeyAuditMiddleware:
    """Middleware pour journaliser les accès API avec les permissions."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith('/api/'):
            api_key = request.headers.get('X-API-Key') or request.META.get('HTTP_X_API_KEY')

            if api_key:
                try:
                    from catalogue.models import APIKey
                    key_obj = APIKey.objects.select_related('user').get(key=api_key, is_active=True)

                    perms = (
                        f"R:{int(key_obj.can_read)},"
                        f"W:{int(key_obj.can_write)},"
                        f"D:{int(key_obj.can_delete)},"
                        f"U:{int(key_obj.can_manage_users)},"
                        f"V:{int(key_obj.can_manage_works)},"
                        f"C:{int(key_obj.can_manage_reviews)}"
                    )

                    logger.info(
                        f"API Access - Key: {key_obj.name}, User: {key_obj.user.username}, "
                        f"Permissions: {perms}, Path: {request.path}, Method: {request.method}"
                    )

                    request.api_key = key_obj
                    request.api_permissions = {
                        'read': key_obj.can_read,
                        'write': key_obj.can_write,
                        'delete': key_obj.can_delete,
                        'manage_users': key_obj.can_manage_users,
                        'manage_works': key_obj.can_manage_works,
                        'manage_reviews': key_obj.can_manage_reviews,
                    }
                except Exception:
                    pass

        response = self.get_response(request)
        return response
