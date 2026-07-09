from django.core.mail import send_mail, EmailMultiAlternatives
from django.conf import settings
from django.template.loader import render_to_string
from django.utils.html import strip_tags
from .constants import UserRole
from catalogue.models import Work, Category, Comment, Report, WorkSpoiler, APIKey, ExternalSubmission, APIImportLog
from .models import Notification


MAX_LINK_LENGTH = 500

NOTIFICATION_ICONS = {
    'work_published': ('fa-check-circle', '#D1FAE5', '#059669'),
    'work_rejected': ('fa-times-circle', '#FEE2E2', '#DC2626'),
    'work_draft': ('fa-clock', '#FEF3C7', '#D97706'),
    'comment': ('fa-comment-dots', '#DBEAFE', '#2563EB'),
    'review': ('fa-star', '#EDE9FE', '#7C3AED'),
    'moderation': ('fa-gavel', '#FEF3C7', '#D97706'),
    'follow': ('fa-heart', '#FCE7F3', '#DB2777'),
    'promotion': ('fa-trophy', '#FEF3C7', '#D97706'),
    'reply': ('fa-reply', '#ECFDF5', '#059669'),
    'report_resolved': ('fa-flag', '#FEE2E2', '#DC2626'),
    'report_dismissed': ('fa-flag', '#F3F4F6', '#6B7280'),
    'system': ('fa-cog', '#F3F4F6', '#6B7280'),
}


def get_notification_icon(notification_type):
    return NOTIFICATION_ICONS.get(notification_type, ('fa-bell', '#F3F4F6', '#6B7280'))


def create_notification(user, notification_type, title, message='', link='', is_read=False):
    link = (link or '')[:MAX_LINK_LENGTH]
    return Notification.objects.create(
        user=user,
        notification_type=notification_type,
        title=title[:200],
        message=message[:1000],
        link=link,
        is_read=is_read,
    )


def _send_email(subject, message, recipient, html_content=None):
    if not recipient or not recipient.email:
        return
    try:
        from_email = settings.DEFAULT_FROM_EMAIL
        if html_content:
            msg = EmailMultiAlternatives(subject, strip_tags(message), from_email, [recipient.email])
            msg.attach_alternative(html_content, 'text/html')
            msg.send(fail_silently=True)
        else:
            send_mail(subject, message, from_email, [recipient.email], fail_silently=True)
    except Exception:
        pass


def check_and_promote_to_contributor(user):
    if user.role != UserRole.USER:
        return False

    if user.check_contributor_eligibility():
        user.role = UserRole.CONTRIBUTOR
        user.save(update_fields=['role'])

        create_notification(
            user=user,
            notification_type='promotion',
            title='Vous êtes maintenant contributeur !',
            message='Félicitations ! Vous venez d\'obtenir le statut de contributeur. Vous pouvez désormais soumettre des articles, critiques et commentaires.',
        )
        _send_email(
            subject='Vous êtes maintenant contributeur !',
            message=f'Bonjour {user.first_name},\n\nFélicitations ! Vous venez d\'obtenir le statut de contributeur sur notre plateforme culturelle. Vous pouvez désormais soumettre des articles, critiques et commentaires.\n\nCordialement,\nL\'équipe',
            recipient=user,
        )
        return True
    return False


def export_user_data(user):
    data = {
        'username': user.username,
        'email': user.email,
        'first_name': user.first_name,
        'last_name': user.last_name,
        'bio': user.bio,
        'phone': user.phone,
        'role': user.get_role_display(),
        'date_joined': user.date_joined,
        'gdpr_consent_date': user.gdpr_consent_date,
    }
    try:
        data['profile'] = {
            'website': user.profile.website,
            'location': user.profile.location,
            'birth_date': user.profile.birth_date,
        }
    except Exception:
        pass
    return data


def request_account_deletion(user):
    user.account_deletion_requested = True
    user.save(update_fields=['account_deletion_requested'])
    return True


def build_sidebar_stats(user):
    if user.is_staff:
        from catalogue.models import ExternalSubmission
        pending_reviews = Comment.objects.filter(status='pending', rating__isnull=False).count()
        pending_comments = Comment.objects.filter(status='pending', rating__isnull=True).count()
        pending_reports = Report.objects.filter(status='pending').count()
        pending_submissions = ExternalSubmission.objects.filter(work__status='pending').count()
        unread = Notification.objects.filter(user=user, is_read=False).count() if hasattr(user, 'notifications') else 0
        return {
            'notifications': unread,
            'pending_reports': pending_reports,
            'pending_submissions': pending_submissions,
        }
    return {
        'notifications': Notification.objects.filter(user=user, is_read=False).count() if hasattr(user, 'notifications') else 0,
        'pending_reports': 0,
        'pending_submissions': 0,
    }