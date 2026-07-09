# userprofile/urls.py
from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

app_name = 'userprofile'

urlpatterns = [
    # ============================================================
    # AUTHENTIFICATION
    # ============================================================
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('verify-email/<str:token>/', views.verify_email_view, name='verify_email'),
    
    # ============================================================
    # DASHBOARD UNIQUE (redirige selon le rôle)
    # ============================================================
    path('dashboard/', views.dashboard_view, name='dashboard'),
    
    # ============================================================
    # PROFIL
    # ============================================================
    path('profile/', views.profile_view, name='profile'),
    
    # ============================================================
    # MES CONTENUS
    # ============================================================
    path('mes-critiques/', views.my_reviews_view, name='my_reviews'),
    path('mes-commentaires/', views.my_comments_view, name='my_comments'),
    path('notifications/', views.notifications_view, name='notifications'),
    path('notifications/read/<int:notification_id>/', views.mark_notification_read, name='mark_notification_read'),
    
    # ============================================================
    # ADMIN - GESTION
    # ============================================================
    path('admin/users/', views.admin_users_view, name='admin_users'),
    path('admin/works/', views.admin_works_management_view, name='admin_works_management'),
    path('admin/comments/', views.admin_comments_moderation_view, name='admin_comments_moderation'),
    path('admin/reviews/', views.admin_reviews_moderation_view, name='admin_reviews_moderation'),
    path('admin/reports/', views.admin_reports_view, name='admin_reports'),
    path('admin/stats/', views.admin_stats_view, name='admin_stats'),
    path('admin/stats/export/', views.admin_stats_export, name='admin_stats_export'),
    path('admin/import-csv/', views.admin_import_csv_view, name='admin_import_csv'),
    path('admin/import-csv/template/', views.download_import_template, name='download_import_template'),
    path('admin/external-submissions/', views.admin_external_submissions_view, name='admin_external_submissions'),
    path('admin/import-logs/', views.admin_import_logs_view, name='admin_import_logs'),
    path('admin/import-logs/<int:log_id>/', views.admin_import_log_detail_view, name='admin_import_log_detail'),
    path('admin/send-notification/', views.admin_send_notification_view, name='admin_send_notification'),
    path('admin/user-search/', views.admin_user_search_ajax, name='admin_user_search'),
    path('admin/traceability/', views.admin_traceability_view, name='admin_traceability'),
    path('admin/api-keys/', views.admin_api_keys_view, name='admin_api_keys'),
    path('submit-external/', views.submit_external_work_view, name='submit_external_work'),
    
    # ============================================================
    # MOT DE PASSE
    # ============================================================
    path('password-change/', auth_views.PasswordChangeView.as_view(
        template_name='userprofile/password_change.html',
        success_url='/user/password-change/done/',
    ), name='password_change'),
    path('password-change/done/', auth_views.PasswordChangeDoneView.as_view(
        template_name='userprofile/password_change_done.html'
    ), name='password_change_done'),
    path('password-reset/', auth_views.PasswordResetView.as_view(
        template_name='userprofile/password_reset.html',
        email_template_name='userprofile/password_reset_email.html',
        subject_template_name='userprofile/password_reset_subject.txt',
        success_url='/user/password-reset/done/',
    ), name='password_reset'),
    path('password-reset/done/', auth_views.PasswordResetDoneView.as_view(
        template_name='userprofile/password_reset_done.html'
    ), name='password_reset_done'),
    path('reset/<uidb64>/<token>/', auth_views.PasswordResetConfirmView.as_view(
        template_name='userprofile/password_reset_confirm.html',
        success_url='/user/reset/done/',
    ), name='password_reset_confirm'),
    path('reset/done/', auth_views.PasswordResetCompleteView.as_view(
        template_name='userprofile/password_reset_complete.html'
    ), name='password_reset_complete'),
]