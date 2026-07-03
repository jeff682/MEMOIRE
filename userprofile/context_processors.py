from catalogue.models import Comment


def recent_comments(request):
    if request.user.is_authenticated and request.user.is_staff:
        qs = Comment.objects.select_related('author', 'work', 'work__category').order_by('-created_at')[:15]
        return {'recent_comments': qs}
    return {'recent_comments': Comment.objects.none()}
