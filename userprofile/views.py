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
from django.http import HttpResponse, JsonResponse
from django_ratelimit.decorators import ratelimit
import csv
from datetime import timedelta

from catalogue.forms import ExternalSubmissionForm
from catalogue.models import Work, Category, Comment, Report, WorkSpoiler, APIKey, ExternalSubmission, APIImportLog
from .constants import ROLE_CHOICES
from .forms import CustomUserCreationForm, CustomAuthenticationForm, ProfileUpdateForm, ProfileForm
from .models import Profile, CustomUser, EmailVerificationToken, Notification
from .decorators import admin_required, contributor_required
from .services import (
    check_and_promote_to_contributor,
    export_user_data,
    request_account_deletion,
    build_sidebar_stats,
    create_notification,
    get_notification_icon,
)


def _notif_to_dict(notif):
    icon, icon_bg, icon_color = get_notification_icon(notif.notification_type)
    return {
        'icon': icon,
        'icon_bg': icon_bg,
        'icon_color': icon_color,
        'title': notif.title,
        'message': notif.message,
        'time': notif.created_at,
        'link': notif.link or None,
        'read': notif.is_read,
    }


def build_author_notifications(user):
    notifs = Notification.objects.filter(user=user).order_by('-created_at')[:10]
    return [_notif_to_dict(n) for n in notifs]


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
        all_works = Work.objects
        approved_reviews = Comment.objects.filter(status='approved', rating__isnull=False).count()
        approved_comments = Comment.objects.filter(status='approved', rating__isnull=True).count()
        stats = {
            **common_stats,
            'published_works': all_works.filter(status='published').count(),
            'pending_works': all_works.filter(status='pending').count(),
            'rejected_works': all_works.filter(status='rejected').count(),
            'total_works': all_works.count(),
            'total_users': CustomUser.objects.count(),
            'total_contributors': CustomUser.objects.filter(role='contributor').count(),
            'total_categories': Category.objects.filter(is_active=True).count(),
            'pending_reviews': pending_reviews_count,
            'pending_comments': pending_comments_count,
            'pending_reports': pending_reports_count,
            'approved_reviews': approved_reviews,
            'approved_comments': approved_comments,
            'total_views': Work.objects.aggregate(Sum('views_count'))['views_count__sum'] or 0,
            'total_downloads': Work.objects.aggregate(Sum('downloads_count'))['downloads_count__sum'] or 0,
            'notifications': pending_reviews_count + pending_comments_count,
        }
        works_by_month = Work.objects.filter(status='published').extra(
            select={'month': "to_char(published_at, 'YYYY-MM')"}
        ).values('month').annotate(count=Count('id')).order_by('month')[:12]
        users_by_month = CustomUser.objects.extra(
            select={'month': "to_char(date_joined, 'YYYY-MM')"}
        ).values('month').annotate(count=Count('id')).order_by('month')[:12]
        context = {
            'user': user,
            'stats': stats,
            'pending_works_list': Work.objects.filter(status='pending').select_related('author', 'category')[:5],
            'recent_works': Work.objects.order_by('-created_at')[:10],
            'works_by_month': list(works_by_month),
            'users_by_month': list(users_by_month),
        }
        return render(request, 'userprofile/dashboard.html', context)

    elif user.role == 'contributor':
        notifications = build_author_notifications(user)
        stats = {
            **common_stats,
            'total_views': my_works.aggregate(Sum('views_count'))['views_count__sum'] or 0,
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
            'total_views': my_works.aggregate(Sum('views_count'))['views_count__sum'] or 0,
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
    notifs = Notification.objects.filter(user=request.user).order_by('-created_at')
    stats = {
        'pending_works': Work.objects.filter(author=request.user, status='pending').count(),
        'rejected_works': Work.objects.filter(author=request.user, status='rejected').count(),
        'published_works': Work.objects.filter(author=request.user, status='published').count(),
        'unread_count': notifs.filter(is_read=False).count(),
    }
    notifications = [_notif_to_dict(n) for n in notifs[:50]]
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'mark_all_read':
            notifs.filter(is_read=False).update(is_read=True)
            messages.success(request, 'Toutes les notifications ont été marquées comme lues.')
            return redirect('userprofile:notifications')
    return render(request, 'userprofile/notifications.html', {
        'notifications': notifications,
        'stats': stats,
    })


@login_required
@contributor_required
def submit_external_work_view(request):
    if request.method == 'POST':
        form = ExternalSubmissionForm(request.POST, request.FILES)
        if form.is_valid():
            work = Work.objects.create(
                title=form.cleaned_data['title'],
                abstract=form.cleaned_data['abstract'],
                author=request.user,
                category=form.cleaned_data['category'],
                work_type=form.cleaned_data['work_type'],
                tags=form.cleaned_data.get('tags', ''),
                language=form.cleaned_data.get('language', 'fr'),
                institution=form.cleaned_data.get('institution', ''),
                status='pending',
            )
            ExternalSubmission.objects.create(
                work=work,
                submitter=request.user,
                note=form.cleaned_data.get('note', ''),
            )
            messages.success(request, 'Votre proposition a été soumise avec succès. Elle sera examinée par notre équipe.')
            return redirect('userprofile:dashboard')
    else:
        form = ExternalSubmissionForm()
    return render(request, 'userprofile/submit_external_work.html', {
        'form': form,
        'stats': build_sidebar_stats(request.user),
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
def admin_api_keys_view(request):
    keys = APIKey.objects.filter(user=request.user).order_by('-created_at')
    edit_key = None
    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'create':
            import secrets
            raw_key = secrets.token_urlsafe(32)
            new_key = APIKey.objects.create(
                user=request.user,
                name=request.POST.get('name', f'API Key {APIKey.objects.count()+1}'),
                key=raw_key,
                can_read=request.POST.get('can_read') == 'on',
                can_write=request.POST.get('can_write') == 'on',
                can_delete=request.POST.get('can_delete') == 'on',
                can_manage_users=request.POST.get('can_manage_users') == 'on',
                can_manage_works=request.POST.get('can_manage_works') == 'on',
                can_manage_reviews=request.POST.get('can_manage_reviews') == 'on',
                rate_limit=int(request.POST.get('rate_limit', 500)),
                expires_at=request.POST.get('expires_at') or None,
            )
            messages.success(request, f'Nouvelle clé générée : {new_key.name}. Clé (à conserver, affichée une seule fois) : {raw_key}')
        elif action == 'revoke':
            key_id = request.POST.get('key_id')
            APIKey.objects.filter(id=key_id, user=request.user).update(is_active=False)
            messages.success(request, 'Clé révoquée.')
        elif action == 'regenerate':
            import secrets
            key_id = request.POST.get('key_id')
            raw_key = secrets.token_urlsafe(32)
            APIKey.objects.filter(id=key_id, user=request.user).update(
                key=APIKey.hash_key(raw_key),
                last_used_at=None
            )
            messages.success(request, f'Clé régénérée. Nouvelle clé (à conserver) : {raw_key}')
        elif action == 'update_permissions':
            key_id = request.POST.get('key_id')
            APIKey.objects.filter(id=key_id, user=request.user).update(
                can_read=request.POST.get('can_read') == 'on',
                can_write=request.POST.get('can_write') == 'on',
                can_delete=request.POST.get('can_delete') == 'on',
                can_manage_users=request.POST.get('can_manage_users') == 'on',
                can_manage_works=request.POST.get('can_manage_works') == 'on',
                can_manage_reviews=request.POST.get('can_manage_reviews') == 'on',
                rate_limit=int(request.POST.get('rate_limit', 500)),
                expires_at=request.POST.get('expires_at') or None,
            )
            messages.success(request, 'Permissions mises à jour.')
        return redirect('userprofile:admin_api_keys')

    key_id = request.GET.get('edit')
    if key_id:
        try:
            edit_key = APIKey.objects.get(id=key_id, user=request.user)
        except APIKey.DoesNotExist:
            edit_key = None

    active_count = keys.filter(is_active=True).count()
    revoked_count = keys.filter(is_active=False).count()
    sidebar_stats = build_sidebar_stats(request.user)
    stats = {
        **sidebar_stats,
        'total_works': 0,
    }
    return render(request, 'userprofile/api_keys.html', {
        'api_keys': keys,
        'active_count': active_count,
        'revoked_count': revoked_count,
        'stats': stats,
        'edit_key': edit_key,
    })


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
    stats = build_sidebar_stats(request.user)
    #  CORRECTION : préfixe userprofile/
    return render(request, 'userprofile/admin_external_submissions.html', {
        'submissions': submissions,
        'pending_count': pending_count,
        'accepted_count': accepted_count,
        'rejected_count': rejected_count,
        'stats': stats,
        'hide_footer': True,
    })


@login_required
@admin_required
def admin_import_csv_view(request):
    if request.method == 'POST':
        csv_file = request.FILES.get('csv_file')
        import_mode = request.POST.get('import_mode', 'works')  # 'works' | 'comments' | 'reviews'

        if not csv_file:
            messages.error(request, 'Veuillez sélectionner un fichier CSV.')
            return redirect('userprofile:admin_import_csv')
        if not csv_file.name.endswith('.csv'):
            messages.error(request, 'Format invalide. Seuls les fichiers CSV sont acceptés.')
            return redirect('userprofile:admin_import_csv')

        import csv, io, json
        log = APIImportLog.objects.create(
            import_type='csv',
            performed_by=request.user,
            file_name=csv_file.name,
            file_size=csv_file.size,
            status='processing',
        )

        try:
            decoded = csv_file.read().decode('utf-8')
            reader = csv.DictReader(io.StringIO(decoded))
            rows = list(reader)
            total_rows = len(rows)
            imported_rows = 0
            error_rows = 0
            error_details = []

            # Compte générique pour les imports sans auteur identifié
            def get_or_create_guest():
                guest, _ = CustomUser.objects.get_or_create(
                    username='invite_valide',
                    defaults={'first_name': 'Invité', 'last_name': 'Validé', 'is_active': True}
                )
                return guest

            if import_mode == 'comments':
                # Colonnes attendues : work_slug, auteur (optionnel), contenu
                for idx, row in enumerate(rows, start=2):
                    try:
                        work_slug = row.get('work_slug', '').strip()
                        work = Work.objects.filter(slug=work_slug, status='published').first()
                        if not work:
                            raise ValueError(f'Œuvre introuvable : {work_slug}')
                        username = row.get('auteur', '').strip()
                        author = CustomUser.objects.filter(username=username).first() if username else None
                        if not author:
                            author = get_or_create_guest()
                        content = row.get('contenu', '').strip()
                        if len(content) < 10:
                            raise ValueError('Commentaire trop court (min 10 caractères)')
                        from catalogue.models import Comment
                        Comment.objects.create(
                            work=work,
                            author=author,
                            content=content,
                            status='approved',
                        )
                        imported_rows += 1
                    except Exception as e:
                        error_rows += 1
                        error_details.append({'row': idx, 'error': str(e), 'data': dict(row)})

            elif import_mode == 'reviews':
                # Colonnes attendues : work_slug, auteur (optionnel), note (1-5), contenu
                for idx, row in enumerate(rows, start=2):
                    try:
                        work_slug = row.get('work_slug', '').strip()
                        work = Work.objects.filter(slug=work_slug, status='published').first()
                        if not work:
                            raise ValueError(f'Œuvre introuvable : {work_slug}')
                        username = row.get('auteur', '').strip()
                        author = CustomUser.objects.filter(username=username).first() if username else None
                        if not author:
                            author = get_or_create_guest()
                        content = row.get('contenu', '').strip()
                        if len(content) < 50:
                            raise ValueError('Critique trop courte (min 50 caractères)')
                        try:
                            rating = int(row.get('note', 0) or 0)
                            if not (1 <= rating <= 5):
                                raise ValueError('Note invalide')
                        except (ValueError, TypeError):
                            raise ValueError(f'Note invalide : {row.get("note")}')
                        from catalogue.models import Comment
                        Comment.objects.create(
                            work=work,
                            author=author,
                            content=content,
                            rating=rating,
                            status='approved',
                        )
                        imported_rows += 1
                    except Exception as e:
                        error_rows += 1
                        error_details.append({'row': idx, 'error': str(e), 'data': dict(row)})

            else:
                # Mode œuvres (comportement original)
                for idx, row in enumerate(rows, start=2):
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
                        imported_rows += 1
                    except Exception as e:
                        error_rows += 1
                        error_details.append({'row': idx, 'error': str(e), 'data': dict(row)})

            log.total_rows = total_rows
            log.imported_rows = imported_rows
            log.error_rows = error_rows
            log.set_error_details_list(error_details)
            log.status = 'success' if error_rows == 0 else ('partial' if imported_rows > 0 else 'error')
            log.completed_at = timezone.now()
            label = {'works': 'œuvres', 'comments': 'commentaires', 'reviews': 'critiques'}.get(import_mode, 'éléments')
            log.error_message = f'{imported_rows} {label} importé(es), {error_rows} erreur(s)'
            log.save()

            if log.status == 'success':
                messages.success(request, f'Import terminé : {imported_rows} {label} importé(es).')
            elif log.status == 'partial':
                messages.warning(request, f'Import partiel : {imported_rows} {label} importé(es), {error_rows} erreur(s).')
            else:
                messages.error(request, f'Import échoué : {error_rows} erreur(s).')
        except Exception as e:
            log.status = 'error'
            log.error_message = str(e)
            log.completed_at = timezone.now()
            log.save()
            messages.error(request, f'Erreur lors de l\'import : {str(e)}')
        return redirect('userprofile:admin_import_logs')

    return render(request, 'userprofile/admin_import_csv.html', {
        'hide_footer': True,
        'stats': build_sidebar_stats(request.user),
        'works_cols': [
            ('titre',       True,  'Titre de l\'œuvre'),
            ('auteur',      False, 'Username de l\'auteur (sinon → vous)'),
            ('resume',      True,  'Résumé / abstract'),
            ('categorie',   True,  'Nom ou slug de la catégorie'),
            ('langue',      False, 'Code langue ISO (ex: fr, en)'),
            ('pages',       False, 'Nombre de pages'),
            ('institution', False, 'Institution d\'origine'),
            ('mots_cles',   False, 'Mots-clés séparés par des virgules'),
        ],
    })


@login_required
@admin_required
def download_import_template(request):
    mode = request.GET.get('mode', 'works')
    response = HttpResponse(content_type='text/csv')

    if mode == 'comments':
        response['Content-Disposition'] = 'attachment; filename="modele_import_commentaires.csv"'
        writer = csv.writer(response, delimiter=',', quotechar='"', quoting=csv.QUOTE_ALL)
        writer.writerow(['work_slug', 'auteur', 'contenu'])
        writer.writerow(['mon-oeuvre-slug', 'jeffjunior', 'Un commentaire de plus de 10 caractères sur cette œuvre.'])
    elif mode == 'reviews':
        response['Content-Disposition'] = 'attachment; filename="modele_import_critiques.csv"'
        writer = csv.writer(response, delimiter=',', quotechar='"', quoting=csv.QUOTE_ALL)
        writer.writerow(['work_slug', 'auteur', 'note', 'contenu'])
        writer.writerow(['mon-oeuvre-slug', 'jeffjunior', '4', 'Une critique détaillée de plus de 50 caractères sur cette œuvre remarquable.'])
    else:
        response['Content-Disposition'] = 'attachment; filename="modele_import_oeuvres.csv"'
        writer = csv.writer(response, delimiter=',', quotechar='"', quoting=csv.QUOTE_ALL)
        writer.writerow(['titre', 'auteur', 'resume', 'categorie', 'langue', 'pages', 'institution', 'mots_cles'])
        writer.writerow([
            "L'impact de l'IA sur le web", 'jeffjunior',
            "Analyse de l'impact de l'IA...", 'Informatique',
            'fr', '120', 'Université de Paris', 'IA,web,impact',
        ])
    return response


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
            from catalogue.utils import log_audit
            log_audit(request.user, 'role_change', target_type='User', target_id=target.id, description=f"{'Activé' if target.is_active else 'Désactivé'}: {target.username}", request=request)
            status = 'activé' if target.is_active else 'désactivé'
            messages.success(request, f'Utilisateur {target.username} {status}.')
        elif action == 'change_role':
            new_role = request.POST.get('role')
            if new_role in dict(ROLE_CHOICES):
                target.role = new_role
                target.save()
                from userprofile.services import check_and_promote_to_contributor
                check_and_promote_to_contributor(target)
                from catalogue.utils import log_audit
                log_audit(request.user, 'role_change', target_type='User', target_id=target.id, description=f"Rôle changé vers {new_role}: {target.username}", request=request)
                messages.success(request, f'Rôle de {target.username} mis à jour.')
        return redirect('userprofile:admin_users')
    stats = build_sidebar_stats(request.user)
    #  CORRECTION : préfixe userprofile/
    return render(request, 'userprofile/admin_users.html', {
        'users': users_page,
        'role_choices': ROLE_CHOICES,
        'current_role': role_filter,
        'current_status': status_filter,
        'search_query': search,
        'stats': stats,
        'hide_footer': True,
    })


@login_required
@admin_required
def admin_stats_view(request):
    now = timezone.now()
    first_of_month = now.replace(day=1)
    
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

    # Tendances (sur 30 jours)
    published_this_month = Work.objects.filter(status='published', created_at__gte=first_of_month).count()
    published_last_month = Work.objects.filter(status='published', created_at__lt=first_of_month, created_at__gte=(first_of_month - timedelta(days=30))).count()
    published_trend = {'value': abs(round(((published_this_month or 1) - (published_last_month or 1)) / (published_last_month or 1) * 100)), 'direction': 'up'} if published_last_month else {'value': 0, 'direction': 'neutral'}

    users_this_month = CustomUser.objects.filter(date_joined__gte=first_of_month).count()
    users_last_month = CustomUser.objects.filter(date_joined__lt=first_of_month, date_joined__gte=(first_of_month - timedelta(days=30))).count()
    users_trend = {'value': abs(round(((users_this_month or 1) - (users_last_month or 1)) / (users_last_month or 1) * 100)), 'direction': 'up'} if users_last_month else {'value': 0, 'direction': 'neutral'}

    works_by_month = list(Work.objects.filter(status='published').extra(
        select={'month': "to_char(published_at, 'YYYY-MM')"}
    ).values('month').annotate(count=Count('id')).order_by('month')[:12])
    
    max_works = max((w['count'] for w in works_by_month), default=1) if works_by_month else 1
    for w in works_by_month:
        w['height_pct'] = max(round((w['count'] / max_works) * 100), 4) if w['count'] else 0

    users_by_month = list(CustomUser.objects.extra(
        select={'month': "to_char(date_joined, 'YYYY-MM')"}
    ).values('month').annotate(count=Count('id')).order_by('month')[:12])
    
    max_users = max((u['count'] for u in users_by_month), default=1) if users_by_month else 1
    for u in users_by_month:
        u['height_pct'] = max(round((u['count'] / max_users) * 100), 4) if u['count'] else 0

    top_categories = Category.objects.filter(is_active=True).annotate(
        works_count=Count('works', filter=Q(works__status='published'))
    ).order_by('-works_count')[:10]

    top_authors = CustomUser.objects.annotate(
        pub_count=Count('works', filter=Q(works__status='published'))
    ).filter(pub_count__gt=0).order_by('-pub_count')[:10]

    recent_comments = Comment.objects.select_related(
        'author', 'work', 'work__category'
    ).order_by('-created_at')[:20]

    context = {
        'total_works': total_works,
        'published': published,
        'pending': pending,
        'rejected': rejected,
        'draft': draft,
        'total_users': total_users,
        'total_comments': total_comments,
        'published_trend': published_trend,
        'users_trend': users_trend,
        'total_reviews': total_reviews,
        'total_reports': total_reports,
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
        'recent_comments': recent_comments,
    }
    return render(request, 'userprofile/admin_stats.html', context)


@login_required
@admin_required
def admin_stats_export(request):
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
    total_downloads = Work.objects.aggregate(total=Sum('downloads_count'))['total'] or 0
    total_views = Work.objects.aggregate(total=Sum('views_count'))['total'] or 0

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="stats_export.csv"'
    writer = csv.writer(response)
    writer.writerow(['Indicateur', 'Valeur'])
    writer.writerow(['Total œuvres', total_works])
    writer.writerow(['Publiées', published])
    writer.writerow(['En attente', pending])
    writer.writerow(['Rejetées', rejected])
    writer.writerow(['Brouillons', draft])
    writer.writerow(['Total utilisateurs', total_users])
    writer.writerow(['Total commentaires', total_comments])
    writer.writerow(['Commentaires en attente', pending_comments])
    writer.writerow(['Total critiques', total_reviews])
    writer.writerow(['Critiques en attente', pending_reviews])
    writer.writerow(['Total signalements', total_reports])
    writer.writerow(['Signalements en attente', pending_reports])
    writer.writerow(['Signalements résolus', resolved_reports])
    writer.writerow(['Vues totales', total_views])
    writer.writerow(['Téléchargements totaux', total_downloads])
    return response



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
    stats = build_sidebar_stats(request.user)
    return render(request, 'userprofile/admin_send_notification.html', {
        'users': users,
        'role_choices': role_choices,
        'staff_count': CustomUser.objects.filter(is_staff=True, is_active=True).count(),
        'total_active': CustomUser.objects.filter(is_active=True).count(),
        'contributors_count': CustomUser.objects.filter(is_active=True, role='contributor').count(),
        'stats': stats,
        'hide_footer': True,
    })


@login_required
@admin_required
def admin_user_search_ajax(request):
    query = request.GET.get('q', '').strip()
    if len(query) < 2:
        return JsonResponse({'users': []})
    users = CustomUser.objects.filter(is_active=True).filter(
        Q(username__icontains=query) |
        Q(first_name__icontains=query) |
        Q(last_name__icontains=query) |
        Q(email__icontains=query)
    )[:20]
    data = [{
        'id': u.id,
        'name': u.get_full_name() or u.username,
        'email': u.email,
    } for u in users]
    return JsonResponse({'users': data})


@login_required
@admin_required
def admin_comments_moderation_view(request):
    pending_comments = Comment.objects.filter(
        status='pending', rating__isnull=True
    ).select_related('work', 'author', 'work__category').order_by('-created_at')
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
            if comment.author:
                if comment.rating:
                    comment.author.approved_reviews_count += 1
                else:
                    comment.author.approved_comments_count += 1
                comment.author.save()
                from userprofile.services import check_and_promote_to_contributor
                check_and_promote_to_contributor(comment.author)
                from userprofile.services import create_notification
                create_notification(
                    user=comment.author,
                    notification_type='moderation',
                    title='Votre commentaire a été approuvé',
                    message=f'Votre commentaire sur une œuvre a été validé par notre équipe de modération.',
                    link=comment.work.get_absolute_url() if comment.work.status == 'published' else '',
                )
            from catalogue.utils import log_audit
            log_audit(request.user, 'comment_approve', target_type='Comment', target_id=comment.id, request=request)
            messages.success(request, 'Approuvé.')
        elif action == 'reject':
            comment.status = 'rejected'
            comment.save()
            if comment.author:
                from userprofile.services import create_notification
                create_notification(
                    user=comment.author,
                    notification_type='moderation',
                    title='Votre commentaire a été rejeté',
                    message='Votre commentaire n\'a pas été retenu. Vous pouvez le modifier et le soumettre à nouveau.',
                    link='/user/mes-commentaires/',
                )
            from catalogue.utils import log_audit
            log_audit(request.user, 'comment_reject', target_type='Comment', target_id=comment.id, request=request)
            messages.info(request, 'Rejeté.')
        return redirect('userprofile:admin_comments_moderation')

    comment_stats = {
        'pending_comments': pending_comments.count(),
        'pending_reviews': pending_reviews.count(),
        'total_comments': Comment.objects.filter(rating__isnull=True).count(),
        'total_reviews': Comment.objects.filter(rating__isnull=False).count(),
    }
    flagged_reviews = Comment.objects.filter(
        status='approved', rating__isnull=False
    ).filter(reports__isnull=False).select_related('work', 'author', 'work__category').prefetch_related('reports').distinct()
    all_comments = Comment.objects.select_related(
        'work', 'author', 'work__category'
    ).order_by('-created_at')[:100]

    reports = Report.objects.select_related('comment', 'comment__work', 'reporter').order_by('-created_at')
    pending_reports_count = reports.filter(status='pending').count()

    stats = build_sidebar_stats(request.user)
    return render(request, 'userprofile/admin_comments_moderation.html', {
        'pending_comments': pending_comments,
        'pending_reviews': pending_reviews,
        'flagged_reviews': flagged_reviews,
        'all_comments': all_comments,
        'reports': reports,
        'pending_reports_count': pending_reports_count,
        'stats': stats,
        'comment_stats': comment_stats,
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
            if comment.author:
                comment.author.approved_reviews_count += 1
                comment.author.save()
                from userprofile.services import check_and_promote_to_contributor, create_notification
                check_and_promote_to_contributor(comment.author)
                create_notification(
                    user=comment.author,
                    notification_type='moderation',
                    title='Votre critique a été approuvée',
                    message=f'Votre critique de {comment.rating}/5 sur une œuvre a été validée par notre équipe de modération.',
                    link=comment.work.get_absolute_url() if comment.work.status == 'published' else '',
                )
            from catalogue.utils import log_audit
            log_audit(request.user, 'comment_approve', target_type='Comment', target_id=comment.id, request=request)
            messages.success(request, 'Critique approuvée.')
        elif action == 'reject':
            comment.status = 'rejected'
            comment.save()
            if comment.author:
                from userprofile.services import create_notification
                create_notification(
                    user=comment.author,
                    notification_type='moderation',
                    title='Votre critique a été rejetée',
                    message='Votre critique n\'a pas été retenue. Vous pouvez la modifier et la soumettre à nouveau.',
                    link='/user/mes-critiques/',
                )
            from catalogue.utils import log_audit
            log_audit(request.user, 'comment_reject', target_type='Comment', target_id=comment.id, request=request)
            messages.info(request, 'Critique rejetée.')
        return redirect('userprofile:admin_reviews_moderation')
    stats = build_sidebar_stats(request.user)
    return render(request, 'userprofile/admin_reviews_moderation.html', {
        'pending_reviews': pending_reviews,
        'stats': stats,
        'hide_footer': True,
    })


@login_required
@admin_required
def admin_reports_view(request):
    """Tableau de bord des signalements (comments/reviews reportés)."""
    reports = Report.objects.select_related('comment', 'comment__work', 'comment__author', 'reporter').order_by('-created_at')

    status_filter = request.GET.get('status', '')
    if status_filter:
        reports = reports.filter(status=status_filter)

    if request.method == 'POST':
        report_id = request.POST.get('report_id')
        action = request.POST.get('action')
        report = get_object_or_404(Report, id=report_id)
        if action == 'resolve':
            report.status = 'resolved'
            report.save()
            if report.reporter:
                from userprofile.services import create_notification
                create_notification(
                    user=report.reporter,
                    notification_type='report_resolved',
                    title='Votre signalement a été traité',
                    message=f'Le signalement sur un commentaire a été résolu par notre équipe de modération.',
                    link='/catalogue/oeuvres/' + report.comment.work.slug + '/',
                )
            messages.success(request, 'Signalement marqué comme résolu.')
        elif action == 'dismiss':
            report.status = 'dismissed'
            report.save()
            if report.reporter:
                from userprofile.services import create_notification
                create_notification(
                    user=report.reporter,
                    notification_type='report_dismissed',
                    title='Votre signalement a été rejeté',
                    message='Après examen, ce signalement n\'a pas donné lieu à une action de modération.',
                    link='/catalogue/oeuvres/' + report.comment.work.slug + '/',
                )
            messages.info(request, 'Signalement rejeté.')
        elif action == 'hide_comment':
            report.comment.status = 'rejected'
            report.comment.save()
            report.status = 'resolved'
            report.save()
            from catalogue.utils import log_audit
            log_audit(request.user, 'comment_reject', target_type='Comment', target_id=report.comment.id,
                      description='Masquage via tableau signalements', request=request)
            messages.warning(request, 'Commentaire masqué et signalement résolu.')
        return redirect('userprofile:admin_reports')

    paginator = Paginator(reports, 20)
    page = request.GET.get('page', 1)
    try:
        reports_page = paginator.page(page)
    except EmptyPage:
        reports_page = paginator.page(paginator.num_pages)

    pending_count = Report.objects.filter(status='pending').count()
    resolved_count = Report.objects.filter(status='resolved').count()
    dismissed_count = Report.objects.filter(status='dismissed').count()

    return render(request, 'userprofile/admin_reports.html', {
        'reports': reports_page,
        'pending_count': pending_count,
        'resolved_count': resolved_count,
        'dismissed_count': dismissed_count,
        'current_status': status_filter,
        'stats': build_sidebar_stats(request.user),
        'hide_footer': True,
    })


@login_required
def mark_notification_read(request, notification_id):
    notif = get_object_or_404(Notification, id=notification_id, user=request.user)
    notif.is_read = True
    notif.save(update_fields=['is_read'])
    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({'status': 'ok'})
    messages.success(request, 'Notification marquée comme lue.')
    return redirect('userprofile:notifications')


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
            from catalogue.utils import log_audit
            log_audit(request.user, 'work_status', target_type='Work', target_id=work.id, description=f"Publié: {work.title}", request=request)
            messages.success(request, f'Article "{work.title}" publié.')
        elif action == 'reject':
            work.status = 'rejected'
            work.save()
            from catalogue.utils import log_audit
            log_audit(request.user, 'work_status', target_type='Work', target_id=work.id, description=f"Rejeté: {work.title}", request=request)
            messages.info(request, f'Article "{work.title}" rejeté.')
        elif action == 'delete':
            title = work.title
            work.delete()
            from catalogue.utils import log_audit
            log_audit(request.user, 'work_delete', target_type='Work', target_id=work.id, description=f"Supprimé: {title}", request=request)
            messages.success(request, f'Article "{title}" supprimé définitivement.')
        elif action == 'draft':
            work.status = 'draft'
            work.save()
            from catalogue.utils import log_audit
            log_audit(request.user, 'work_status', target_type='Work', target_id=work.id, description=f"Brouillon: {work.title}", request=request)
            messages.info(request, f'Article "{work.title}" remis en brouillon.')
        return redirect('userprofile:admin_works_management')
    sidebar_stats = build_sidebar_stats(request.user)
    stats = {
        **sidebar_stats,
        'total_works': works.count(),
    }
    return render(request, 'userprofile/admin_works_management.html', {
        'works': works_page,
        'status_choices': Work.STATUS_CHOICES,
        'type_choices': Work.TYPE_CHOICES,
        'current_status': status_filter,
        'current_type': type_filter,
        'hide_footer': True,
        'stats': stats,
    })


@login_required
@admin_required
def admin_import_logs_view(request):
    logs = APIImportLog.objects.select_related('performed_by').order_by('-created_at')
    import_type = request.GET.get('type', '')
    if import_type:
        logs = logs.filter(import_type=import_type)

    if request.GET.get('format') == 'errors':
        log_id = request.GET.get('log_id')
        if not log_id:
            return JsonResponse({'errors': []})
        try:
            log = APIImportLog.objects.get(id=log_id)
            return JsonResponse({'errors': log.get_error_details_list()})
        except APIImportLog.DoesNotExist:
            return JsonResponse({'errors': []})

    paginator = Paginator(logs, 20)
    page = request.GET.get('page', 1)
    try:
        logs_page = paginator.page(page)
    except EmptyPage:
        logs_page = paginator.page(paginator.num_pages)

    from django.db.models import Sum, Count, Q
    from django.utils import timezone
    from datetime import timedelta

    all_logs = APIImportLog.objects.all()
    total = all_logs.count()
    success_logs = all_logs.filter(status='success')
    error_logs = all_logs.filter(status='error')
    partial_logs = all_logs.filter(status='partial')
    csv_logs = all_logs.filter(import_type='csv')
    api_logs = all_logs.filter(import_type='api')

    recent_30d = all_logs.filter(created_at__gte=timezone.now() - timedelta(days=30))
    recent_7d = all_logs.filter(created_at__gte=timezone.now() - timedelta(days=7))

    diag = {
        'total': total,
        'success_count': success_logs.count(),
        'error_count': error_logs.count(),
        'partial_count': partial_logs.count(),
        'csv_count': csv_logs.count(),
        'api_count': api_logs.count(),
        'total_records_imported': all_logs.aggregate(s=Sum('imported_rows'))['s'] or 0,
        'total_records_failed': all_logs.aggregate(s=Sum('error_rows'))['s'] or 0,
        'last_30d_count': recent_30d.count(),
        'last_7d_count': recent_7d.count(),
        'last_30d_imported': recent_30d.aggregate(s=Sum('imported_rows'))['s'] or 0,
        'last_7d_imported': recent_7d.aggregate(s=Sum('imported_rows'))['s'] or 0,
        'last_error': error_logs.order_by('-created_at').first(),
        'last_partial': partial_logs.order_by('-created_at').first(),
    }

    if diag['last_error'] and diag['last_error'].error_message:
        diag['last_error'].short_msg = diag['last_error'].error_message[:120]
    else:
        diag['last_error'] = None

    if diag['last_partial'] and diag['last_partial'].error_message:
        diag['last_partial'].short_msg = diag['last_partial'].error_message[:120]
    else:
        diag['last_partial'] = None

    if total > 0:
        diag['success_rate'] = round((success_logs.count() / total) * 100, 1)
    else:
        diag['success_rate'] = 0

    #  CORRECTION : préfixe userprofile/
    return render(request, 'userprofile/admin_import_logs.html', {
        'logs': logs_page,
        'current_type': import_type,
        'diag': diag,
        'stats': build_sidebar_stats(request.user),
        'hide_footer': True,
    })


@login_required
@admin_required
def admin_import_log_detail_view(request, log_id):
    log = get_object_or_404(APIImportLog, id=log_id)
    errors = log.get_error_details_list()
    if request.GET.get('format') == 'errors_json':
        data = {
            'log_id': log.id,
            'import_type': log.import_type,
            'file_name': log.file_name,
            'status': log.status,
            'total_rows': log.total_rows,
            'imported_rows': log.imported_rows,
            'error_rows': log.error_rows,
            'errors': errors,
        }
        response = JsonResponse(data, json_dumps_kwargs={'ensure_ascii': False, 'indent': 2})
        response['Content-Disposition'] = f'attachment; filename="import_{log.id}_errors.json"'
        return response
    return render(request, 'userprofile/admin_import_log_detail.html', {
        'log': log,
        'errors': errors,
        'stats': build_sidebar_stats(request.user),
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
        'stats': build_sidebar_stats(request.user),
        'hide_footer': True,
    })