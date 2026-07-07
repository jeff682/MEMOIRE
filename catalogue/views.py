# catalogue/views.py
from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse, FileResponse, Http404
from django.core.paginator import Paginator, EmptyPage
from django.db.models import Count, Q, Avg
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.utils import timezone
from userprofile.decorators import contributor_required, admin_required
from userprofile.services import build_sidebar_stats
from userprofile.models import CustomUser
from .models import Work, Category, Comment, WorkAssignment, ReviewDecision, WorkSpoiler, Report, APIKey, WorkFollow, AuditLog, WorkView
from .forms import WorkForm, CommentForm, WorkAssignmentForm, ReviewDecisionForm
from .utils import log_audit


def _is_trusted(user):
    if not user.is_authenticated:
        return False
    if user.is_staff or getattr(user, 'role', '') == 'admin':
        return True
    if getattr(user, 'role', '') == 'contributor':
        return True
    return user.approved_comments_count >= 5 or user.approved_reviews_count >= 3


def catalogue_view(request):
    works_list = Work.objects.filter(status='published').select_related('author', 'category')

    category_slug = request.GET.get('category')
    if category_slug:
        works_list = works_list.filter(category__slug=category_slug)

    year = request.GET.get('year')
    if year:
        works_list = works_list.filter(published_at__year=year)

    work_type = request.GET.get('type')
    if work_type:
        works_list = works_list.filter(work_type=work_type)

    paginator = Paginator(works_list, 8)
    page = request.GET.get('page', 1)
    try:
        works = paginator.page(page)
    except EmptyPage:
        works = paginator.page(paginator.num_pages)

    categories = Category.objects.filter(is_active=True)

    selected_type = request.GET.get('type', '')
    selected_year = request.GET.get('year', '')

    # Années disponibles dynamiquement
    available_years = (
        Work.objects.filter(status='published', published_at__isnull=False)
        .dates('published_at', 'year', order='DESC')
    )

    return render(request, 'catalogue/catalogue.html', {
        'works': works,
        'categories': categories,
        'current_category': category_slug,
        'selected_type': selected_type,
        'selected_year': selected_year,
        'available_years': [d.year for d in available_years],
    })


def work_detail_view(request, slug):
    work = get_object_or_404(Work, slug=slug, status='published')

    import html
    import re
    if work.content:
        content = html.unescape(work.content)
        content = re.sub(r'<span class="ql-cursor">.*?</span>', '', content, flags=re.DOTALL)
        content = re.sub(r'<environment_details>.*?</environment_details>', '', content, flags=re.DOTALL)
        work.content = content
    if work.abstract:
        abstract = html.unescape(work.abstract)
        abstract = re.sub(r'<span class="ql-cursor">.*?</span>', '', abstract, flags=re.DOTALL)
        abstract = re.sub(r'<environment_details>.*?</environment_details>', '', abstract, flags=re.DOTALL)
        work.abstract = abstract

    session_key = request.session.session_key or ''
    ip_address = request.META.get('REMOTE_ADDR')
    user = request.user if request.user.is_authenticated else None

    already_viewed = WorkView.objects.filter(
        work=work,
        user=user,
        session_key=session_key,
    ).exists()

    if not already_viewed and (user or session_key or ip_address):
        WorkView.objects.create(
            work=work,
            user=user,
            session_key=session_key,
            ip_address=ip_address,
        )
        work.views_count = WorkView.objects.filter(work=work).count()
        work.save(update_fields=['views_count'])

    comments = work.comments.filter(status='approved', parent__isnull=True).order_by('-created_at')
    average_rating = comments.filter(rating__isnull=False).aggregate(Avg('rating'))['rating__avg']
    reviews_count = comments.filter(rating__isnull=False).count()
    tags_list = [t.strip() for t in work.tags.split(',') if t.strip()] if work.tags else []

    followers_count = work.followers.count()
    is_following = False
    if request.user.is_authenticated:
        is_following = WorkFollow.objects.filter(work=work, user=request.user).exists()

    word_count = len((work.abstract + ' ' + (work.content or '')).split())
    reading_time = max(1, round(word_count / 200))

    similar_works = []
    if work.category_id:
        similar_works = Work.objects.filter(status='published', category=work.category) \
            .exclude(id=work.id) \
            .order_by('-published_at')[:5]

    ctx = {
        'work': work,
        'comments': comments,
        'average_rating': average_rating,
        'tags_list': tags_list,
        'reviews_count': reviews_count,
        'followers_count': followers_count,
        'is_following': is_following,
        'reading_time': reading_time,
        'similar_works': similar_works,
    }
    if request.user.is_authenticated:
        ctx['stats'] = build_sidebar_stats(request.user)
    return render(request, 'catalogue/work_detail.html', ctx)


