# catalogue/urls.py
from django.urls import path, re_path
from rest_framework.routers import DefaultRouter
from . import views
from .api import viewsets as api_viewsets
from .api.viewsets import CommentSubmitView, ReviewSubmitView

app_name = 'catalogue'

router = DefaultRouter()
router.register(r'api/categories', api_viewsets.CategoryViewSet, basename='api-category')
router.register(r'api/articles', api_viewsets.WorkViewSet, basename='api-article')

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
    path('domaines/<slug:slug>/', views.domain_detail_view, name='domain_detail'),
    path('domaines/<str:slug>/', views.domain_detail_view, name='domain_detail_unicode'),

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
    # API ENDPOINTS
    # ============================================================
    path('api/my-permissions/', views.api_my_permissions, name='api_my_permissions'),
    path('api/works/', views.api_works_list, name='api_works'),
    path('api/suggestions/', views.autocomplete_suggestions, name='api_suggestions'),
    path('api/comments/', CommentSubmitView.as_view(), name='api_comments'),
    path('api/reviews/', ReviewSubmitView.as_view(), name='api_reviews'),

    # ============================================================
    # RÉVISION (attribution, décision)
    # ============================================================
    path('<slug:slug>/assigner/', views.assign_reviewer_view, name='assign_reviewer'),
    path('<slug:slug>/decision/', views.review_decision_view, name='review_decision'),

    # ============================================================
    # CRITIQUES ET COMMENTAIRES
    # ============================================================
    path('<slug:slug>/critiquer/', views.add_review_view, name='add_review'),
    path('commenter/', views.add_comment_view, name='add_comment'),
    path('comment/<int:comment_id>/modifier/', views.edit_comment_view, name='edit_comment'),
    path('comment/<int:comment_id>/supprimer/', views.delete_comment_view, name='delete_comment'),
    path('comment/<int:comment_id>/signaler/', views.report_comment_view, name='report_comment'),

    # ============================================================
    # SPOILER ET VERSIONS
    # ============================================================
    path('<slug:slug>/spoiler/', views.flag_spoiler_view, name='flag_spoiler'),
    path('<slug:slug>/versions/', views.work_versions_view, name='work_versions'),
    path('<slug:slug>/telecharger/', views.download_work, name='download_work'),

    # ============================================================
    # DÉTAIL D'UNE ŒUVRE (doit être en dernier)
    # ============================================================
    path('<slug:slug>/', views.work_detail_view, name='detail'),
]

urlpatterns += router.urls
