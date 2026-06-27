# userprofile/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.core.paginator import Paginator, EmptyPage
from django.db.models import Count, Q, Avg, Sum
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django_ratelimit.decorators import ratelimit

from catalogue.models import Work, Category, Comment, Report, WorkSpoiler, APIKey, ExternalSubmission, APIImportLog
from .constants import ROLE_CHOICES
from .forms import CustomUserCreationForm, CustomAuthenticationForm, ProfileUpdateForm, ProfileForm
from .models import Profile, CustomUser, EmailVerificationToken
from .decorators import admin_required
from .services import check_and_promote_to_contributor, export_user_data, request_account_deletion


def build_author_notifications(user):
    notifications = []
    my_works = Work.objects.filter(author=user).select_related('category')

    for work in my_works.filter(status='pending').order_by('-updated_at')[:3]:
        notifications.append({
            'icon': 'fa-clock',
            'icon_bg': '#FEF3C7',
            'icon_color': '#D97706',
            'title': f'"{work.title}" est en attente de validation',
            'message': 'Votre article est en cours de révision par l’équipe.',
            'time': work.updated_at,
            'link': None,
        })
    for work in my_works.filter(status='rejected').order_by('-updated_at')[:2]:
        notifications.append({
            'icon': 'fa-times-circle',
            'icon_bg': '#FEE2E2',
            'icon_color': '#DC2626',
            'title': f'"{work.title}" nécessite une correction',
            'message': 'Consultez les motifs de rejet pour améliorer votre soumission.',
            'time': work.updated_at,
            'link': None,
        })
    for work in my_works.filter(status='published').order_by('-published_at')[:2]:
        notifications.append({
            'icon': 'fa-check-circle',
            'icon_bg': '#D1FAE5',
            'icon_color': '#059669',
            'title': f'"{work.title}" est publié',
            'message': 'Votre article est disponible dans le catalogue.',
            'time': work.published_at or work.updated_at,
            'link': work.get_absolute_url(),
        })

    for comment in Comment.objects.filter(work__author=user, parent__isnull=True).exclude(author=user).select_related('author', 'work').order_by('-created_at')[:3]:
        commenter_name = comment.author.get_full_name() or comment.author.username
        review_label = f"⭐ {comment.rating}/5 — Critique" if comment.rating else "💬 Commentaire"
        notifications.append({
            'icon': 'fa-star' if comment.rating else 'fa-comment-dots',
            'icon_bg': '#EDE9FE' if comment.rating else '#DBEAFE',
            'icon_color': '#7C3AED' if comment.rating else '#2563EB',
            'title': f'{review_label} de {commenter_name}',
            'message': f'Sur "{comment.work.title}" : {comment.content[:120]}',
            'time': comment.created_at,
            'link': comment.work.get_absolute_url() if comment.work.status == 'published' else None,
        })

    return sorted(notifications, key=lambda item: item['time'], reverse=True)[:10]


def review_stats(user):
    comments = Comment.objects.filter(author=user, rating__isnull=False)
    return {
        'total': comments.count(),
        'approved': comments.filter(status='approved').count(),
        'pending': comments.filter(status='pending').count(),
        'rejected': comments.filter(status='rejected').count(),
    }


def comment_stats(user):
    comments = Comment.objects.filter(author=user)
    return {
        'total': comments.count(),
        'approved': comments.filter(status='approved').count(),
        'pending': comments.filter(status='pending').count(),
        'rejected': comments.filter(status='rejected').count(),
    }


@ensure_csrf_cookie
@ratelimit(key='post:username', rate='10/m', block=True)
@ratelimit(key='ip', rate='20/m', block=True)
def register_view(request):
    if request.method == 'POST':
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            token = EmailVerificationToken.objects.create(user=user)
            verification_url = request.build_absolute_uri(
                f'/user/verify-email/{token.token}/'
            )
            send_mail(
                subject='Vérifiez votre adresse email',
                message=f'Bonjour {user.first_name},\n\nCliquez sur ce lien pour vérifier votre email : {verification_url}\n\nCordialement,\nL\'équipe Mémoire Écrite',
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
            )
            messages.success(request, 'Inscription réussie. Vérifiez votre email pour activer votre compte.')
            return redirect('userprofile:login')
    else:
        form = CustomUserCreationForm()
    
    #  CORRECTION : préfixe userprofile/
    return render(request, 'userprofile/register.html', {'form': form})


