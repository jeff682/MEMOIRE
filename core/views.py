# core/views.py
from django.shortcuts import render
from catalogue.models import Work, Category


def home(request):
    """Page d'accueil"""
    works = Work.objects.filter(status='published')[:4]
    categories = Category.objects.all()[:6]
    
    #  CORRECTION : préfixe core/
    return render(request, 'core/home.html', {
        'works': works,
        'categories': categories,
    })


def recherche(request):
    """Page de recherche (état initial)"""
    categories = Category.objects.filter(is_active=True)
    
    #  CORRECTION : préfixe core/
    return render(request, 'core/recherche.html', {
        'categories': categories,
    })