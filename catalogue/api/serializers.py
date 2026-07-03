from rest_framework import serializers
from catalogue.models import Work, Category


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
