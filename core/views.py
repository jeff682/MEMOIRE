from django.shortcuts import render
from catalogue.models import Work, Category


def home(request):
    works = Work.objects.filter(status='published')[:4]
    categories = Category.objects.all()[:6]
    return render(request, 'home.html', {
        'works': works,
        'categories': categories,
    })


def recherche(request):
    return render(request, 'recherche.html')