def verify_email_view(request, token):
    token_obj = get_object_or_404(EmailVerificationToken, token=token)
    if not token_obj.is_valid():
        messages.error(request, 'Lien invalide ou expiré.')
        return redirect('userprofile:login')
    token_obj.verified_at = timezone.now()
    token_obj.save(update_fields=['verified_at'])
    messages.success(request, 'Email vérifié. Vous pouvez maintenant vous connecter.')
    return redirect('userprofile:login')


@ensure_csrf_cookie
@ratelimit(key='post:username', rate='10/m', block=True)
@ratelimit(key='ip', rate='20/m', block=True)
def login_view(request):
    if request.method == 'POST':
        form = CustomAuthenticationForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            return redirect('userprofile:dashboard')
    else:
        form = CustomAuthenticationForm()
    
    #  CORRECTION : préfixe userprofile/
    return render(request, 'userprofile/login.html', {'form': form})


@login_required
def logout_view(request):
    logout(request)
    return redirect('/')


@login_required
def dashboard_view(request):
    user = request.user
    my_works = Work.objects.filter(author=user)

    common_stats = {
        'published_works': my_works.filter(status='published').count(),
        'pending_works': my_works.filter(status='pending').count(),
        'rejected_works': my_works.filter(status='rejected').count(),
        'total_works': my_works.count(),
        'notifications': 0,
    }

    if user.is_staff:
        pending_reviews_count = Comment.objects.filter(status='pending', rating__isnull=False).count()
        pending_comments_count = Comment.objects.filter(status='pending', rating__isnull=True).count()
        pending_reports_count = Report.objects.filter(status='pending').count()
        stats = {
            **common_stats,
            'total_works': Work.objects.count(),
            'total_users': CustomUser.objects.count(),
            'total_contributors': CustomUser.objects.filter(role='contributor').count(),
            'total_categories': Category.objects.filter(is_active=True).count(),
            'pending_reviews': pending_reviews_count,
            'pending_comments': pending_comments_count,
            'pending_reports': pending_reports_count,
            'total_views': Work.objects.aggregate(Sum('views_count'))['views_count__sum'] or 0,
            'total_downloads': Work.objects.aggregate(Sum('downloads_count'))['downloads_count__sum'] or 0,
            'notifications': pending_reviews_count + pending_comments_count,
        }
        context = {
            'user': user,
            'stats': stats,
            'pending_works_list': Work.objects.filter(status='pending').select_related('author', 'category')[:5],
            'recent_works': Work.objects.order_by('-created_at')[:10],
        }
        return render(request, 'userprofile/dashboard.html', context)

    elif user.role == 'contributor':
        notifications = build_author_notifications(user)
        stats = {
            **common_stats,
            'total_downloads': my_works.aggregate(Sum('downloads_count'))['downloads_count__sum'] or 0,
            'reviews_received': Comment.objects.filter(work__author=user, rating__isnull=False).exclude(author=user).count(),
            'notifications': len(notifications),
        }
        context = {
            'user': user,
            'stats': stats,
            'recent_works': my_works.order_by('-created_at')[:10],
            'notifications': notifications,
        }
        return render(request, 'userprofile/dashboard.html', context)

    else:
        stats = {
            **common_stats,
            'comments': Comment.objects.filter(author=user, status='approved').count(),
            'reviews': Comment.objects.filter(author=user, rating__isnull=False, status='approved').count(),
            'total_downloads': my_works.aggregate(Sum('downloads_count'))['downloads_count__sum'] or 0,
        }
        context = {
            'user': user,
            'stats': stats,
            'recent_works': my_works.order_by('-created_at')[:5],
        }
        return render(request, 'userprofile/dashboard.html', context)


@login_required
def my_reviews_view(request):
    reviews = Comment.objects.filter(author=request.user, rating__isnull=False).select_related('work', 'work__category').order_by('-created_at')
    #  CORRECTION : préfixe userprofile/
    return render(request, 'userprofile/my_reviews.html', {
        'reviews': reviews,
        'stats': review_stats(request.user),
    })


@login_required
def my_comments_view(request):
    comments = Comment.objects.filter(author=request.user).select_related('work', 'work__category').order_by('-created_at')
    #  CORRECTION : préfixe userprofile/
    return render(request, 'userprofile/my_comments.html', {
        'comments': comments,
        'stats': comment_stats(request.user),
    })


