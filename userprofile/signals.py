from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.db.models import F
from django.contrib.auth import get_user_model
from .models import CustomUser, Profile
from .services import check_and_promote_to_contributor
from .constants import UserRole

User = get_user_model()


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
    if instance.role == UserRole.USER and not instance.is_staff:
        check_and_promote_to_contributor(instance)


_catalogue_status_tracker = {}




def _get_catalogue_model(name):
    from django.apps import apps
    return apps.get_model('catalogue', name)


@receiver(pre_save)
def _track_review_comment_status(sender, instance, **kwargs):
    if not hasattr(sender, '_meta') or not hasattr(sender._meta, 'app_label'):
        return
    if sender._meta.app_label != 'catalogue':
        return
    if sender.__name__ not in ('Comment',):
        return
    if not instance.pk:
        return
    try:
        previous = sender.objects.get(pk=instance.pk)
        _catalogue_status_tracker[instance.pk] = previous.status
    except sender.DoesNotExist:
        pass


@receiver(post_save)
def _apply_approved_counter(sender, instance, created, **kwargs):
    if not hasattr(sender, '_meta') or not hasattr(sender._meta, 'app_label'):
        return
    if sender._meta.app_label != 'catalogue':
        return
    if sender.__name__ not in ('Comment',):
        return
    previous_status = _catalogue_status_tracker.pop(instance.pk, None)
    if previous_status == 'approved' or instance.status != 'approved':
        return
    author = getattr(instance, 'author', None)
    if not author:
        return
    field = 'approved_reviews_count' if getattr(instance, 'rating', None) else 'approved_comments_count'
    User.objects.filter(pk=author.pk).update(**{field: F(field) + 1})
    try:
        user = User.objects.get(pk=author.pk)
    except User.DoesNotExist:
        return
    check_and_promote_to_contributor(user)