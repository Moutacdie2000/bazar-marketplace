"""
Modèles de l'app `catalog`.

Le catalogue contient les catégories et les services (prestations)
proposés par les prestataires. La recherche plein-texte PostgreSQL
s'appuie sur un champ `SearchVectorField` indexé (GIN), tenu à jour
par les vues lors de la création/modification d'un service.

Important — portabilité des tests : `SearchVectorField` et `GinIndex` sont
spécifiques à PostgreSQL. Pour permettre une suite de tests rapide sur
SQLite (sans service externe), ces éléments ne sont définis que lorsque la
base configurée est PostgreSQL. Sur SQLite, le champ et l'index n'existent
tout simplement pas, et les vues basculent sur une recherche `icontains`
(voir `catalog/views.py`). Le comportement plein-texte est validé en
conditions réelles (docker compose / PostgreSQL).
"""

from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.db import models
from django.utils.text import slugify
from django.utils.translation import gettext_lazy as _

# Vrai si la base par défaut est PostgreSQL (détermine la disponibilité de
# la recherche plein-texte native).
IS_POSTGRES = "postgresql" in settings.DATABASES["default"]["ENGINE"]


class Category(models.Model):
    """Catégorie de services (ex. : « Développement web », « Design »)."""

    name = models.CharField(_("nom"), max_length=120, unique=True)
    slug = models.SlugField(_("slug"), max_length=140, unique=True, blank=True)
    description = models.TextField(_("description"), blank=True)

    class Meta:
        verbose_name = _("catégorie")
        verbose_name_plural = _("catégories")
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class Service(models.Model):
    """Prestation proposée par un prestataire, achetable par un client."""

    provider = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="services",
        verbose_name=_("prestataire"),
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="services",
        verbose_name=_("catégorie"),
    )
    title = models.CharField(_("titre"), max_length=200)
    slug = models.SlugField(_("slug"), max_length=220, unique=True, blank=True)
    description = models.TextField(_("description"))
    price = models.DecimalField(
        _("prix (€)"), max_digits=10, decimal_places=2
    )
    delivery_days = models.PositiveIntegerField(
        _("délai de livraison (jours)"), default=7
    )
    is_active = models.BooleanField(_("actif"), default=True)
    created_at = models.DateTimeField(_("créé le"), auto_now_add=True)
    updated_at = models.DateTimeField(_("mis à jour le"), auto_now=True)

    # Vecteur de recherche plein-texte (PostgreSQL uniquement). Rempli/mis à
    # jour par la couche de service ; indexé via un index GIN. Sur SQLite
    # (tests), le champ n'est pas défini et la recherche utilise `icontains`.
    if IS_POSTGRES:
        search_vector = SearchVectorField(null=True, editable=False)

    class Meta:
        verbose_name = _("service")
        verbose_name_plural = _("services")
        ordering = ["-created_at"]
        # L'index GIN sur le vecteur de recherche n'existe que sous PostgreSQL.
        indexes = [
            models.Index(fields=["price"], name="service_price_idx"),
        ] + (
            [GinIndex(fields=["search_vector"], name="service_search_gin")]
            if IS_POSTGRES
            else []
        )

    def __str__(self) -> str:
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.title)[:200] or "service"
            slug = base
            counter = 1
            # Garantit l'unicité du slug.
            while (
                Service.objects.filter(slug=slug)
                .exclude(pk=self.pk)
                .exists()
            ):
                counter += 1
                slug = f"{base}-{counter}"
            self.slug = slug
        super().save(*args, **kwargs)


class ServiceImage(models.Model):
    """Image illustrant un service (avec miniature générée par Celery)."""

    service = models.ForeignKey(
        Service, on_delete=models.CASCADE, related_name="images"
    )
    image = models.ImageField(_("image"), upload_to="services/")
    thumbnail = models.ImageField(
        _("miniature"), upload_to="services/thumbs/", null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = _("image de service")
        verbose_name_plural = _("images de service")
        ordering = ["created_at"]

    def __str__(self) -> str:
        return f"Image #{self.pk} de « {self.service.title} »"
