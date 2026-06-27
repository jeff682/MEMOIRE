# core/urls.py
from django.urls import path, include
from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from . import views

app_name = 'core'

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
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)