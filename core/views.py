# core/views.py
from django.shortcuts import render
from catalogue.models import Work, Category
from userprofile.models import CustomUser


def home(request):
    """Page d'accueil"""
    works = Work.objects.filter(status='published')[:4]
    categories = Category.objects.filter(is_active=True).order_by('name')[:8]

    total_works = Work.objects.filter(status='published').count()
    total_categories = Category.objects.filter(is_active=True).count()
    total_institutions = Work.objects.values('institution').exclude(institution__isnull=True).exclude(institution='').distinct().count()
    total_contributors = CustomUser.objects.filter(role='contributor').count()

    return render(request, 'core/home.html', {
        'works': works,
        'categories': categories,
        'total_works': total_works,
        'total_categories': total_categories,
        'total_institutions': total_institutions,
        'total_contributors': total_contributors,
    })


def recherche(request):
    """Page de recherche (état initial)"""
    categories = Category.objects.filter(is_active=True)

    return render(request, 'core/recherche.html', {
        'categories': categories,
    })


def api_docs_placeholder(request):
    return render(request, 'core/api_docs_placeholder.html')


def cgu_view(request):
    return render(request, 'core/cgu.html')


def privacy_policy_view(request):
    return render(request, 'core/privacy_policy.html')


def moderation_charter_view(request):
    return render(request, 'core/moderation_charter.html')