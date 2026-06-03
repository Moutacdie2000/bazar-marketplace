"""Limitation de débit dédiée à la création de commandes.

On définit un throttle explicite plutôt que de s'appuyer sur les classes de
throttle globales de DRF : la vue l'applique directement, ce qui rend le
comportement déterministe et indépendant de `DEFAULT_THROTTLE_CLASSES`
(notamment en tests, où les throttles globaux sont désactivés).
"""

from rest_framework.throttling import SimpleRateThrottle


class OrderCreateRateThrottle(SimpleRateThrottle):
    """Limite la création de commandes, par utilisateur authentifié.

    Le taux est porté par un attribut de classe (et non par
    `DEFAULT_THROTTLE_RATES`), afin d'être surchargé de façon fiable dans les
    tests (`monkeypatch`). Les requêtes anonymes ne sont pas concernées
    (elles ne peuvent de toute façon pas créer de commande).
    """

    scope = "order_create"
    rate = "30/min"  # limite de production

    def get_cache_key(self, request, view):
        user = getattr(request, "user", None)
        if not user or not user.is_authenticated:
            return None
        return self.cache_format % {"scope": self.scope, "ident": user.pk}
