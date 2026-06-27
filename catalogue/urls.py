# catalogue/urls.py
from django.urls import path, re_path
from . import views

app_name = 'catalogue'

urlpatterns = [
    # ============================================================
    # CATALOGUE PRINCIPAL
    # ============================================================
    path('', views.catalogue_view, name='list'),
    path('rechercher/', views.search_view, name='recherche'),
    
    # ============================================================
    # DOMAINES
    # ============================================================
    path('domaines/', views.domain_list_view, name='domain_list'),
    re_path(r'^domaines/(?P<slug>[-\w]+)/$', views.domain_detail_view, name='domain_detail'),
    
    # ============================================================
    # MES ARTICLES (utilisateur connecté)
    # ============================================================
    path('mes-articles/', views.my_articles_view, name='my_articles'),
    path('mes-articles/<slug:slug>/modifier/', views.edit_work_view, name='edit_work'),
    path('mes-articles/<slug:slug>/supprimer/', views.delete_work_view, name='delete_work'),
    
    # ============================================================
    # SOUMISSION
    # ============================================================
    path('soumettre/', views.submit_article_view, name='submit'),
    
    # ============================================================
    # RÉVISION (attribution, décision)
    # ============================================================
    re_path(r'^(?P<slug>[-\w]+)/assigner/$', views.assign_reviewer_view, name='assign_reviewer'),
    re_path(r'^(?P<slug>[-\w]+)/decision/$', views.review_decision_view, name='review_decision'),
    
    # ============================================================
    # CRITIQUES ET COMMENTAIRES
    # ============================================================
    re_path(r'^(?P<slug>[-\w]+)/critiquer/$', views.add_review_view, name='add_review'),
    path('commenter/', views.add_comment_view, name='add_comment'),
    path('comment/<int:comment_id>/modifier/', views.edit_comment_view, name='edit_comment'),
    path('comment/<int:comment_id>/supprimer/', views.delete_comment_view, name='delete_comment'),
    path('comment/<int:comment_id>/signaler/', views.report_comment_view, name='report_comment'),
    
    # ============================================================
    # SPOILER ET VERSIONS
    # ============================================================
    re_path(r'^(?P<slug>[-\w]+)/spoiler/$', views.flag_spoiler_view, name='flag_spoiler'),
    re_path(r'^(?P<slug>[-\w]+)/versions/$', views.work_versions_view, name='work_versions'),
    
    # ============================================================
    # DÉTAIL D'UNE ŒUVRE (doit être en dernier)
    # ============================================================
    re_path(r'^(?P<slug>[-\w]+)/$', views.work_detail_view, name='detail'),
]