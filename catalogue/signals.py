from django.db.models.signals import pre_save
from django.dispatch import receiver
from django.core.mail import send_mail
from django.conf import settings
from .models import Work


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
    elif instance.status == 'rejected':
        send_mail(
            subject='Votre article a été rejeté',
            message=f'Bonjour {author.first_name},\n\nVotre article "{instance.title}" n\'a pas été retenu pour publication. Vous pouvez le modifier et le soumettre à nouveau.\n\nCordialement,\nL\'équipe',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[author.email],
        )
