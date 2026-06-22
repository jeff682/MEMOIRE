from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.utils import timezone
from .models import CustomUser, Profile
from .constants import UserRole


class CustomUserCreationForm(UserCreationForm):
    email = forms.EmailField(required=True)
    gdpr_consent = forms.BooleanField(
        required=True,
        label="J'accepte la politique de confidentialité"
    )

    class Meta:
        model = CustomUser
        fields = ('username', 'email', 'first_name', 'last_name',
                  'password1', 'password2', 'gdpr_consent')
        widgets = {
            'username': forms.TextInput(attrs={'class': 'w-full pl-10 pr-4 py-3 text-sm rounded-lg border border-border bg-background focus:outline-none focus:ring-2 focus:ring-primary/30 focus:border-primary transition-all placeholder:text-muted-foreground'}),
        }

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        user.role = UserRole.USER
        user.gdpr_consent = self.cleaned_data['gdpr_consent']
        user.gdpr_consent_date = timezone.now()
        if commit:
            user.save()
        return user


class CustomAuthenticationForm(AuthenticationForm):
    remember_me = forms.BooleanField(required=False, label='Se souvenir de moi')
    username = forms.CharField(widget=forms.TextInput(attrs={'class': 'w-full pl-10 pr-4 py-3 text-sm rounded-lg border border-border bg-background focus:outline-none focus:ring-2 focus:ring-primary/30 focus:border-primary transition-all placeholder:text-muted-foreground'}))
    password = forms.CharField(widget=forms.PasswordInput(attrs={'class': 'w-full pl-10 pr-4 py-3 text-sm rounded-lg border border-border bg-background focus:outline-none focus:ring-2 focus:ring-primary/30 focus:border-primary transition-all placeholder:text-muted-foreground'}))


class ProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = CustomUser
        fields = ('first_name', 'last_name', 'bio', 'avatar', 'phone')
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-border bg-background'}),
            'last_name': forms.TextInput(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-border bg-background'}),
            'bio': forms.Textarea(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-border bg-background', 'rows': 3}),
            'phone': forms.TextInput(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-border bg-background'}),
        }


class ProfileForm(forms.ModelForm):
    class Meta:
        model = Profile
        fields = ('website', 'location', 'birth_date')
        widgets = {
            'website': forms.URLInput(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-border bg-background'}),
            'location': forms.TextInput(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-border bg-background'}),
            'birth_date': forms.DateInput(attrs={'class': 'w-full px-4 py-3 text-sm rounded-lg border border-border bg-background', 'type': 'date'}),
        }