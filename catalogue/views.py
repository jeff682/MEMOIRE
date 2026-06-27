# catalogue/views.py
from django.shortcuts import render, get_object_or_404, redirect
from django.core.paginator import Paginator, EmptyPage
from django.db.models import Count, Q, Avg
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from userprofile.decorators import contributor_required, admin_required
from .models import Work, Category, Comment, WorkAssignment, ReviewDecision, WorkSpoiler, Report
from .forms import WorkForm, CommentForm, WorkAssignmentForm, ReviewDecisionForm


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

    #  CORRECTION : préfixe catalogue/
    return render(request, 'catalogue/catalogue.html', {
        'works': works,
        'categories': categories,
        'current_category': category_slug,
        'selected_type': selected_type,
    })


def work_detail_view(request, slug):
    work = get_object_or_404(Work, slug=slug, status='published')
    work.views_count += 1
    work.save(update_fields=['views_count'])

    comments = work.comments.filter(status='approved', parent__isnull=True).order_by('-created_at')
    average_rating = comments.filter(rating__isnull=False).aggregate(Avg('rating'))['rating__avg']
    reviews_count = comments.filter(rating__isnull=False).count()
    tags_list = [t.strip() for t in work.tags.split(',') if t.strip()] if work.tags else []

    #  CORRECTION : préfixe catalogue/
    return render(request, 'catalogue/work_detail.html', {
        'work': work,
        'comments': comments,
        'average_rating': average_rating,
        'tags_list': tags_list,
        'reviews_count': reviews_count,
    })


def domain_list_view(request):
    domains = Category.objects.filter(is_active=True).annotate(
        works_count=Count('works', filter=Q(works__status='published'))
    ).order_by('name')

    total_works = Work.objects.filter(status='published').count()

    #  CORRECTION : préfixe catalogue/
    return render(request, 'catalogue/domains.html', {
        'domains': domains,
        'total_domains': domains.count(),
        'total_works': total_works,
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
    return render(request, 'catalogue/submit_article.html', {'form': form, 'categories': categories, 'editing': True})


@login_required
def delete_work_view(request, slug):
    work = get_object_or_404(Work, slug=slug, author=request.user)
    if request.method == 'POST':
        title = work.title
        work.delete()
        messages.success(request, f'Article "{title}" supprimé avec succès.')
        return redirect('catalogue:my_articles')
    #  CORRECTION : préfixe catalogue/
    return render(request, 'catalogue/confirm_delete.html', {'work': work})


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
    })


@login_required
def submit_article_view(request):
    if request.method == 'POST':
        form = WorkForm(request.POST, request.FILES)
        if form.is_valid():
            work = form.save(commit=False)
            work.author = request.user
            if not work.category_id:
                work.category = Category.objects.filter(is_active=True).first()
            work.status = 'pending'
            work.save()
            messages.success(request, 'Votre article a été soumis avec succès.')
            return redirect('userprofile:dashboard')
    else:
        initial = {}
        first_cat = Category.objects.filter(is_active=True).first()
        if first_cat:
            initial['category'] = first_cat
        form = WorkForm(initial=initial)

    categories = Category.objects.filter(is_active=True)
    #  CORRECTION : préfixe catalogue/
    return render(request, 'catalogue/submit_article.html', {'form': form, 'categories': categories})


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
            comment.status = 'approved'
            comment.save()

            if comment.rating:
                request.user.approved_reviews_count += 1
                request.user.save()
                from userprofile.services import check_and_promote_to_contributor
                check_and_promote_to_contributor(request.user)

            messages.success(request, 'Votre critique a été publiée avec succès.')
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

        comment = Comment.objects.create(
            work=work,
            parent=parent,
            author=request.user,
            content=content,
            status='approved' if request.user.approved_comments_count >= 3 else 'pending',
        )

        if not parent_id:
            request.user.approved_comments_count += 1
            request.user.save()

        messages.success(request, 'Commentaire ajouté avec succès.')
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
            Report.objects.create(
                comment=comment,
                reporter=request.user,
                reason=reason,
                detail=detail,
            )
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
    #  CORRECTION : préfixe catalogue/
    return render(request, 'catalogue/work_versions.html', {
        'work': work,
        'versions': versions,
    })