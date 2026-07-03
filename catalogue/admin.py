from django.contrib import admin
from django.db.models import Count, Q
from django.utils import timezone
from .models import Category, Work, Comment, WorkAssignment, ReviewDecision, WorkVersion, APIKey


@admin.register(APIKey)
class APIKeyAdmin(admin.ModelAdmin):
    list_display = ['name', 'user', 'can_read', 'can_write', 'can_delete', 'can_manage_users', 'can_manage_works', 'can_manage_reviews', 'is_active', 'rate_limit', 'requests_count', 'created_at']
    list_filter = ['can_read', 'can_write', 'can_delete', 'can_manage_users', 'can_manage_works', 'can_manage_reviews', 'is_active']
    search_fields = ['name', 'user__username', 'key']
    fieldsets = (
        ('Général', {
            'fields': ('user', 'name', 'key', 'is_active', 'expires_at')
        }),
        ('Limites', {
            'fields': ('rate_limit', 'requests_count')
        }),
        ('Permissions', {
            'fields': (
                'can_read',
                'can_write',
                'can_delete',
                'can_manage_users',
                'can_manage_works',
                'can_manage_reviews',
            )
        }),
    )
    readonly_fields = ['key', 'requests_count']


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'is_active', 'works_count', 'created_at')
    list_filter = ('is_active',)
    search_fields = ('name', 'description')
    prepopulated_fields = {'slug': ('name',)}
    fields = ('name', 'slug', 'description', 'icon', 'color', 'is_active')

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.annotate(
            _works_count=Count('works', filter=Q(works__status='published'))
        )

    def works_count(self, obj):
        return obj._works_count
    works_count.short_description = "Nb. œuvres"


@admin.register(Work)
class WorkAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'category', 'work_type', 'status', 'created_at')
    list_filter = ('status', 'work_type', 'category', 'created_at')
    search_fields = ('title', 'abstract', 'author__username')
    prepopulated_fields = {'slug': ('title',)}
    date_hierarchy = 'created_at'
    actions = ['publish_works', 'reject_works']

    def publish_works(self, request, queryset):
        queryset.update(status='published', published_at=timezone.now())
    publish_works.short_description = "Publier les œuvres sélectionnées"

    def reject_works(self, request, queryset):
        queryset.update(status='rejected')
    reject_works.short_description = "Rejeter les œuvres sélectionnées"


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('work', 'author', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    search_fields = ('content', 'work__title', 'author__username')
    actions = ['approve_comments', 'reject_comments']

    def approve_comments(self, request, queryset):
        queryset.update(status='approved')
    approve_comments.short_description = "Approuver les commentaires"

    def reject_comments(self, request, queryset):
        queryset.update(status='rejected')
    reject_comments.short_description = "Rejeter les commentaires"


@admin.register(WorkAssignment)
class WorkAssignmentAdmin(admin.ModelAdmin):
    list_display = ('work', 'reviewer', 'assigned_at', 'deadline', 'status')
    list_filter = ('status', 'assigned_at', 'deadline')
    search_fields = ('work__title', 'reviewer__username')
    actions = ['mark_in_progress', 'mark_completed']

    def mark_in_progress(self, request, queryset):
        queryset.update(status='in_progress')
    mark_in_progress.short_description = "Marquer en cours"

    def mark_completed(self, request, queryset):
        queryset.update(status='completed')
    mark_completed.short_description = "Marquer terminé"


@admin.register(ReviewDecision)
class ReviewDecisionAdmin(admin.ModelAdmin):
    list_display = ('assignment', 'decision', 'created_at')
    list_filter = ('decision', 'created_at')
    search_fields = ('assignment__work__title', 'comments')


@admin.register(WorkVersion)
class WorkVersionAdmin(admin.ModelAdmin):
    list_display = ('work', 'created_at', 'note')
    list_filter = ('created_at',)
    search_fields = ('work__title', 'note')