@login_required
def notifications_view(request):
    notifications = build_author_notifications(request.user)
    #  CORRECTION : préfixe userprofile/
    return render(request, 'userprofile/notifications.html', {
        'notifications': notifications,
        'stats': {
            'pending_works': Work.objects.filter(author=request.user, status='pending').count(),
            'rejected_works': Work.objects.filter(author=request.user, status='rejected').count(),
            'published_works': Work.objects.filter(author=request.user, status='published').count(),
        },
    })


@login_required
def profile_view(request):
    if request.method == 'POST':
        form = ProfileUpdateForm(request.POST, request.FILES, instance=request.user)
        profile, _ = Profile.objects.get_or_create(user=request.user)
        profile_form = ProfileForm(request.POST, instance=profile)
        if form.is_valid() and profile_form.is_valid():
            form.save()
            profile_form.save()
            messages.success(request, 'Profil mis à jour.')
            return redirect('userprofile:profile')
    else:
        form = ProfileUpdateForm(instance=request.user)
        profile, _ = Profile.objects.get_or_create(user=request.user)
        profile_form = ProfileForm(instance=profile)
    #  CORRECTION : préfixe userprofile/
    return render(request, 'userprofile/profile.html', {'form': form, 'profile_form': profile_form})


@login_required
@admin_required
def admin_reports_view(request):
    reports = Report.objects.select_related('comment', 'comment__work', 'reporter').order_by('-created_at')
    if request.method == 'POST':
        report_id = request.POST.get('report_id')
        action = request.POST.get('action')
        report = get_object_or_404(Report, id=report_id)
        if action == 'resolve':
            report.status = 'resolved'
            report.comment.is_hidden = True
            report.comment.save()
            messages.success(request, 'Signalement résolu. Commentaire masqué.')
        elif action == 'dismiss':
            report.status = 'dismissed'
            report.save()
            messages.info(request, 'Signalement rejeté.')
        report.save()
        return redirect('userprofile:admin_reports')
    pending_reports_count = reports.filter(status='pending').count()
    resolved_reports_count = reports.filter(status='resolved').count()
    #  CORRECTION : préfixe userprofile/
    return render(request, 'userprofile/admin_reports.html', {
        'reports': reports,
        'pending_count': pending_reports_count,
        'resolved_count': resolved_reports_count,
        'hide_footer': True,
    })


@login_required
@admin_required
def admin_import_csv_view(request):
    if request.method == 'POST':
        csv_file = request.FILES.get('csv_file')
        if not csv_file:
            messages.error(request, 'Veuillez sélectionner un fichier CSV.')
            return redirect('userprofile:admin_import_csv')
        if not csv_file.name.endswith('.csv'):
            messages.error(request, 'Format invalide. Seuls les fichiers CSV sont acceptés.')
            return redirect('userprofile:admin_import_csv')
        try:
            import csv, io
            decoded = csv_file.read().decode('utf-8')
            reader = csv.DictReader(io.StringIO(decoded))
            imported = 0
            errors = 0
            for row in reader:
                try:
                    category_slug = row.get('categorie', '').strip()
                    category = Category.objects.filter(slug=category_slug).first()
                    if not category:
                        category = Category.objects.create(name=row.get('categorie', 'Non classé'))
                    Work.objects.create(
                        title=row.get('titre', 'Sans titre'),
                        author=CustomUser.objects.filter(username=row.get('auteur', '')).first() or request.user,
                        category=category,
                        abstract=row.get('resume', ''),
                        tags=row.get('mots_cles', ''),
                        language=row.get('langue', 'fr'),
                        pages=int(row.get('pages', 0) or 0) or None,
                        institution=row.get('institution', ''),
                        status='published',
                    )
                    imported += 1
                except Exception:
                    errors += 1
            status = 'success' if errors == 0 else ('partial' if imported > 0 else 'error')
            APIImportLog.objects.create(
                import_type='csv',
                performed_by=request.user,
                records_imported=imported,
                records_failed=errors,
                status=status,
                file_name=csv_file.name,
            )
            messages.success(request, f'Import terminé : {imported} œuvres importées, {errors} erreurs.')
        except Exception as e:
            APIImportLog.objects.create(
                import_type='csv',
                performed_by=request.user,
                records_imported=0,
                records_failed=0,
                status='error',
                error_message=str(e),
                file_name=csv_file.name if csv_file else '',
            )
        return redirect('userprofile:admin_import_csv')
    #  CORRECTION : préfixe userprofile/
    return render(request, 'userprofile/admin_import_csv.html', {'hide_footer': True})


