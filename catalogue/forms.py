from django.db.models.fields.files import FieldFile
from django import forms
from django.core.exceptions import ValidationError
from django.contrib.auth import get_user_model
from .models import Work, Comment, WorkAssignment, ReviewDecision, ExternalSubmission

User = get_user_model()


class ExternalSubmissionForm(forms.Form):
    title = forms.CharField(
        max_length=300,
        widget=forms.TextInput(attrs={
            'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all',
            'placeholder': 'Titre de l\'œuvre proposée',
        }),
        label='Titre de l\'œuvre',
    )
    abstract = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all',
            'rows': 4,
            'placeholder': 'Résumé de l\'œuvre...',
        }),
        label='Résumé',
        min_length=50,
    )
    category = forms.ModelChoiceField(
        queryset=None,
        widget=forms.Select(attrs={
            'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all',
        }),
        label='Domaine',
    )
    work_type = forms.ChoiceField(
        choices=Work.TYPE_CHOICES,
        widget=forms.Select(attrs={
            'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all',
        }),
        label='Type d\'œuvre',
    )
    tags = forms.CharField(
        max_length=300,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all',
            'placeholder': 'Mots-clés séparés par des virgules',
        }),
        label='Mots-clés',
    )
    language = forms.CharField(
        max_length=10,
        initial='fr',
        widget=forms.TextInput(attrs={
            'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all',
        }),
        label='Langue',
    )
    institution = forms.CharField(
        max_length=200,
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all',
            'placeholder': 'Institution (optionnelle)',
        }),
        label='Institution',
    )
    note = forms.CharField(
        widget=forms.Textarea(attrs={
            'class': 'w-full px-4 py-3 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none focus:ring-2 focus:ring-academic/30 focus:border-academic transition-all',
            'rows': 3,
            'placeholder': 'Message ou contexte pour l\'équipe de modération (optionnel)',
        }),
        required=False,
        label='Note pour l\'équipe',
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from catalogue.models import Category
        self.fields['category'].queryset = Category.objects.filter(is_active=True)


class WorkForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from catalogue.models import Category
        # Toujours recharger le queryset des catégories actives
        self.fields['category'].queryset = Category.objects.filter(is_active=True).order_by('name')
        self.fields['category'].empty_label = 'Sélectionner une catégorie'
        self.fields['content'].required = False  # géré via Quill hidden input

    class Meta:
        model = Work
        fields = ['title', 'abstract', 'content', 'category', 'work_type', 'file', 'tags', 'language', 'pages', 'institution']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Titre de votre article'}),
            'abstract': forms.Textarea(attrs={'class': 'form-input', 'rows': 4, 'placeholder': 'Résumez votre article en quelques lignes...'}),
            'content': forms.Textarea(attrs={'id': 'id_content_raw', 'class': 'form-input', 'rows': 14, 'placeholder': 'Rédigez votre article ici...', 'style': 'display:none;'}),
            'category': forms.Select(attrs={'class': 'form-input'}),
            'work_type': forms.Select(attrs={'class': 'form-input'}),
            'file': forms.FileInput(attrs={'class': 'w-full px-4 py-2 text-sm rounded-lg border border-gray-300 bg-white focus:outline-none'}),
            'tags': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Mots-clés séparés par des virgules'}),
            'language': forms.TextInput(attrs={'class': 'form-input', 'value': 'fr'}),
            'pages': forms.NumberInput(attrs={'class': 'form-input'}),
            'institution': forms.TextInput(attrs={'class': 'form-input', 'placeholder': 'Ex : Université Cheikh Anta Diop'}),
        }

    def clean_content(self):
        content = self.cleaned_data.get('content', '')
        import re
        content = re.sub(r'<span class="ql-cursor">.*?</span>', '', content, flags=re.DOTALL)
        content = re.sub(r'<environment_details>.*?</environment_details>', '', content, flags=re.DOTALL)
        return content

    def clean_abstract(self):
        abstract = self.cleaned_data.get('abstract', '')
        import re
        abstract = re.sub(r'<span class="ql-cursor">.*?</span>', '', abstract, flags=re.DOTALL)
        abstract = re.sub(r'<environment_details>.*?</environment_details>', '', abstract, flags=re.DOTALL)
        return abstract

    def clean_file(self):
        file = self.cleaned_data.get('file')
        if not file:
            return file
        if isinstance(file, FieldFile):
            return file
        if file.content_type != 'application/pdf':
            raise ValidationError('Seuls les fichiers PDF sont autorisés.')
        max_bytes = 50 * 1024 * 1024
        if file.size > max_bytes:
            raise ValidationError('La taille du fichier ne doit pas dépasser 50 Mo.')
        try:
            import clamd
            cd = clamd.ClamdUnixSocket()
            if cd.ping():
                result = cd.instream(file)
                if result and result.get('stream') and result.get('stream')[0] == 'FOUND':
                    raise ValidationError('Le fichier a été rejeté car il contient un virus potentiel.')
            else:
                raise Exception('ClamAV indisponible')
        except ImportError:
            pass
        except Exception:
            pass
        return file


class CommentForm(forms.ModelForm):
    rating = forms.TypedChoiceField(
        choices=[(i, f"{i} ⭐") for i in range(1, 6)],
        coerce=int,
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
