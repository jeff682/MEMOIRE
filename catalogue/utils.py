import logging
from django.utils import timezone
from django.contrib.auth import get_user_model
from .models import AuditLog

User = get_user_model()
logger = logging.getLogger('audit')


def log_audit(user, action, target_type='', target_id='', description='', request=None):
    ip_address = None
    user_agent = ''
    if request:
        ip_address = request.META.get('REMOTE_ADDR')
        user_agent = request.META.get('HTTP_USER_AGENT', '')[:255]

    AuditLog.objects.create(
        user=user,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        description=description,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    logger.info('AUDIT: %s - %s - %s - %s', user, action, target_type, target_id)