@login_required
@admin_required
def admin_api_keys_view(request):
    keys = APIKey.objects.filter(user=request.user).order_by('-created_at')
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'create':
            import secrets
            APIKey.objects.create(
                user=request.user,
                name=request.POST.get('name', f'API Key {APIKey.objects.count()+1}'),
                key=secrets.token_urlsafe(32),
            )
            messages.success(request, 'Nouvelle clé générée.')
        elif action == 'revoke':
            key_id = request.POST.get('key_id')
            APIKey.objects.filter(id=key_id, user=request.user).update(is_active=False)
            messages.success(request, 'Clé révoquée.')
        return redirect('userprofile:admin_api_keys')
    #  CORRECTION : préfixe userprofile/
    return render(request, 'userprofile/api_keys.html', {'api_keys': keys})


@login_required
@admin_required
def admin_external_submissions_view(request):
    submissions = ExternalSubmission.objects.select_related('work', 'submitter').order_by('-created_at')
    pending_count = submissions.filter(work__status='pending').count()
    accepted_count = submissions.filter(work__status='published').count()
    rejected_count = submissions.filter(work__status='rejected').count()
    if request.method == 'POST':
        sub_id = request.POST.get('submission_id')
        action = request.POST.get('action')
        sub = get_object_or_404(ExternalSubmission, id=sub_id)
        if action == 'accept':
            sub.work.status = 'published'
            sub.work.save()
            messages.success(request, 'Soumission acceptée et œuvre publiée.')
        elif action == 'reject':
            sub.work.status = 'rejected'
            sub.work.save()
            messages.info(request, 'Soumission rejetée.')
        return redirect('userprofile:admin_external_submissions')
    #  CORRECTION : préfixe userprofile/
    return render(request, 'userprofile/admin_external_submissions.html', {
        'submissions': submissions,
        'pending_count': pending_count,
        'accepted_count': accepted_count,
        'rejected_count': rejected_count,
        'hide_footer': True,
    })


@login_required
@admin_required
def admin_users_view(request):
    users = CustomUser.objects.all().select_related('profile').order_by('-date_joined')
    role_filter = request.GET.get('role', '')
    status_filter = request.GET.get('status', '')
    search = request.GET.get('q', '').strip()
    if role_filter:
        users = users.filter(role=role_filter)
    if status_filter == 'active':
        users = users.filter(is_active=True)
    elif status_filter == 'inactive':
        users = users.filter(is_active=False)
    if search:
        users = users.filter(
            Q(username__icontains=search) |
            Q(first_name__icontains=search) |
            Q(last_name__icontains=search) |
            Q(email__icontains=search)
        )
    paginator = Paginator(users, 20)
    page = request.GET.get('page', 1)
    try:
        users_page = paginator.page(page)
    except EmptyPage:
        users_page = paginator.page(paginator.num_pages)
    if request.method == 'POST':
        user_id = request.POST.get('user_id')
        action = request.POST.get('action')
        target = get_object_or_404(CustomUser, id=user_id)
        if action == 'toggle_active':
            target.is_active = not target.is_active
            target.save()
            status = 'activé' if target.is_active else 'désactivé'
            messages.success(request, f'Utilisateur {target.username} {status}.')
        elif action == 'change_role':
            new_role = request.POST.get('role')
            if new_role in dict(ROLE_CHOICES):
                target.role = new_role
                target.save()
                from userprofile.services import check_and_promote_to_contributor
                check_and_promote_to_contributor(target)
                messages.success(request, f'Rôle de {target.username} mis à jour.')
        return redirect('userprofile:admin_users')
    #  CORRECTION : préfixe userprofile/
    return render(request, 'userprofile/admin_users.html', {
        'users': users_page,
        'role_choices': ROLE_CHOICES,
        'current_role': role_filter,
        'current_status': status_filter,
        'search_query': search,
        'hide_footer': True,
    })


