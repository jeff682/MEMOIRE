# core/urls.py
from django.urls import path, include
from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from . import views
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenVerifyView,
)

# Pas de app_name ici — ROOT_URLCONF ne supporte pas les namespaces

urlpatterns = [
    # ============================================================
    # PAGES PUBLIQUES
    # ============================================================
    path('', views.home, name='home'),
    path('rechercher/', views.recherche, name='recherche'),
    
    # ============================================================
    # ADMIN DJANGO
    # ============================================================
    path('admin/', admin.site.urls),
    
    # ============================================================
    # USERPROFILE (TOUTES LES URLs)
    # ============================================================
    path('user/', include('userprofile.urls')),
    
    # ============================================================
    # CATALOGUE
    # ============================================================
    path('catalogue/', include('catalogue.urls')),

    # ============================================================
    # BLOG (annonces événements + expressions libres)
    # ============================================================
    path('blog/', include('blog.urls')),
    
    # ============================================================
    # API JWT
    # ============================================================
    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
    path('api/token/verify/', TokenVerifyView.as_view(), name='token_verify'),
    
    # ============================================================
    # API DOCUMENTATION
    # ============================================================
    path('api/docs/', views.api_docs_placeholder, name='api_docs'),
    path('cgu/', views.cgu_view, name='cgu'),
    path('confidentialite/', views.privacy_policy_view, name='privacy_policy'),
    path('charte-moderation/', views.moderation_charter_view, name='moderation_charter'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)