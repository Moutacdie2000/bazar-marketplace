"""
Modèles de l'application `accounts`.

Bazar utilise un modèle utilisateur personnalisé authentifié par e-mail
(et non par nom d'utilisateur). Chaque utilisateur possède un rôle
(client, prestataire, ou les deux) et un profil enrichi.
"""

from django.contrib.auth.models import (
    AbstractBaseUser,
    BaseUserManager,
    PermissionsMixin,
)
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _


class UserManager(BaseUserManager):
    """Gestionnaire d'utilisateurs s'appuyant sur l'e-mail comme identifiant."""

    use_in_migrations = True

    def _create_user(self, email: str, password: str | None, **extra):
        if not email:
            raise ValueError(_("L'adresse e-mail est obligatoire."))
        email = self.normalize_email(email)
        user = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email: str, password: str | None = None, **extra):
        """Crée un utilisateur standard."""
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email: str, password: str | None = None, **extra):
        """Crée un super-utilisateur (accès admin complet)."""
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        if extra.get("is_staff") is not True:
            raise ValueError(_("Un super-utilisateur doit avoir is_staff=True."))
        if extra.get("is_superuser") is not True:
            raise ValueError(
                _("Un super-utilisateur doit avoir is_superuser=True.")
            )
        return self._create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    """Utilisateur de la marketplace, identifié par son e-mail."""

    class Role(models.TextChoices):
        CLIENT = "client", _("Client")
        PROVIDER = "provider", _("Prestataire")
        BOTH = "both", _("Client et prestataire")

    email = models.EmailField(_("adresse e-mail"), unique=True)
    full_name = models.CharField(_("nom complet"), max_length=150, blank=True)
    role = models.CharField(
        _("rôle"),
        max_length=10,
        choices=Role.choices,
        default=Role.CLIENT,
    )
    is_active = models.BooleanField(_("actif"), default=True)
    is_staff = models.BooleanField(_("équipe (accès admin)"), default=False)
    date_joined = models.DateTimeField(_("inscrit le"), default=timezone.now)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        verbose_name = _("utilisateur")
        verbose_name_plural = _("utilisateurs")
        ordering = ["-date_joined"]

    def __str__(self) -> str:
        return self.email

    @property
    def is_provider(self) -> bool:
        """Vrai si l'utilisateur peut proposer des services."""
        return self.role in {self.Role.PROVIDER, self.Role.BOTH}

    @property
    def is_client(self) -> bool:
        """Vrai si l'utilisateur peut passer des commandes."""
        return self.role in {self.Role.CLIENT, self.Role.BOTH}


class Profile(models.Model):
    """Profil public associé à un utilisateur (biographie, localisation…)."""

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="profile"
    )
    bio = models.TextField(_("biographie"), blank=True)
    headline = models.CharField(
        _("accroche professionnelle"), max_length=140, blank=True
    )
    location = models.CharField(_("localisation"), max_length=120, blank=True)
    hourly_rate = models.DecimalField(
        _("tarif horaire (€)"),
        max_digits=8,
        decimal_places=2,
        null=True,
        blank=True,
    )
    avatar = models.ImageField(
        _("avatar"), upload_to="avatars/", null=True, blank=True
    )
    # Identifiant de compte Stripe Connect du prestataire (vide en mode démo).
    stripe_account_id = models.CharField(
        _("compte Stripe Connect"), max_length=255, blank=True
    )

    class Meta:
        verbose_name = _("profil")
        verbose_name_plural = _("profils")

    def __str__(self) -> str:
        return f"Profil de {self.user.email}"