@login_required
@admin_required
def admin_stats_view(request):
    total_works = Work.objects.count()
    published = Work.objects.filter(status='published').count()
    pending = Work.objects.filter(status='pending').count()
    rejected = Work.objects.filter(status='rejected').count()
    draft = Work.objects.filter(status='draft').count()
    total_users = CustomUser.objects.count()
    total_comments = Comment.objects.count()
    pending_comments = Comment.objects.filter(status='pending').count()
    total_reviews = Comment.objects.filter(rating__isnull=False).count()
    pending_reviews = Comment.objects.filter(status='pending', rating__isnull=False).count()
    total_reports = Report.objects.count()
    pending_reports = Report.objects.filter(status='pending').count()
    resolved_reports = Report.objects.filter(status='resolved').count()
    total_api_keys = APIKey.objects.filter(is_active=True).count()
    total_submissions = ExternalSubmission.objects.count()
    total_categories = Category.objects.filter(is_active=True).count()
    avg_rating = Comment.objects.filter(rating__isnull=False).aggregate(avg=Avg('rating'))['avg'] or 0
    total_views = Work.objects.aggregate(total=Sum('views_count'))['total'] or 0
    total_downloads = Work.objects.aggregate(total=Sum('downloads_count'))['total'] or 0

    works_by_month = Work.objects.filter(status='published').extra(
        select={'month': "strftime('%%Y-%%m', published_at)"}
    ).values('month').annotate(count=Count('id')).order_by('month')[:12]

    users_by_month = CustomUser.objects.extra(
        select={'month': "strftime('%%Y-%%m', date_joined)"}
    ).values('month').annotate(count=Count('id')).order_by('month')[:12]

    top_categories = Category.objects.filter(is_active=True).annotate(
        works_count=Count('works', filter=Q(works__status='published'))
    ).order_by('-works_count')[:10]

    top_authors = CustomUser.objects.annotate(
        pub_count=Count('works', filter=Q(works__status='published'))
    ).filter(pub_count__gt=0).order_by('-pub_count')[:10]

    context = {
        'total_works': total_works,
        'published': published,
        'pending': pending,
        'rejected': rejected,
        'draft': draft,
        'total_users': total_users,
        'total_comments': total_comments,
        'pending_comments': pending_comments,
        'total_reviews': total_reviews,
        'pending_reviews': pending_reviews,
        'total_reports': total_reports,
        'pending_reports': pending_reports,
        'resolved_reports': resolved_reports,
        'total_api_keys': total_api_keys,
        'total_submissions': total_submissions,
        'total_categories': total_categories,
        'avg_rating': round(avg_rating, 1),
        'total_views': total_views,
        'total_downloads': total_downloads,
        'works_by_month': works_by_month,
        'users_by_month': users_by_month,
        'top_categories': top_categories,
        'top_authors': top_authors,
    }
    #  CORRECTION : préfixe userprofile/
    return render(request, 'userprofile/admin_stats.html', {**context, 'hide_footer': True})


@login_required
@admin_required
def admin_send_notification_view(request):
    users = CustomUser.objects.filter(is_active=True).order_by('username')
    role_filter = request.GET.get('role', '')
    if role_filter:
        users = users.filter(role=role_filter)
    if request.method == 'POST':
        recipient_type = request.POST.get('recipient_type', 'all')
        recipient_ids = request.POST.getlist('recipients')
        subject = request.POST.get('subject', '').strip()
        message = request.POST.get('message', '').strip()
        if not subject or not message:
            messages.error(request, 'Le sujet et le message sont obligatoires.')
            return redirect('userprofile:admin_send_notification')
        from django.core.mail import send_mail
        if recipient_type == 'all':
            recipients = list(CustomUser.objects.filter(is_active=True).values_list('email', flat=True))
        elif recipient_type == 'contributors':
            recipients = list(CustomUser.objects.filter(is_active=True, role='contributor').values_list('email', flat=True))
        elif recipient_type == 'staff':
            recipients = list(CustomUser.objects.filter(is_active=True, is_staff=True).values_list('email', flat=True))
        elif recipient_type == 'selected' and recipient_ids:
            recipients = list(CustomUser.objects.filter(id__in=recipient_ids, is_active=True).values_list('email', flat=True))
        else:
            recipients = []
        if recipients:
            send_mail(
                subject=f'[Mémoire Écrite] {subject}',
                message=message,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=recipients,
                fail_silently=True,
            )
            messages.success(request, f'Notification envoyée à {len(recipients)} destinataire(s).')
        else:
            messages.warning(request, 'Aucun destinataire trouvé.')
        return redirect('userprofile:admin_send_notification')
    role_choices = [
        ('', 'Tous'),
        ('user', 'Utilisateurs'),
        ('contributor', 'Contributeurs'),
        ('admin', 'Administrateurs'),
    ]
    #  CORRECTION : préfixe userprofile/
    return render(request, 'userprofile/admin_send_notification.html', {
        'users': users,
        'role_choices': role_choices,
        'staff_count': CustomUser.objects.filter(is_staff=True, is_active=True).count(),
        'total_active': CustomUser.objects.filter(is_active=True).count(),
        'hide_footer': True,
    })


