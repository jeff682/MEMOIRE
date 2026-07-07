from django.urls import path
from . import views

app_name = 'blog'

urlpatterns = [
    # Pages publiques
    path('', views.blog_list_view, name='list'),
    path('<slug:slug>/', views.blog_detail_view, name='detail'),

    # Admin
    path('admin/articles/', views.admin_blog_list_view, name='admin_list'),
    path('admin/articles/creer/', views.admin_blog_create_view, name='admin_create'),
    path('admin/articles/<slug:slug>/modifier/', views.admin_blog_edit_view, name='admin_edit'),
]
