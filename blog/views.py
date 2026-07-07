from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.paginator import Paginator, EmptyPage
from django.utils import timezone

from .models import BlogPost
from .forms import BlogPostForm
from userprofile.decorators import admin_required
from userprofile.services import build_sidebar_stats


def blog_list_view(request):
    posts = BlogPost.objects.filter(status='published')
    post_type = request.GET.get('type', '')
    if post_type in ('event', 'editorial'):
        posts = posts.filter(post_type=post_type)

    paginator = Paginator(posts, 9)
    page = request.GET.get('page', 1)
    try:
        posts_page = paginator.page(page)
    except EmptyPage:
        posts_page = paginator.page(paginator.num_pages)

    upcoming_events = BlogPost.objects.filter(
        status='published', post_type='event',
        event_date__gte=timezone.now()
    ).order_by('event_date')[:3]

    return render(request, 'blog/blog_list.html', {
        'posts': posts_page,
        'upcoming_events': upcoming_events,
        'current_type': post_type,
    })


def blog_detail_view(request, slug):
    post = get_object_or_404(BlogPost, slug=slug, status='published')
    recent_posts = BlogPost.objects.filter(status='published').exclude(pk=post.pk)[:4]
    return render(request, 'blog/blog_detail.html', {
        'post': post,
        'recent_posts': recent_posts,
    })


@login_required
@admin_required
def admin_blog_list_view(request):
    posts = BlogPost.objects.select_related('author').order_by('-created_at')
    if request.method == 'POST':
        action = request.POST.get('action')
        post_id = request.POST.get('post_id')
        post = get_object_or_404(BlogPost, id=post_id)
        if action == 'publish':
            post.status = 'published'
            post.save()
            messages.success(request, f'"{post.title}" publié.')
        elif action == 'unpublish':
            post.status = 'draft'
            post.save()
            messages.info(request, f'"{post.title}" dépublié.')
        elif action == 'delete':
            title = post.title
            post.delete()
            messages.success(request, f'"{title}" supprimé.')
        return redirect('blog:admin_list')

    paginator = Paginator(posts, 15)
    page = request.GET.get('page', 1)
    try:
        posts_page = paginator.page(page)
    except EmptyPage:
        posts_page = paginator.page(paginator.num_pages)

    return render(request, 'blog/admin_blog_list.html', {
        'posts': posts_page,
        'stats': build_sidebar_stats(request.user),
        'hide_footer': True,
    })


@login_required
@admin_required
def admin_blog_create_view(request):
    if request.method == 'POST':
        form = BlogPostForm(request.POST, request.FILES)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.save()
            messages.success(request, f'Article "{post.title}" créé.')
            return redirect('blog:admin_list')
    else:
        form = BlogPostForm()
    return render(request, 'blog/admin_blog_form.html', {
        'form': form,
        'action': 'Créer',
        'stats': build_sidebar_stats(request.user),
        'hide_footer': True,
    })


@login_required
@admin_required
def admin_blog_edit_view(request, slug):
    post = get_object_or_404(BlogPost, slug=slug)
    if request.method == 'POST':
        form = BlogPostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            form.save()
            messages.success(request, f'Article "{post.title}" modifié.')
            return redirect('blog:admin_list')
    else:
        form = BlogPostForm(instance=post)
    return render(request, 'blog/admin_blog_form.html', {
        'form': form,
        'post': post,
        'action': 'Modifier',
        'stats': build_sidebar_stats(request.user),
        'hide_footer': True,
    })
