from django.db.models.signals import pre_save, post_save
from django.dispatch import receiver
from django.conf import settings
from django.contrib.auth import get_user_model
from .models import Work, Comment
from userprofile.services import create_notification, _send_email

User = get_user_model()


def _send_status_email(author, work, status):
    if status == 'published':
        subject = 'Votre article a été publié !'
        message = f'Bonjour {author.first_name},\n\nFélicitations ! Votre article "{work.title}" a été validé et est maintenant publié sur Mémoire Écrite.\n\nCordialement,\nL\'équipe'
    elif status == 'rejected':
        subject = 'Votre article a été rejeté'
        message = f'Bonjour {author.first_name},\n\nVotre article "{work.title}" n\'a pas été retenu pour publication. Vous pouvez le modifier et le soumettre à nouveau.\n\nCordialement,\nL\'équipe'
    elif status == 'draft':
        subject = 'Votre article est en brouillon'
        message = f'Bonjour {author.first_name},\n\nVotre article "{work.title}" a été remis en brouillon.\n\nVous pouvez le modifier depuis votre tableau de bord.\n\nCordialement,\nL\'équipe'
    else:
        return
    _send_email(subject, message, author)


def _notif_type_for_status(status):
    return {
        'published': 'work_published',
        'rejected': 'work_rejected',
        'draft': 'work_draft',
    }.get(status)


@receiver(pre_save, sender=Work)
def notify_author_on_status_change(sender, instance, **kwargs):
    if not instance.pk:
        return
    try:
        previous = sender.objects.get(pk=instance.pk)
    except sender.DoesNotExist:
        return
    if previous.status == instance.status:
        return
    author = instance.author
    if not author or not author.email:
        return
    notif_type = _notif_type_for_status(instance.status)
    if not notif_type:
        return
    link_map = {
        'published': instance.get_absolute_url(),
        'rejected': '/user/mes-articles/',
        'draft': '/user/mes-articles/',
    }
    create_notification(
        user=author,
        notification_type=notif_type,
        title=f'"{instance.title}" est {instance.get_status_display().lower()}',
        message=', '.join(filter(None, [
            'Votre article ' + instance.get_status_display().lower() + '.',
            'Consultez votre tableau de bord pour plus de détails.' if instance.status == 'rejected' else '',
        ])).strip() or f'Votre article est maintenant {instance.get_status_display().lower()}.',
        link=link_map.get(instance.status, ''),
    )
    _send_status_email(author, instance, instance.status)


@receiver(post_save, sender=Comment)
def notify_work_author_on_comment(sender, instance, created, **kwargs):
    if not created or not instance.work:
        return
    if instance.author == instance.work.author:
        pass
    else:
        notification_type = 'review' if instance.is_review else 'comment'
        title = f"Nouvelle {'critique' if instance.is_review else 'commentaire'} de {instance.author.get_full_name() or instance.author.username}"
        create_notification(
            user=instance.work.author,
            notification_type=notification_type,
            title=title,
            message=f'Sur "{instance.work.title}" : {instance.content[:120]}',
            link=instance.work.get_absolute_url() if instance.work.status == 'published' else '',
        )

    if instance.parent and instance.parent.author and instance.parent.author != instance.author:
        create_notification(
            user=instance.parent.author,
            notification_type='reply',
            title=f"Réponse de {instance.author.get_full_name() or instance.author.username}",
            message=f'Sur "{instance.work.title}" : {instance.content[:120]}',
            link=instance.work.get_absolute_url() if instance.work.status == 'published' else '',
        )
