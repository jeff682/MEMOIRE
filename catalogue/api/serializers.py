from rest_framework import serializers
from catalogue.models import Work, Category, Comment, Comment


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'description', 'color']


class WorkSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source='author.get_full_name', read_only=True)
    author_username = serializers.CharField(source='author.username', read_only=True)
    category_name = serializers.CharField(source='category.name', read_only=True)
    is_followed = serializers.SerializerMethodField()

    class Meta:
        model = Work
        fields = [
            'id', 'title', 'slug', 'abstract', 'content', 'tags', 'language',
            'pages', 'institution', 'work_type', 'status',
            'author', 'author_name', 'author_username', 'category', 'category_name',
            'views_count', 'downloads_count',
            'created_at', 'updated_at', 'published_at',
            'is_followed',
        ]
        read_only_fields = ['id', 'slug', 'views_count', 'downloads_count', 'published_at']

    def get_is_followed(self, obj):
        request = self.context.get('request')
        if request and request.user.is_authenticated:
            return obj.followers.filter(user=request.user).exists()
        return False


class WorkCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Work
        fields = [
            'title', 'abstract', 'content', 'category', 'work_type',
            'file', 'tags', 'language', 'pages', 'institution',
        ]

    def create(self, validated_data):
        validated_data['author'] = self.context['request'].user
        validated_data['status'] = 'pending'
        return super().create(validated_data)


class CommentCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Comment
        fields = ['work', 'content', 'rating', 'parent']
        read_only_fields = ['work']

    def validate_rating(self, value):
        if value is not None and (value < 0 or value > 5):
            raise serializers.ValidationError('La note doit être comprise entre 0 et 5.')
        return value

    def validate_content(self, value):
        if not value or not value.strip():
            raise serializers.ValidationError('Le contenu ne peut pas être vide.')
        if len(value.strip()) < 10:
            raise serializers.ValidationError('Le contenu doit contenir au moins 10 caractères.')
        return value.strip()

    def create(self, validated_data):
        request = self.context.get('request')
        work = validated_data.pop('work')
        parent = validated_data.pop('parent', None)
        rating = validated_data.pop('rating', None)
        content = validated_data.get('content', '')

        comment = Comment.objects.create(
            work=work,
            author=request.user,
            parent=parent,
            content=content,
            rating=rating if rating else None,
            status='approved' if self._is_trusted(request.user) else 'pending',
        )
        return comment

    def _is_trusted(self, user):
        if not user.is_authenticated:
            return False
        if user.is_staff or getattr(user, 'role', '') in ('contributor', 'admin'):
            return True
        return user.approved_comments_count >= 5 or user.approved_reviews_count >= 3


class ReviewCreateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Comment
        fields = ['work', 'content', 'rating']
        read_only_fields = ['work']

    def validate_rating(self, value):
        if value is None:
            raise serializers.ValidationError('Une note est requise pour une critique.')
        if value < 1 or value > 5:
            raise serializers.ValidationError('La note doit être comprise entre 1 et 5.')
        return value

    def validate_content(self, value):
        if not value or not value.strip():
            raise serializers.ValidationError('Le contenu ne peut pas être vide.')
        if len(value.strip()) < 10:
            raise serializers.ValidationError('Le contenu doit contenir au moins 10 caractères.')
        return value.strip()

    def create(self, validated_data):
        request = self.context.get('request')
        work = validated_data.pop('work')
        rating = validated_data.pop('rating')
        content = validated_data.get('content', '')

        comment = Comment.objects.create(
            work=work,
            author=request.user,
            content=content,
            rating=rating,
            status='approved' if self._is_trusted(request.user) else 'pending',
        )
        return comment

    def _is_trusted(self, user):
        if not user.is_authenticated:
            return False
        if user.is_staff or getattr(user, 'role', '') in ('contributor', 'admin'):
            return True
        return user.approved_comments_count >= 5 or user.approved_reviews_count >= 3


class CommentSubmitSerializer(serializers.Serializer):
    """Serializer pour soumission externe de commentaire via API."""
    work_slug = serializers.SlugField()
    content = serializers.CharField(min_length=10, max_length=2000)
    username = serializers.CharField(max_length=150, required=False, allow_blank=True)

    def validate_work_slug(self, value):
        try:
            work = Work.objects.get(slug=value, status='published')
        except Work.DoesNotExist:
            raise serializers.ValidationError('Œuvre introuvable ou non publiée.')
        return value

    def validate_content(self, value):
        import re
        value = re.sub(r'<[^>]+>', '', value).strip()
        if len(value) < 10:
            raise serializers.ValidationError('Le contenu est trop court après nettoyage HTML.')
        return value


class ReviewSubmitSerializer(serializers.Serializer):
    """Serializer pour soumission externe de critique (note + texte) via API."""
    work_slug = serializers.SlugField()
    content = serializers.CharField(min_length=50, max_length=5000)
    rating = serializers.IntegerField(min_value=1, max_value=5)
    username = serializers.CharField(max_length=150, required=False, allow_blank=True)

    def validate_work_slug(self, value):
        try:
            Work.objects.get(slug=value, status='published')
        except Work.DoesNotExist:
            raise serializers.ValidationError('Œuvre introuvable ou non publiée.')
        return value

    def validate_content(self, value):
        import re
        value = re.sub(r'<[^>]+>', '', value).strip()
        if len(value) < 50:
            raise serializers.ValidationError('La critique doit contenir au moins 50 caractères.')
        return value


class CommentReadSerializer(serializers.ModelSerializer):
    author_username = serializers.CharField(source='author.username', read_only=True)
    work_slug = serializers.CharField(source='work.slug', read_only=True)
    work_title = serializers.CharField(source='work.title', read_only=True)

    class Meta:
        model = Comment
        fields = ['id', 'work_slug', 'work_title', 'author_username', 'content', 'rating', 'status', 'created_at']
        read_only_fields = fields
