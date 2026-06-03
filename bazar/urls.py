"""
Routage HTTP racine du projet « Bazar ».

Expose :
  - l'admin Django (/admin/) ;
  - l'API REST versionnée (/api/) ;
  - l'authentification JWT (/api/auth/) ;
  - le schéma OpenAPI et Swagger UI (/api/schema/, /api/docs/).
"""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
)
from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    # --- Authentification JWT ---
    path(
        "api/auth/token/",
        TokenObtainPairView.as_view(),
        name="token_obtain_pair",
    ),
    path(
        "api/auth/token/refresh/",
        TokenRefreshView.as_view(),
        name="token_refresh",
    ),
    # --- API REST (routée par application) ---
    path("api/", include("accounts.urls")),
    path("api/", include("catalog.urls")),
    path("api/", include("orders.urls")),
    path("api/", include("reviews.urls")),
    path("api/", include("chat.urls")),
    path("api/", include("notifications.urls")),
    # --- Documentation OpenAPI ---
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="swagger-ui",
    ),
]

# En développement (DEBUG), Daphne ne sert pas automatiquement les fichiers
# statiques (contrairement à runserver) : on ajoute donc explicitement des
# routes servant STATIC_ROOT (peuplé par collectstatic au démarrage) et
# MEDIA_ROOT, afin que l'admin Django et les médias s'affichent correctement.
if settings.DEBUG:
    urlpatterns += static(
        settings.STATIC_URL, document_root=settings.STATIC_ROOT
    )
    urlpatterns += static(
        settings.MEDIA_URL, document_root=settings.MEDIA_ROOT
    )
