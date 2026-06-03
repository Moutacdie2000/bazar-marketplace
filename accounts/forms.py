"""
Formulaires d'administration pour le modèle utilisateur personnalisé.

`UserAdmin` (django.contrib.auth) s'appuie par défaut sur des formulaires
référençant le champ `username`. Notre utilisateur étant identifié par
`email`, on fournit des formulaires adaptés.
"""

from django import forms
from django.contrib.auth.forms import ReadOnlyPasswordHashField

from .models import User


class UserCreationForm(forms.ModelForm):
    """Création d'un utilisateur dans l'admin (avec confirmation du mot de passe)."""

    password1 = forms.CharField(
        label="Mot de passe", widget=forms.PasswordInput
    )
    password2 = forms.CharField(
        label="Confirmation du mot de passe", widget=forms.PasswordInput
    )

    class Meta:
        model = User
        fields = ["email", "full_name", "role"]

    def clean_password2(self) -> str:
        p1 = self.cleaned_data.get("password1")
        p2 = self.cleaned_data.get("password2")
        if p1 and p2 and p1 != p2:
            raise forms.ValidationError("Les mots de passe ne correspondent pas.")
        return p2

    def save(self, commit: bool = True) -> User:
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


class UserChangeForm(forms.ModelForm):
    """Modification d'un utilisateur (le mot de passe est en lecture seule)."""

    password = ReadOnlyPasswordHashField(
        label="Mot de passe",
        help_text=(
            "Les mots de passe ne sont pas stockés en clair ; utilisez le "
            "formulaire dédié pour le modifier."
        ),
    )

    class Meta:
        model = User
        fields = [
            "email",
            "password",
            "full_name",
            "role",
            "is_active",
            "is_staff",
            "is_superuser",
            "groups",
            "user_permissions",
        ]