def domain_list_view(request):
    categories_list = Category.objects.filter(is_active=True).annotate(
        works_count=Count('works', filter=Q(works__status='published'))
    ).order_by('name')

    total_works = Work.objects.filter(status='published').count()
    works_with_institution = Work.objects.exclude(institution='').values_list('institution', flat=True).distinct().count()
    contributor_count = CustomUser.objects.filter(role='contributor').count()

    # Paginer les catégories (12 par page)
    paginator = Paginator(categories_list, 12)
    page = request.GET.get('page', 1)
    try:
        domains = paginator.page(page)
    except EmptyPage:
        domains = paginator.page(paginator.num_pages)

    #  CORRECTION : préfixe catalogue/
    return render(request, 'catalogue/domains.html', {
        'domains': domains,
        'total_domains': categories_list.count(),
        'total_works': total_works,
        'institutions_count': works_with_institution,
        'contributors_count': contributor_count,
    })


def domain_detail_view(request, slug):
    domain = get_object_or_404(Category, slug=slug, is_active=True)
    works_list = domain.works.filter(status='published').order_by('-created_at')

    paginator = Paginator(works_list, 12)
    page = request.GET.get('page', 1)
    try:
        works = paginator.page(page)
    except EmptyPage:
        works = paginator.page(paginator.num_pages)

    #  CORRECTION : préfixe catalogue/
    return render(request, 'catalogue/domain_detail.html', {
        'domain': domain,
        'works': works,
        'works_count': works_list.count(),
    })


def search_view(request):
    works_list = Work.objects.filter(status='published').select_related('author', 'category')

    q = request.GET.get('q', '').strip()
    if q:
        works_list = works_list.filter(
            Q(title__icontains=q) |
            Q(abstract__icontains=q) |
            Q(author__username__icontains=q) |
            Q(author__first_name__icontains=q) |
            Q(author__last_name__icontains=q)
        )

    category_slug = request.GET.get('category')
    if category_slug:
        works_list = works_list.filter(category__slug=category_slug)

    work_type = request.GET.get('type')
    if work_type:
        works_list = works_list.filter(work_type=work_type)

    year_from = request.GET.get('year_from')
    if year_from:
        works_list = works_list.filter(published_at__year__gte=int(year_from))

    year_to = request.GET.get('year_to')
    if year_to:
        works_list = works_list.filter(published_at__year__lte=int(year_to))

    status = request.GET.get('status')
    if status == 'published':
        works_list = works_list.filter(status='published')
    elif status == 'pending':
        works_list = works_list.filter(status='pending')

    author = request.GET.get('author', '').strip()
    if author:
        works_list = works_list.filter(
            Q(author__username__icontains=author) |
            Q(author__first_name__icontains=author) |
            Q(author__last_name__icontains=author)
        )

    institution = request.GET.get('institution', '').strip()
    if institution:
        pass

    sort = request.GET.get('sort', 'pertinence')
    if sort == 'date':
        works_list = works_list.order_by('-published_at')
    elif sort == 'popularite':
        works_list = works_list.order_by('-views_count')
    elif sort == 'telechargements':
        works_list = works_list.order_by('-downloads_count')
    else:
        works_list = works_list.order_by('-created_at')

    paginator = Paginator(works_list, 10)
    page = request.GET.get('page', 1)
    try:
        works = paginator.page(page)
    except EmptyPage:
        works = paginator.page(paginator.num_pages)

    categories = Category.objects.filter(is_active=True)

    # CORRECTION : préfixe core/ (car recherche.html est dans core)
    return render(request, 'core/recherche.html', {
        'works': works,
        'categories': categories,
        'query': q,
        'selected_category': category_slug,
        'selected_type': work_type,
        'selected_status': status,
        'sort': sort,
    })


@login_required
def edit_work_view(request, slug):
    work = get_object_or_404(Work, slug=slug, author=request.user)
    if request.method == 'POST':
        form = WorkForm(request.POST, request.FILES, instance=work)
        if form.is_valid():
            form.save()
            messages.success(request, 'Article modifié avec succès.')
            return redirect('catalogue:my_articles')
    else:
        form = WorkForm(instance=work)
    categories = Category.objects.filter(is_active=True)
    #  CORRECTION : préfixe catalogue/
    return render(request, 'catalogue/submit_article.html', {'form': form, 'categories': categories, 'editing': True, 'work': work})


