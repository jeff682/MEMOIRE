from django import forms
from .models import BlogPost


class BlogPostForm(forms.ModelForm):
    class Meta:
        model = BlogPost
        fields = [
            'title', 'post_type', 'content', 'excerpt', 'status',
            'event_date', 'event_location', 'event_program', 'external_link',
            'category', 'related_work', 'cover_image',
        ]
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic',
                'placeholder': 'Titre de l\'article',
            }),
            'post_type': forms.Select(attrs={
                'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 focus:outline-none focus:ring-2 focus:ring-academic/30',
                'onchange': 'toggleEventFields(this.value)',
            }),
            'content': forms.Textarea(attrs={
                'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 focus:outline-none focus:ring-2 focus:ring-academic/30',
                'rows': 12,
                'placeholder': 'Contenu de l\'article...',
            }),
            'excerpt': forms.Textarea(attrs={
                'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 focus:outline-none focus:ring-2 focus:ring-academic/30',
                'rows': 3,
                'placeholder': 'Bref résumé affiché dans la liste...',
            }),
            'status': forms.Select(attrs={
                'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 focus:outline-none',
            }),
            'category': forms.Select(attrs={
                'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 focus:outline-none',
            }),
            'event_date': forms.DateTimeInput(attrs={
                'type': 'datetime-local',
                'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 focus:outline-none',
            }),
            'event_location': forms.TextInput(attrs={
                'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 focus:outline-none',
                'placeholder': 'Lieu de l\'événement',
            }),
            'event_program': forms.Textarea(attrs={
                'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 focus:outline-none',
                'rows': 4,
                'placeholder': 'Programme détaillé...',
            }),
            'external_link': forms.URLInput(attrs={
                'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 focus:outline-none',
                'placeholder': 'https://...',
            }),
            'related_work': forms.Select(attrs={
                'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 focus:outline-none',
            }),
            'cover_image': forms.FileInput(attrs={
                'class': 'w-full text-sm',
                'accept': 'image/*',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from catalogue.models import Work, Category
        self.fields['category'].queryset = Category.objects.filter(is_active=True).order_by('name')
        self.fields['category'].required = False
        self.fields['related_work'].queryset = Work.objects.filter(status='published').order_by('title')
        self.fields['related_work'].required = False
        self.fields['event_date'].required = False
        self.fields['event_location'].required = False
        self.fields['event_program'].required = False
        self.fields['external_link'].required = False
        self.fields['cover_image'].required = False
        self.fields['excerpt'].required = False

    def clean(self):
        cleaned_data = super().clean()
        post_type = cleaned_data.get('post_type')
        if post_type == 'event':
            if not cleaned_data.get('event_date'):
                self.add_error('event_date', 'La date est obligatoire pour une annonce d\'événement.')
            if not cleaned_data.get('event_location'):
                self.add_error('event_location', 'Le lieu est obligatoire pour une annonce d\'événement.')
        return cleaned_data
