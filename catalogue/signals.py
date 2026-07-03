from django.db.models.signals import pre_save, post_save
from django.dispatch import receiver
from django.core.mail import send_mail
from django.conf import settings
from .models import Work, Comment
from userprofile.models import Notification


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
    if instance.status == 'published':
        send_mail(
            subject='Votre article a été publié !',
            message=f'Bonjour {author.first_name},\n\nFélicitations ! Votre article "{instance.title}" a été validé et est maintenant publié sur Mémoire Écrite.\n\nCordialement,\nL\'équipe',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[author.email],
        )
        Notification.objects.create(
            user=author,
            notification_type='status_change',
            title=f'"{instance.title}" est publié',
            message='Votre article est disponible dans le catalogue.',
            link=instance.get_absolute_url(),
        )
    elif instance.status == 'rejected':
        send_mail(
            subject='Votre article a été rejeté',
            message=f'Bonjour {author.first_name},\n\nVotre article "{instance.title}" n\'a pas été retenu pour publication. Vous pouvez le modifier et le soumettre à nouveau.\n\nCordialement,\nL\'équipe',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[author.email],
        )
        Notification.objects.create(
            user=author,
            notification_type='status_change',
            title=f'"{instance.title}" a été rejeté',
            message='Votre article n\'a pas été retenu pour publication.',
            link='/catalogue/mes-articles/',
        )


@receiver(post_save, sender=Comment)
def notify_work_author_on_comment(sender, instance, created, **kwargs):
    if not created or not instance.work or instance.author == instance.work.author:
        return
    author = instance.work.author
    if not author or not author.email:
        return
    notification_type = 'review' if instance.is_review else 'comment'
    title = f"Nouvelle {'critique' if instance.is_review else 'commentaire'} de {instance.author.get_full_name() or instance.author.username}"
    Notification.objects.create(
        user=author,
        notification_type=notification_type,
        title=title,
        message=f'Sur "{instance.work.title}" : {instance.content[:120]}',
        link=instance.work.get_absolute_url() if instance.work.status == 'published' else '',
    )
