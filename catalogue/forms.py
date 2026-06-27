from django import forms
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from .models import Work, Comment, WorkAssignment, ReviewDecision

User = get_user_model()


class WorkForm(forms.ModelForm):
    class Meta:
        model = Work
        fields = ['title', 'abstract', 'content', 'category', 'work_type', 'file', 'tags', 'language', 'pages', 'institution']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all'}),
            'abstract': forms.Textarea(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all', 'rows': 4}),
            'content': forms.Textarea(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all', 'rows': 14, 'placeholder': 'Rédigez votre article ici...'}),
            'category': forms.HiddenInput(),
            'work_type': forms.Select(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all'}),
            'file': forms.FileInput(attrs={'class': 'w-full px-4 py-2 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none'}),
            'tags': forms.TextInput(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all', 'placeholder': 'Mots-clés séparés par des virgules'}),
            'language': forms.TextInput(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all'}),
            'pages': forms.NumberInput(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all'}),
            'institution': forms.TextInput(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all'}),
        }

    def clean_file(self):
        file = self.cleaned_data.get('file')
        if not file:
            return file
        if file.content_type != 'application/pdf':
            raise ValidationError('Seuls les fichiers PDF sont autorisés.')
        max_bytes = 50 * 1024 * 1024
        if file.size > max_bytes:
            raise ValidationError('La taille du fichier ne doit pas dépasser 50 Mo.')
        return file


class CommentForm(forms.ModelForm):
    rating = forms.ChoiceField(
        choices=[(i, f"{i} ⭐") for i in range(1, 6)],
        widget=forms.RadioSelect(attrs={'class': 'flex gap-2'}),
        required=False,
        label='Note (optionnelle pour une critique)'
    )
    content = forms.CharField(
        widget=forms.Textarea(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all', 'rows': 3, 'placeholder': 'Votre commentaire...'}),
        label='Commentaire',
        min_length=10,
    )
    class Meta:
        model = Comment
        fields = ['rating', 'content']


class WorkAssignmentForm(forms.ModelForm):
    class Meta:
        model = WorkAssignment
        fields = ['work', 'reviewer', 'deadline', 'notes']
        widgets = {
            'deadline': forms.DateTimeInput(attrs={'type': 'datetime-local'}),
            'notes': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['work'].queryset = Work.objects.filter(status='pending')
        self.fields['reviewer'].queryset = User.objects.filter(role='contributor')


class ReviewDecisionForm(forms.ModelForm):
    class Meta:
        model = ReviewDecision
        fields = ['decision', 'comments']
        widgets = {
            'comments': forms.Textarea(attrs={'rows': 4}),
        }