@login_required
@admin_required
def admin_reviews_moderation_view(request):
    pending_reviews = Comment.objects.filter(
        status='pending', rating__isnull=False
    ).select_related('work', 'author', 'work__category').order_by('-created_at')
    if request.method == 'POST':
        comment_id = request.POST.get('comment_id')
        action = request.POST.get('action')
        comment = get_object_or_404(Comment, id=comment_id)
        if action == 'approve':
            comment.status = 'approved'
            comment.save()
            if comment.author and comment.rating:
                comment.author.approved_reviews_count += 1
                comment.author.save()
            messages.success(request, 'Critique approuvée.')
        elif action == 'reject':
            comment.status = 'rejected'
            comment.save()
            messages.info(request, 'Critique rejetée.')
        return redirect('userprofile:admin_reviews_moderation')
    stats = {
        'total': Comment.objects.filter(rating__isnull=False).count(),
        'approved': Comment.objects.filter(status='approved', rating__isnull=False).count(),
        'rejected': Comment.objects.filter(status='rejected', rating__isnull=False).count(),
    }
    flagged_reviews = Comment.objects.filter(
        status='approved', rating__isnull=False
    ).filter(reports__isnull=False).select_related('work', 'author', 'work__category').prefetch_related('reports').distinct()
    all_reviews = Comment.objects.filter(
        rating__isnull=False
    ).select_related('work', 'author', 'work__category').prefetch_related('reports').order_by('-created_at')[:100]
    return render(request, 'userprofile/admin_reviews_moderation.html', {
        'pending_reviews': pending_reviews,
        'flagged_reviews': flagged_reviews,
        'all_reviews': all_reviews,
        'stats': stats,
        'hide_footer': True,
    })


@login_required
@admin_required
def admin_comments_moderation_view(request):
    pending_comments = Comment.objects.filter(
        status='pending', rating__isnull=True
    ).select_related('work', 'author', 'work__category').order_by('-created_at')
    if request.method == 'POST':
        comment_id = request.POST.get('comment_id')
        action = request.POST.get('action')
        comment = get_object_or_404(Comment, id=comment_id)
        if action == 'approve':
            comment.status = 'approved'
            comment.save()
            if comment.author:
                comment.author.approved_comments_count += 1
                comment.author.save()
            messages.success(request, 'Commentaire approuvé.')
        elif action == 'reject':
            comment.status = 'rejected'
            comment.save()
            messages.info(request, 'Commentaire rejeté.')
        return redirect('userprofile:admin_comments_moderation')
    #  CORRECTION : préfixe userprofile/
    return render(request, 'userprofile/admin_comments_moderation.html', {
        'pending_comments': pending_comments,
        'hide_footer': True,
    })


@login_required
@admin_required
def admin_works_management_view(request):
    works = Work.objects.all().select_related('author', 'category', 'reviewer').order_by('-created_at')
    status_filter = request.GET.get('status', '')
    type_filter = request.GET.get('type', '')
    if status_filter:
        works = works.filter(status=status_filter)
    if type_filter:
        works = works.filter(work_type=type_filter)
    paginator = Paginator(works, 20)
    page = request.GET.get('page', 1)
    try:
        works_page = paginator.page(page)
    except EmptyPage:
        works_page = paginator.page(paginator.num_pages)
    if request.method == 'POST':
        work_id = request.POST.get('work_id')
        action = request.POST.get('action')
        work = get_object_or_404(Work, id=work_id)
        if action == 'publish':
            from django.utils import timezone
            work.status = 'published'
            work.published_at = timezone.now()
            work.save()
            messages.success(request, f'Article "{work.title}" publié.')
        elif action == 'reject':
            work.status = 'rejected'
            work.save()
            messages.info(request, f'Article "{work.title}" rejeté.')
        elif action == 'draft':
            work.status = 'draft'
            work.save()
            messages.info(request, f'Article "{work.title}" remis en brouillon.')
        return redirect('userprofile:admin_works_management')
    #  CORRECTION : préfixe userprofile/
    return render(request, 'userprofile/admin_works_management.html', {
        'works': works_page,
        'status_choices': Work.STATUS_CHOICES,
        'type_choices': Work.TYPE_CHOICES,
        'current_status': status_filter,
        'current_type': type_filter,
        'hide_footer': True,
    })


