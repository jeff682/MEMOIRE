from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

app_name = 'userprofile'

urlpatterns = [
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('dashboard/', views.dashboard_view, name='dashboard'),
    path('profile/', views.profile_view, name='profile'),
    path('mes-critiques/', views.my_reviews_view, name='my_reviews'),
    path('mes-commentaires/', views.my_comments_view, name='my_comments'),
    path('notifications/', views.notifications_view, name='notifications'),
    path('password-change/', auth_views.PasswordChangeView.as_view(
        template_name='password_change.html'
    ), name='password_change'),
    path('contributor-dashboard/', views.contributor_dashboard_view, name='contributor_dashboard'),
]