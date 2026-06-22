from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import CustomUser, Profile
from .services import check_and_promote_to_contributor


@receiver(post_save, sender=CustomUser)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)


@receiver(post_save, sender=CustomUser)
def save_user_profile(sender, instance, **kwargs):
    if hasattr(instance, 'profile'):
        instance.profile.save()


@receiver(post_save, sender=CustomUser)
def check_promotion_on_save(sender, instance, **kwargs):
    if instance.role == 'user':
        check_and_promote_to_contributor(instance)