@login_required
def delete_work_view(request, slug):
    work = get_object_or_404(Work, slug=slug, author=request.user)
    if request.method == 'POST':
        title = work.title
        work.delete()
        messages.success(request, f'Article "{title}" supprimé avec succès.')
        return redirect('catalogue:my_articles')
    return render(request, 'catalogue/confirm_delete.html', {
        'work': work,
        'stats': build_sidebar_stats(request.user),
    })


@login_required
def my_articles_view(request):
    works = request.user.works.order_by('-created_at').prefetch_related(
        'comments'
    )
    status_counts = {
        'published': works.filter(status='published').count(),
        'pending': works.filter(status='pending').count(),
        'rejected': works.filter(status='rejected').count(),
    }
    #  CORRECTION : préfixe userprofile/ (car my_articles.html est dans userprofile)
    return render(request, 'userprofile/my_articles.html', {
        'works': works,
        'status_counts': status_counts,
        'stats': {**build_sidebar_stats(request.user), 'total_works': works.count()},
    })


@login_required
def submit_article_view(request):
    my_works = request.user.works
    sidebar_stats = build_sidebar_stats(request.user)
    stats = {
        'total_works': my_works.count(),
        'published_works': my_works.filter(status='published').count(),
        'pending_works': my_works.filter(status='pending').count(),
        'rejected_works': my_works.filter(status='rejected').count(),
        **sidebar_stats,
    }
    if request.method == 'POST':
        # Le contenu Quill arrive dans POST['content'] via le hidden input
        post_data = request.POST.copy()
        form = WorkForm(post_data, request.FILES)
        if form.is_valid():
            work = form.save(commit=False)
            work.author = request.user
            work.status = 'pending'
            work.save()
            messages.success(request, 'Votre article a été soumis avec succès.')
            return redirect('userprofile:dashboard')
        else:
            messages.error(request, 'Veuillez corriger les erreurs dans le formulaire.')
    else:
        form = WorkForm()

    categories = Category.objects.filter(is_active=True)
    return render(request, 'catalogue/submit_article.html', {'form': form, 'categories': categories, 'stats': stats})


@login_required
@contributor_required
@admin_required
def assign_reviewer_view(request, slug):
    work = get_object_or_404(Work, slug=slug, status='pending')
    if request.method == 'POST':
        form = WorkAssignmentForm(request.POST)
        if form.is_valid():
            assignment = form.save(commit=False)
            assignment.work = work
            assignment.save()
            messages.success(request, 'Réviseur assigné avec succès.')
            return redirect('catalogue:detail', slug=work.slug)
    else:
        form = WorkAssignmentForm()
    #  CORRECTION : préfixe catalogue/
    return render(request, 'catalogue/assign_reviewer.html', {'form': form, 'work': work})


@login_required
@contributor_required
def review_decision_view(request, slug):
    assignment = get_object_or_404(WorkAssignment, work__slug=slug, reviewer=request.user, status='in_progress')
    if request.method == 'POST':
        form = ReviewDecisionForm(request.POST)
        if form.is_valid():
            decision = form.save(commit=False)
            decision.assignment = assignment
            decision.save()
            assignment.status = 'completed'
            assignment.save(update_fields=['status'])
            messages.success(request, 'Votre décision a été enregistrée.')
            return redirect('catalogue:detail', slug=assignment.work.slug)
    else:
        form = ReviewDecisionForm()
    #  CORRECTION : préfixe catalogue/
    return render(request, 'catalogue/review_decision.html', {'form': form, 'assignment': assignment})


@login_required
def add_review_view(request, slug):
    work = get_object_or_404(Work, slug=slug, status='published')
    if request.method == 'POST':
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.work = work
            comment.author = request.user
            comment.rating = form.cleaned_data.get('rating', 0) or None
            comment.status = 'approved' if _is_trusted(request.user) else 'pending'
            comment.save()

            if comment.rating:
                if comment.status == 'approved':
                    messages.success(request, 'Votre critique a été publiée directement.')
                else:
                    messages.info(request, 'Votre critique a été soumise et est en attente de modération par l\'équipe.')
            else:
                if comment.status == 'approved':
                    messages.success(request, 'Votre commentaire a été publié directement.')
                else:
                    messages.info(request, 'Votre commentaire a été soumis et est en attente de modération.')
            return redirect('catalogue:detail', slug=work.slug)
    return redirect('catalogue:detail', slug=work.slug)


