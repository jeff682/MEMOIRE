from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from .models import CustomUser, Profile
from .constants import UserRole


@admin.register(CustomUser)
class CustomUserAdmin(UserAdmin):
    list_display = ('username', 'email', 'role', 'approved_comments_count',
                    'approved_reviews_count', 'is_staff', 'gdpr_consent')
    list_filter = ('role', 'is_staff', 'is_active', 'gdpr_consent')
    search_fields = ('username', 'email', 'first_name', 'last_name')

    fieldsets = UserAdmin.fieldsets + (
        ('Profil', {'fields': ('role', 'bio', 'avatar', 'phone')}),
        ('Statistiques', {'fields': ('approved_comments_count', 'approved_reviews_count')}),
        ('RGPD', {'fields': ('gdpr_consent', 'gdpr_consent_date', 'account_deletion_requested')}),
    )

    add_fieldsets = UserAdmin.add_fieldsets + (
        ('RGPD', {'fields': ('gdpr_consent',)}),
    )

    actions = ['promote_to_contributor', 'request_account_deletion']

    @admin.action(description='Promouvoir en contributeur')
    def promote_to_contributor(self, request, queryset):
        for user in queryset:
            if user.role != UserRole.CONTRIBUTOR:
                user.role = UserRole.CONTRIBUTOR
                user.save(update_fields=['role'])

    @admin.action(description='Demander la suppression du compte')
    def request_account_deletion(self, request, queryset):
        queryset.update(account_deletion_requested=True)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'location', 'created_at')
    search_fields = ('user__username', 'location')