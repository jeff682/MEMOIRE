from django.shortcuts import render, get_object_or_404, redirect
from django.core.paginator import Paginator, EmptyPage
from django.db.models import Count, Q
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from userprofile.decorators import contributor_required, admin_required
from .models import Work, Category, Review, Comment, WorkAssignment, ReviewDecision
from .forms import WorkForm, ReviewForm, CommentForm, WorkAssignmentForm, ReviewDecisionForm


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

    return render(request, 'catalogue.html', {
        'works': works,
        'categories': categories,
        'current_category': category_slug,
        'selected_type': selected_type,
    })


def work_detail_view(request, slug):
    work = get_object_or_404(Work, slug=slug, status='published')
    work.views_count += 1
    work.save(update_fields=['views_count'])
    reviews = work.reviews.filter(status='approved')
    comments = work.comments.filter(status='approved')
    return render(request, 'work_detail.html', {
        'work': work,
        'reviews': reviews,
        'comments': comments,
    })


def domain_list_view(request):
    domains = Category.objects.filter(is_active=True).annotate(
        works_count=Count('works', filter=Q(works__status='published'))
    ).order_by('name')

    total_works = Work.objects.filter(status='published').count()

    return render(request, 'domains.html', {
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

    return render(request, 'domain_detail.html', {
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

    return render(request, 'recherche.html', {
        'works': works,
        'categories': categories,
        'query': q,
        'selected_category': category_slug,
        'selected_type': work_type,
        'selected_status': status,
        'sort': sort,
    })


@login_required
def my_articles_view(request):
    works = request.user.works.order_by('-created_at')
    return render(request, 'my_articles.html', {'works': works})


@login_required
@contributor_required
def submit_article_view(request):
    if request.method == 'POST':
        form = WorkForm(request.POST, request.FILES)
        if form.is_valid():
            work = form.save(commit=False)
            work.author = request.user
            work.status = 'pending'
            work.save()
            messages.success(request, 'Votre article a été soumis avec succès.')
            return redirect('userprofile:dashboard')
    else:
        form = WorkForm()

    categories = Category.objects.filter(is_active=True)
    return render(request, 'submit_article.html', {'form': form, 'categories': categories})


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
    return render(request, 'assign_reviewer.html', {'form': form, 'work': work})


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
    return render(request, 'review_decision.html', {'form': form, 'assignment': assignment})