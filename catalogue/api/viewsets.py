from rest_framework import viewsets, status, filters
from rest_framework.decorators import action, api_view, permission_classes
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticatedOrReadOnly, AllowAny
from rest_framework.views import APIView
from django.db.models import Q, Count
from django_filters import rest_framework as django_filters

from catalogue.models import Work, Category, WorkView, WorkFollow, Comment, APIKey
from .serializers import (
    WorkSerializer, WorkCreateSerializer, CategorySerializer,
    CommentSubmitSerializer, ReviewSubmitSerializer, CommentReadSerializer,
)
from .filters import WorkFilter, CategoryFilter
from .permissions import IsContributorOrReadOnly, IsAuthorOrAdmin, APIKeyOrJWT


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.filter(is_active=True).annotate(
        works_count=Count('works', filter=Q(works__status='published'))
    ).order_by('name')
    serializer_class = CategorySerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    filter_backends = [filters.SearchFilter, django_filters.DjangoFilterBackend]
    filterset_class = CategoryFilter
    search_fields = ['name', 'description']


class WorkViewSet(viewsets.ModelViewSet):
    queryset = Work.objects.all().select_related('author', 'category')
    permission_classes = [IsContributorOrReadOnly]
    filter_backends = [
        django_filters.DjangoFilterBackend,
        filters.SearchFilter,
        filters.OrderingFilter,
    ]
    filterset_class = WorkFilter
    search_fields = ['title', 'abstract', 'content', 'tags', 'author__username', 'author__first_name', 'author__last_name']
    ordering_fields = ['created_at', 'published_at', 'views_count', 'downloads_count']
    ordering = ['-created_at']

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return WorkCreateSerializer
        return WorkSerializer

    def get_queryset(self):
        qs = super().get_queryset()
        req = self.request
        if req and req.user.is_authenticated:
            if not req.user.is_staff and getattr(req.user, 'role', '') != 'admin':
                qs = qs.filter(Q(status='published') | Q(author=req.user))
        else:
            qs = qs.filter(status='published')
        return qs

    def perform_create(self, serializer):
        serializer.save(author=self.request.user, status='pending')

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        session_key = getattr(request.session, 'session_key', '') or ''
        ip_address = request.META.get('REMOTE_ADDR')
        user = request.user if request.user.is_authenticated else None

        already_viewed = WorkView.objects.filter(
            work=instance,
            user=user,
            session_key=session_key,
        ).exists()

        if not already_viewed and (user or session_key or ip_address):
            WorkView.objects.create(
                work=instance,
                user=user,
                session_key=session_key,
                ip_address=ip_address,
            )
            instance.views_count = WorkView.objects.filter(work=instance).count()
            instance.save(update_fields=['views_count'])
        return super().retrieve(request, *args, **kwargs)

    @action(detail=True, methods=['post'], url_path='follow')
    def follow(self, request, slug=None):
        from catalogue.models import WorkFollow
        work = self.get_object()
        follow, created = WorkFollow.objects.get_or_create(user=request.user, work=work)
        if not created:
            follow.delete()
            return Response({'following': False}, status=status.HTTP_200_OK)
        return Response({'following': True}, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=['get'], url_path='followers')
    def followers(self, request, slug=None):
        work = self.get_object()
        return Response({'count': work.followers.count()})

    @action(detail=False, url_path='pending')
    def pending(self, request):
        qs = Work.objects.filter(status='pending').select_related('author', 'category').order_by('-created_at')
        page = self.paginate_queryset(qs)
        if page is not None:
            serializer = self.get_serializer(page, many=True)
            return self.get_paginated_response(serializer.data)
        serializer = self.get_serializer(qs, many=True)
        return Response(serializer.data)

    @action(detail=False, url_path='suggestions')
    def suggestions(self, request):
        q = request.query_params.get('q', '').strip()
        if len(q) < 3:
            return Response({'suggestions': []})
        qs = Work.objects.filter(
            Q(title__istartswith=q) | Q(title__icontains=q),
            status='published'
        ).values('title', 'slug', 'author__username', 'category__name')[:8]
        results = [
            {
                'title': item['title'],
                'slug': item['slug'],
                'author': item['author__username'],
                'category': item['category__name'],
            }
            for item in qs
        ]
        return Response({'suggestions': results})


class CommentSubmitView(APIView):
    """
    POST /api/comments/  — Soumission externe de commentaire.
    Authentification : JWT ou clé API avec permission 'write'.
    """
    permission_classes = [APIKeyOrJWT]

    def _get_api_key(self, request):
        raw = request.META.get('HTTP_X_API_KEY')
        if raw:
            try:
                return APIKey.objects.get(key=raw, is_active=True)
            except APIKey.DoesNotExist:
                pass
        return None

    def post(self, request, *args, **kwargs):
        key_obj = self._get_api_key(request)
        if key_obj and not key_obj.can_write:
            return Response(
                {'error': 'Permission refusée. La clé API ne dispose pas de la permission "write".'},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = CommentSubmitSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        work = Work.objects.get(slug=serializer.validated_data['work_slug'])

        # Résolution de l'auteur : utilisateur connecté ou compte générique
        author = request.user
        if not author or not author.is_authenticated:
            from django.contrib.auth import get_user_model
            User = get_user_model()
            author, _ = User.objects.get_or_create(
                username='invite_valide',
                defaults={
                    'first_name': 'Invité',
                    'last_name': 'Validé',
                    'is_active': True,
                }
            )

        comment = Comment.objects.create(
            work=work,
            author=author,
            content=serializer.validated_data['content'],
            status='pending',
        )

        if key_obj:
            key_obj.requests_count += 1
            key_obj.save(update_fields=['requests_count'])

        return Response(
            {
                'id': comment.id,
                'message': 'Commentaire soumis avec succès. En attente de modération.',
                'status': comment.status,
            },
            status=status.HTTP_201_CREATED,
        )


class ReviewSubmitView(APIView):
    """
    POST /api/reviews/  — Soumission externe de critique (note + texte).
    Authentification : JWT ou clé API avec permission 'write'.
    """
    permission_classes = [APIKeyOrJWT]

    def _get_api_key(self, request):
        raw = request.META.get('HTTP_X_API_KEY')
        if raw:
            try:
                return APIKey.objects.get(key=raw, is_active=True)
            except APIKey.DoesNotExist:
                pass
        return None

    def post(self, request, *args, **kwargs):
        key_obj = self._get_api_key(request)
        if key_obj and not key_obj.can_write:
            return Response(
                {'error': 'Permission refusée. La clé API ne dispose pas de la permission "write".'},
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = ReviewSubmitSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        work = Work.objects.get(slug=serializer.validated_data['work_slug'])

        author = request.user
        if not author or not author.is_authenticated:
            from django.contrib.auth import get_user_model
            User = get_user_model()
            author, _ = User.objects.get_or_create(
                username='invite_valide',
                defaults={'first_name': 'Invité', 'last_name': 'Validé', 'is_active': True}
            )

        comment = Comment.objects.create(
            work=work,
            author=author,
            content=serializer.validated_data['content'],
            rating=serializer.validated_data['rating'],
            status='pending',
        )

        if key_obj:
            key_obj.requests_count += 1
            key_obj.save(update_fields=['requests_count'])

        return Response(
            {
                'id': comment.id,
                'message': 'Critique soumise avec succès. En attente de modération.',
                'status': comment.status,
                'rating': comment.rating,
            },
            status=status.HTTP_201_CREATED,
        )
