from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.core.paginator import Paginator, EmptyPage
from django.db.models import Count, Q
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from django.db.models import Sum, Count, Q as QFilter
from django.views.decorators.csrf import ensure_csrf_cookie
from django_ratelimit.decorators import ratelimit
from catalogue.models import Work, Category, Review, Comment
from .forms import CustomUserCreationForm, CustomAuthenticationForm, ProfileUpdateForm, ProfileForm
from .models import Profile, CustomUser, EmailVerificationToken
from .decorators import contributor_required, admin_required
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

    for review in Review.objects.filter(work__author=user).exclude(author=user).select_related('author', 'work').order_by('-created_at')[:3]:
        reviewer_name = review.author.get_full_name() or review.author.username
        notifications.append({
            'icon': 'fa-star',
            'icon_bg': '#EDE9FE',
            'icon_color': '#7C3AED',
            'title': f'Nouvelle critique de {reviewer_name}',
            'message': f'Sur "{review.work.title}" : {review.content[:120]}',
            'time': review.created_at,
            'link': review.work.get_absolute_url() if review.work.status == 'published' else None,
        })

    for comment in Comment.objects.filter(work__author=user).exclude(author=user).select_related('author', 'work').order_by('-created_at')[:3]:
        commenter_name = comment.author.get_full_name() or comment.author.username
        notifications.append({
            'icon': 'fa-comment-dots',
            'icon_bg': '#DBEAFE',
            'icon_color': '#2563EB',
            'title': f'Nouveau commentaire de {commenter_name}',
            'message': f'Sur "{comment.work.title}" : {comment.content[:120]}',
            'time': comment.created_at,
            'link': comment.work.get_absolute_url() if comment.work.status == 'published' else None,
        })

    return sorted(notifications, key=lambda item: item['time'], reverse=True)[:10]


def review_stats(user):
    reviews = Review.objects.filter(author=user)
    return {
        'total': reviews.count(),
        'approved': reviews.filter(status='approved').count(),
        'pending': reviews.filter(status='pending').count(),
        'rejected': reviews.filter(status='rejected').count(),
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
    return render(request, 'register.html', {'form': form})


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
    return render(request, 'login.html', {'form': form})


@login_required
def logout_view(request):
    logout(request)
    return redirect('home')


@login_required
def dashboard_view(request):
    user = request.user
    if user.is_staff:
        return admin_dashboard(request)
    elif user.is_contributor:
        return contributor_dashboard_view(request)
    else:
        return user_dashboard_view(request)


@login_required
def user_dashboard_view(request):
    user = request.user
    my_works = Work.objects.filter(author=user)
    context = {
        'user': user,
        'stats': {
            'comments': Comment.objects.filter(author=user, status='approved').count(),
            'reviews': Review.objects.filter(author=user, status='approved').count(),
            'published_works': my_works.filter(status='published').count(),
            'total_views': my_works.aggregate(Sum('views_count'))['views_count__sum'] or 0,
            'total_downloads': my_works.aggregate(Sum('downloads_count'))['downloads_count__sum'] or 0,
            'notifications': 0,
            'readers': my_works.aggregate(Sum('views_count'))['views_count__sum'] or 0,
        },
        'recent_works': my_works.order_by('-created_at')[:5],
        'published_works': my_works.filter(status='published').order_by('-published_at')[:5],
    }
    return render(request, 'dashboard.html', context)


@login_required
@contributor_required
def contributor_dashboard_view(request):
    user = request.user
    my_works_qs = Work.objects.filter(author=user).select_related('category')
    total_views = my_works_qs.aggregate(Sum('views_count'))['views_count__sum'] or 0
    total_downloads = my_works_qs.aggregate(Sum('downloads_count'))['downloads_count__sum'] or 0
    my_works = my_works_qs.order_by('-created_at')
    my_reviews = Review.objects.filter(author=user).select_related('work', 'work__category').order_by('-created_at')[:8]
    my_comments = Comment.objects.filter(author=user).select_related('work', 'work__category').order_by('-created_at')[:8]
    notifications = build_author_notifications(user)

    context = {
        'user': user,
        'stats': {
            'total_works': my_works.count(),
            'published_works': my_works.filter(status='published').count(),
            'pending_works': my_works.filter(status='pending').count(),
            'rejected_works': my_works.filter(status='rejected').count(),
            'total_views': total_views,
            'total_downloads': total_downloads,
        },
        'my_works': my_works,
        'my_reviews': my_reviews,
        'my_comments': my_comments,
        'notifications': notifications,
        'recent_works': my_works.order_by('-created_at')[:10],
        'categories': Category.objects.filter(is_active=True).annotate(
            works_count=Count('works', filter=Q(works__author=user, works__status='published'))
        ),
    }
    return render(request, 'auteurDashboard.html', context)


@login_required
def my_reviews_view(request):
    reviews = Review.objects.filter(author=request.user).select_related('work', 'work__category').order_by('-created_at')
    return render(request, 'my_reviews.html', {
        'reviews': reviews,
        'stats': review_stats(request.user),
    })


@login_required
def my_comments_view(request):
    comments = Comment.objects.filter(author=request.user).select_related('work', 'work__category').order_by('-created_at')
    return render(request, 'my_comments.html', {
        'comments': comments,
        'stats': comment_stats(request.user),
    })


@login_required
def notifications_view(request):
    notifications = build_author_notifications(request.user)
    return render(request, 'notifications.html', {
        'notifications': notifications,
        'stats': {
            'pending_works': Work.objects.filter(author=request.user, status='pending').count(),
            'rejected_works': Work.objects.filter(author=request.user, status='rejected').count(),
            'published_works': Work.objects.filter(author=request.user, status='published').count(),
        },
    })


@login_required
@admin_required
def admin_dashboard(request):
    user = request.user
    total_works = Work.objects.count()
    published_works = Work.objects.filter(status='published').count()
    pending_works = Work.objects.filter(status='pending').count()
    rejected_works = Work.objects.filter(status='rejected').count()
    total_users = CustomUser.objects.count()
    total_contributors = CustomUser.objects.filter(role='contributor').count()
    total_categories = Category.objects.filter(is_active=True).count()
    total_views = Work.objects.aggregate(Sum('views_count'))['views_count__sum'] or 0
    total_downloads = Work.objects.aggregate(Sum('downloads_count'))['downloads_count__sum'] or 0
    recent_works = Work.objects.order_by('-created_at')[:10]
    pending_reviews = Review.objects.filter(status='pending').count()
    pending_comments = Comment.objects.filter(status='pending').count()
    context = {
        'user': user,
        'stats': {
            'total_works': total_works,
            'published_works': published_works,
            'pending_works': pending_works,
            'rejected_works': rejected_works,
            'total_users': total_users,
            'total_contributors': total_contributors,
            'total_categories': total_categories,
            'total_views': total_views,
            'total_downloads': total_downloads,
            'pending_reviews': pending_reviews,
            'pending_comments': pending_comments,
        },
        'recent_works': recent_works,
        'pending_works_list': Work.objects.filter(status='pending').select_related('author', 'category').order_by('-created_at')[:5],
        'pending_reviews_list': Review.objects.filter(status='pending').select_related('work', 'author')[:5],
        'pending_comments_list': Comment.objects.filter(status='pending').select_related('work', 'author')[:5],
    }
    return render(request, 'adminDashboard.html', context)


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
    return render(request, 'profile.html', {'form': form, 'profile_form': profile_form})
