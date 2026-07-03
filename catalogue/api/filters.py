import django_filters
from django.db.models import Q
from catalogue.models import Work, Category


class WorkFilter(django_filters.FilterSet):
    discipline = django_filters.CharFilter(field_name='category__slug', lookup_expr='exact')
    year = django_filters.NumberFilter(field_name='published_at__year', lookup_expr='exact')
    year_from = django_filters.NumberFilter(field_name='published_at__year', lookup_expr='gte')
    year_to = django_filters.NumberFilter(field_name='published_at__year', lookup_expr='lte')
    author = django_filters.CharFilter(method='filter_author', label='Auteur (username, nom ou prénom)')
    status = django_filters.ChoiceFilter(choices=Work.STATUS_CHOICES)
    work_type = django_filters.ChoiceFilter(choices=Work.TYPE_CHOICES, label='Type')
    search = django_filters.CharFilter(method='filter_search', label='Recherche plein texte')
    institution = django_filters.CharFilter(field_name='institution', lookup_expr='icontains')

    class Meta:
        model = Work
        fields = ['discipline', 'year', 'year_from', 'year_to', 'author', 'status', 'work_type', 'institution']

    def filter_author(self, queryset, name, value):
        return queryset.filter(
            Q(author__username__icontains=value) |
            Q(author__first_name__icontains=value) |
            Q(author__last_name__icontains=value)
        )

    def filter_search(self, queryset, name, value):
        if len(value) >= 3:
            return queryset.filter(
                Q(title__icontains=value) |
                Q(abstract__icontains=value) |
                Q(content__icontains=value) |
                Q(tags__icontains=value) |
                Q(author__username__icontains=value)
            )
        return queryset


class CategoryFilter(django_filters.FilterSet):
    class Meta:
        model = Category
        fields = ['slug', 'is_active']