@login_required
@admin_required
def admin_import_logs_view(request):
    logs = APIImportLog.objects.select_related('performed_by').order_by('-created_at')
    import_type = request.GET.get('type', '')
    if import_type:
        logs = logs.filter(import_type=import_type)
    paginator = Paginator(logs, 20)
    page = request.GET.get('page', 1)
    try:
        logs_page = paginator.page(page)
    except EmptyPage:
        logs_page = paginator.page(paginator.num_pages)
    #  CORRECTION : préfixe userprofile/
    return render(request, 'userprofile/admin_import_logs.html', {
        'logs': logs_page,
        'current_type': import_type,
        'hide_footer': True,
    })


@login_required
@admin_required
def admin_traceability_view(request):
    from django.db.models import Value, CharField
    from django.db.models.functions import Concat

    q_type = request.GET.get('type', '')
    q_user = request.GET.get('user', '')
    q_work = request.GET.get('work', '')
    q_from = request.GET.get('from', '')
    q_to = request.GET.get('to', '')

    reviews = Comment.objects.filter(rating__isnull=False).select_related('author', 'work', 'work__category').order_by('-created_at')
    comments = Comment.objects.filter(rating__isnull=True, parent__isnull=True).select_related('author', 'work', 'work__category').order_by('-created_at')
    reports = Report.objects.select_related('comment', 'comment__work', 'reporter').order_by('-created_at')

    if q_user:
        reviews = reviews.filter(author__username__icontains=q_user)
        comments = comments.filter(author__username__icontains=q_user)
        reports = reports.filter(reporter__username__icontains=q_user)
    if q_work:
        reviews = reviews.filter(work__title__icontains=q_work)
        comments = comments.filter(work__title__icontains=q_work)
        reports = reports.filter(comment__work__title__icontains=q_work)
    if q_type == 'review':
        combined = [{'type': 'review', 'obj': r, 'author': r.author, 'work': r.work, 'created_at': r.created_at} for r in reviews[:100]]
    elif q_type == 'comment':
        combined = [{'type': 'comment', 'obj': c, 'author': c.author, 'work': c.work, 'created_at': c.created_at} for c in comments[:100]]
    elif q_type == 'report':
        combined = [{'type': 'report', 'obj': r, 'author': r.reporter, 'work': r.comment.work, 'created_at': r.created_at} for r in reports[:100]]
    else:
        combined = []
        for r in reviews[:50]:
            combined.append({'type': 'review', 'obj': r, 'author': r.author, 'work': r.work, 'created_at': r.created_at})
        for c in comments[:50]:
            combined.append({'type': 'comment', 'obj': c, 'author': c.author, 'work': c.work, 'created_at': c.created_at})
        for r in reports[:50]:
            combined.append({'type': 'report', 'obj': r, 'author': r.reporter, 'work': r.comment.work, 'created_at': r.created_at})
        combined.sort(key=lambda x: x['created_at'], reverse=True)

    paginator = Paginator(combined, 25)
    page = request.GET.get('page', 1)
    try:
        combined_page = paginator.page(page)
    except EmptyPage:
        combined_page = paginator.page(paginator.num_pages)

    all_users = CustomUser.objects.filter(is_active=True).order_by('username')[:200]

    # CORRECTION : préfixe userprofile/
    return render(request, 'userprofile/admin_traceability.html', {
        'combined': combined_page,
        'all_users': all_users,
        'q_type': q_type,
        'q_user': q_user,
        'q_work': q_work,
        'q_from': q_from,
        'q_to': q_to,
        'hide_footer': True,
    })