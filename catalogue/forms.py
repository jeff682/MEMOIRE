from django import forms
from .models import Work, Review, Comment


class WorkForm(forms.ModelForm):
    class Meta:
        model = Work
        fields = ['title', 'category', 'abstract', 'work_type', 'file']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all'}),
            'abstract': forms.Textarea(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all', 'rows': 4}),
            'work_type': forms.Select(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all'}),
            'category': forms.Select(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all'}),
            'file': forms.FileInput(attrs={'class': 'w-full px-4 py-2 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none'}),
        }


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ['content']
        widgets = {
            'content': forms.Textarea(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all', 'rows': 3, 'placeholder': 'Votre critique...'}),
        }


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ['content']
        widgets = {
            'content': forms.Textarea(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all', 'rows': 2, 'placeholder': 'Votre commentaire...'}),
        }