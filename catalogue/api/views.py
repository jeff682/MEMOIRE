from rest_framework import status, permissions
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from django.shortcuts import get_object_or_404

from catalogue.models import Work, Comment, APIKey
from .serializers import CommentCreateSerializer, ReviewCreateSerializer
from .permissions import APIKeyOrJWT


@api_view(['POST'])
@permission_classes([APIKeyOrJWT])
def api_create_comment(request):
    work_slug = request.data.get('work_slug') or request.data.get('work')
    if isinstance(request.auth, APIKey) and not request.auth.can_write:
        return Response({'error': 'Clé API sans droit d\'écriture.'}, status=status.HTTP_403_FORBIDDEN)
    if not work_slug:
        return Response({'error': 'work_slug requis.'}, status=status.HTTP_400_BAD_REQUEST)
    work = get_object_or_404(Work, slug=work_slug, status='published')
    parent_id = request.data.get('parent_id')
    parent = None
    if parent_id:
        parent = get_object_or_404(Comment, id=parent_id, status='approved')
    serializer = CommentCreateSerializer(data={
        'work': work.id,
        'content': request.data.get('content', ''),
        'rating': request.data.get('rating'),
        'parent': parent.id if parent else None,
    }, context={'request': request})
    if serializer.is_valid():
        comment = serializer.save()
        return Response({
            'id': comment.id,
            'content': comment.content,
            'rating': comment.rating,
            'parent': comment.parent_id,
            'status': comment.status,
            'created_at': comment.created_at.isoformat(),
        }, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([APIKeyOrJWT])
def api_create_review(request):
    work_slug = request.data.get('work_slug') or request.data.get('work')
    if isinstance(request.auth, APIKey) and not request.auth.can_write:
        return Response({'error': 'Clé API sans droit d\'écriture.'}, status=status.HTTP_403_FORBIDDEN)
    if not work_slug:
        return Response({'error': 'work_slug requis.'}, status=status.HTTP_400_BAD_REQUEST)
    work = get_object_or_404(Work, slug=work_slug, status='published')
    serializer = ReviewCreateSerializer(data={
        'work': work.id,
        'content': request.data.get('content', ''),
        'rating': request.data.get('rating'),
    }, context={'request': request})
    if serializer.is_valid():
        review = serializer.save()
        return Response({
            'id': review.id,
            'content': review.content,
            'rating': review.rating,
            'status': review.status,
            'created_at': review.created_at.isoformat(),
        }, status=status.HTTP_201_CREATED)
    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