@login_required
def add_comment_view(request):
    if request.method == 'POST':
        work_id = request.POST.get('work_id')
        parent_id = request.POST.get('parent_id')
        content = request.POST.get('content', '').strip()

        if not content:
            messages.error(request, 'Le commentaire ne peut pas être vide.')
            if work_id:
                try:
                    work = Work.objects.get(id=work_id)
                    return redirect('catalogue:detail', slug=work.slug)
                except Work.DoesNotExist:
                    pass
            return redirect('catalogue:list')

        if work_id:
            work = get_object_or_404(Work, id=work_id, status='published')
        else:
            messages.error(request, 'Commentaire invalide.')
            return redirect('catalogue:list')

        parent = None
        if parent_id:
            try:
                parent = Comment.objects.get(id=parent_id, status='approved')
            except Comment.DoesNotExist:
                pass

        status = 'approved' if _is_trusted(request.user) else 'pending'
        comment = Comment.objects.create(
            work=work,
            parent=parent,
            author=request.user,
            content=content,
            status=status,
        )

        if status == 'approved':
            messages.success(request, 'Votre commentaire a été publié directement.')
        else:
            messages.info(request, 'Votre commentaire a été soumis et est en attente de modération.')
        return redirect('catalogue:detail', slug=work.slug)

    return redirect('catalogue:list')


@login_required
def edit_comment_view(request, comment_id):
    comment = get_object_or_404(Comment, id=comment_id, author=request.user)
    if request.method == 'POST':
        content = request.POST.get('content', '').strip()
        rating = request.POST.get('rating', '').strip()
        if not content:
            messages.error(request, 'Le commentaire ne peut pas être vide.')
            return redirect(request.META.get('HTTP_REFERER', 'catalogue:list'))
        comment.content = content
        if rating and comment.is_review:
            try:
                comment.rating = int(rating)
            except ValueError:
                pass
        comment.save()
        messages.success(request, 'Commentaire modifié avec succès.')
    return redirect(request.META.get('HTTP_REFERER', 'catalogue:list'))


@login_required
def delete_comment_view(request, comment_id):
    comment = get_object_or_404(Comment, id=comment_id, author=request.user)
    if request.method == 'POST':
        work = comment.work
        comment.delete()
        messages.success(request, 'Commentaire supprimé avec succès.')
        return redirect('catalogue:detail', slug=work.slug)
    return redirect('catalogue:list')


@login_required
def report_comment_view(request, comment_id):
    comment = get_object_or_404(Comment, id=comment_id, status='approved')
    if request.method == 'POST':
        reason = request.POST.get('reason', 'other')
        detail = request.POST.get('detail', '')
        if not Report.objects.filter(comment=comment, reporter=request.user).exists():
            report = Report.objects.create(
                comment=comment,
                reporter=request.user,
                reason=reason,
                detail=detail,
            )
            log_audit(request.user, 'report_create', target_type='Comment', target_id=comment.id, description=f"Signalement {reason} sur commentaire #{comment.id}", request=request)
            report_count = Report.objects.filter(comment=comment).count()
            if report_count >= 3:
                comment.status = 'rejected'
                comment.save(update_fields=['status'])
                log_audit(request.user, 'comment_reject', target_type='Comment', target_id=comment.id, description='Masquage auto après 3 signalements', request=request)
                messages.warning(request, 'Ce commentaire a été masqué automatiquement après 3 signalements.')
            else:
                messages.success(request, 'Signalement envoyé. Merci pour votre vigilance.')
        else:
            messages.info(request, 'Vous avez déjà signalé ce commentaire.')
    return redirect(request.META.get('HTTP_REFERER', 'catalogue:list'))


@login_required
def flag_spoiler_view(request, slug):
    work = get_object_or_404(Work, slug=slug, status='published')
    if request.method == 'POST':
        reason = request.POST.get('reason', '')
        if not WorkSpoiler.objects.filter(work=work, reporter=request.user).exists():
            WorkSpoiler.objects.create(
                work=work,
                reporter=request.user,
                reason=reason,
            )
            messages.success(request, 'Spoiler signalé. Notre équipe va vérifier.')
        else:
            messages.info(request, 'Vous avez déjà signalé ce contenu.')
    return redirect('catalogue:detail', slug=slug)


