from django.core.mail import send_mail
from django.conf import settings
from .constants import UserRole


def check_and_promote_to_contributor(user):
    if user.role != UserRole.USER:
        return False

    if user.check_contributor_eligibility():
        user.role = UserRole.CONTRIBUTOR
        user.save(update_fields=['role'])

        send_mail(
            subject='Vous êtes maintenant contributeur !',
            message=f'Bonjour {user.first_name},\n\nFélicitations ! Vous venez d\'obtenir le statut de contributeur sur notre plateforme culturelle. Vous pouvez désormais soumettre des articles, critiques et commentaires.\n\nCordialement,\nL\'équipe',
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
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