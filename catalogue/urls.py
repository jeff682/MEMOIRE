from django.urls import path
from . import views

app_name = 'catalogue'

urlpatterns = [
    path('', views.catalogue_view, name='list'),
    path('domaines/', views.domain_list_view, name='domain_list'),
    path('domaines/<slug:slug>/', views.domain_detail_view, name='domain_detail'),
    path('rechercher/', views.search_view, name='recherche'),
    path('mes-articles/', views.my_articles_view, name='my_articles'),
    path('soumettre/', views.submit_article_view, name='submit'),
    path('<slug:slug>/assigner/', views.assign_reviewer_view, name='assign_reviewer'),
    path('<slug:slug>/decision/', views.review_decision_view, name='review_decision'),
    path('<slug:slug>/', views.work_detail_view, name='detail'),
]