@login_required
def work_versions_view(request, slug):
    work = get_object_or_404(Work, slug=slug)
    versions = work.versions.all() if hasattr(work, 'versions') else []
    return render(request, 'catalogue/work_versions.html', {
        'work': work,
        'versions': versions,
        'stats': build_sidebar_stats(request.user),
    })


@login_required
def download_work(request, slug):
    work = get_object_or_404(Work, slug=slug)
    if not work.file or not work.file.storage.exists(work.file.name):
        raise Http404("Fichier non trouvé")
    work.downloads_count = (work.downloads_count or 0) + 1
    work.save(update_fields=['downloads_count'])
    response = FileResponse(work.file.open('rb'), as_attachment=True)
    original_name = work.file.name.split('/')[-1]
    response['Content-Disposition'] = f'attachment; filename="{original_name}"'
    return response


def api_works_list(request):
    """API endpoint to list all published works."""
    if request.method != 'GET':
        return JsonResponse({'error': 'Méthode non autorisée'}, status=405)

    api_key = request.META.get('HTTP_X_API_KEY')
    if not api_key:
        return JsonResponse({'error': 'Clé API requise'}, status=401)

    try:
        key_obj = APIKey.objects.select_related('user').get(key=api_key, is_active=True)
        key_obj.last_used_at = timezone.now()
        key_obj.requests_count += 1
        key_obj.save(update_fields=['last_used_at', 'requests_count'])
    except APIKey.DoesNotExist:
        return JsonResponse({'error': 'Clé API invalide'}, status=403)

    if not key_obj.can_read:
        return JsonResponse({
            'error': 'Permission refusée. Cette clé API ne peut pas lire les œuvres.',
            'permission_required': 'read',
            'permissions_granted': key_obj.permissions_list,
        }, status=403)

    works = Work.objects.filter(status='published').select_related('author', 'category').order_by('-created_at')[:50]
    data = [{
        'id': w.id,
        'title': w.title,
        'slug': w.slug,
        'abstract': w.abstract[:200] if w.abstract else '',
        'author': w.author.get_full_name() or w.author.username,
        'category': w.category.name if w.category else '',
        'work_type': w.get_work_type_display(),
        'language': w.language,
        'views_count': w.views_count,
        'downloads_count': w.downloads_count,
        'created_at': w.created_at.isoformat(),
    } for w in works]

    return JsonResponse({'works': data, 'count': len(data)})


def api_my_permissions(request):
    """Retourne les permissions de la clé utilisée."""
    api_key = request.META.get('HTTP_X_API_KEY')
    if not api_key:
        return JsonResponse({'error': 'Clé API requise'}, status=401)

    try:
        key_obj = APIKey.objects.select_related('user').get(key=api_key, is_active=True)
        key_obj.last_used_at = timezone.now()
        key_obj.save(update_fields=['last_used_at'])
    except APIKey.DoesNotExist:
        return JsonResponse({'error': 'Clé API invalide'}, status=403)

    return JsonResponse({
        'key_name': key_obj.name,
        'user': key_obj.user.username,
        'permissions': {
            'read': key_obj.can_read,
            'write': key_obj.can_write,
            'delete': key_obj.can_delete,
            'manage_users': key_obj.can_manage_users,
            'manage_works': key_obj.can_manage_works,
            'manage_reviews': key_obj.can_manage_reviews,
        },
        'rate_limit': {
            'limit': key_obj.rate_limit,
            'used': key_obj.requests_count,
            'remaining': key_obj.rate_limit_remaining,
        },
        'is_active': key_obj.is_active,
        'is_expired': key_obj.is_expired,
        'is_rate_limited': key_obj.is_rate_limited,
        'is_valid': key_obj.is_valid,
        'expires_at': key_obj.expires_at.isoformat() if key_obj.expires_at else None,
        'last_used': key_obj.last_used_at.isoformat() if key_obj.last_used_at else None,
    })


def autocomplete_suggestions(request):
    q = request.GET.get('q', '').strip()
    if len(q) < 3:
        return JsonResponse({'suggestions': []})
    works = Work.objects.filter(
        status='published'
    ).filter(
        Q(title__istartswith=q) | Q(title__icontains=q)
    ).select_related('author', 'category')[:8]
    data = [
        {
            'title': w.title,
            'slug': w.slug,
            'author': w.author.get_full_name() or w.author.username,
            'category': w.category.name if w.category else '',
        }
        for w in works
    ]
    return JsonResponse({'suggestions': data})