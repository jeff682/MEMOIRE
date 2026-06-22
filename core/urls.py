from django.urls import path, include
from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from . import views
from catalogue.views import domain_list_view, domain_detail_view

app_name = 'core'

urlpatterns = [
    path('', views.home, name='home'),
    path('rechercher/', views.recherche, name='recherche'),
    path('admin/', admin.site.urls),
    path('user/', include('userprofile.urls')),
    path('catalogue/', include('catalogue.urls')),
    path('domaines/', domain_list_view, name='domain_list'),
    path('domaines/<slug:slug>/', domain_detail_view, name='domain_detail'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
