from celery import shared_task
from django.utils import timezone
from django.db.models import Q
from django.core.mail import send_mail
from django.conf import settings
from .models import WorkAssignment


@shared_task
def send_revision_reminders():
    today = timezone.now()
    upcoming = WorkAssignment.objects.filter(
        Q(status='assigned') | Q(status='in_progress'),
        deadline__gte=today,
    )
    for assignment in upcoming:
        days_remaining = (assignment.deadline - today).days
        # Rappel J-7, J-3, J+1
        if days_remaining in (7, 3, 1):
            subject = f"Rappel : révision de « {assignment.work.title} » dans {days_remaining} jour(s)"
            message = (
                f"Bonjour {assignment.reviewer.first_name},\n\n"
                f"Ceci est un rappel automatique : la révision de l'article « {assignment.work.title} » doit être rendue le {assignment.deadline.strftime('%d/%m/%Y %H:%M')}.\n\n"
                "Cordialement,\nL'équipe Mémoire Écrite"
            )
            if assignment.reviewer.email:
                send_mail(
                    subject,
                    message,
                    settings.DEFAULT_FROM_EMAIL,
                    [assignment.reviewer.email],
                    fail_silently=True,
                )
    return f"Reminders processed: {upcoming.count()} active assignments"
