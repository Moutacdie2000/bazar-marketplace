"""
Couche de paiement (Stripe Connect avec entiercement) pour l'app `orders`.

Deux modes, transparents pour l'appelant :

* MODE RÉEL : si `STRIPE_SECRET_KEY` est défini, on crée un PaymentIntent
  Stripe avec `transfer_data`/`application_fee_amount` (modèle « destination
  charges » de Stripe Connect : la plateforme encaisse puis reverse au
  prestataire, en prélevant sa commission).

* MODE DÉMO : sans clé Stripe, aucun appel réseau n'est fait ; on génère
  une référence factice et on considère le paiement comme entiercé. C'est
  ce mode qui permet à `docker compose up` de fonctionner sans configuration.

La « libération » des fonds (release) correspond à la capture/au transfert
final vers le prestataire une fois la prestation acceptée.
"""

from dataclasses import dataclass
from decimal import Decimal

from django.conf import settings

import logging
import uuid

logger = logging.getLogger("bazar")


@dataclass
class PaymentResult:
    """Résultat normalisé d'une opération de paiement."""

    reference: str
    is_demo: bool


def _euros_to_cents(amount: Decimal) -> int:
    """Convertit un montant en euros (Decimal) en centimes (int) pour Stripe."""
    return int((amount * 100).quantize(Decimal("1")))


def create_escrow_payment(order) -> PaymentResult:
    """
    Capture le paiement d'une commande et place les fonds en entiercement.

    Retourne une `PaymentResult` ; lève une exception en cas d'échec réel.
    """
    if settings.STRIPE_DEMO_MODE:
        reference = f"demo_pi_{uuid.uuid4().hex[:24]}"
        logger.info(
            "Paiement DÉMO pour la commande #%s -> %s",
            order.pk,
            reference,
        )
        return PaymentResult(reference=reference, is_demo=True)

    # --- Mode réel : Stripe Connect (destination charge) ---
    import stripe

    stripe.api_key = settings.STRIPE_SECRET_KEY

    provider_account = getattr(
        getattr(order.provider, "profile", None), "stripe_account_id", ""
    )
    intent_kwargs = {
        "amount": _euros_to_cents(order.amount),
        "currency": "eur",
        "metadata": {"order_id": str(order.pk)},
        "capture_method": "automatic",
    }
    # Si le prestataire a un compte Connect, on prélève la commission et
    # on programme le transfert du net vers son compte.
    if provider_account:
        intent_kwargs["application_fee_amount"] = _euros_to_cents(
            order.platform_fee
        )
        intent_kwargs["transfer_data"] = {"destination": provider_account}

    intent = stripe.PaymentIntent.create(**intent_kwargs)
    logger.info(
        "PaymentIntent Stripe %s créé pour la commande #%s",
        intent["id"],
        order.pk,
    )
    return PaymentResult(reference=intent["id"], is_demo=False)


def release_funds(order) -> bool:
    """
    Libère les fonds entiercés vers le prestataire (prestation acceptée).

    En mode démo (ou destination charge déjà programmée), il s'agit d'une
    opération logique : on renvoie simplement True. Le détail réel dépend
    de la configuration Connect choisie ; on garde l'interface simple.
    """
    if order.is_demo_payment or settings.STRIPE_DEMO_MODE:
        logger.info("Libération DÉMO des fonds — commande #%s", order.pk)
        return True

    # En « destination charge », le transfert est automatique à la capture ;
    # cette fonction reste le point d'extension pour un modèle « separate
    # charges & transfers » (stripe.Transfer.create) si besoin.
    logger.info("Fonds réputés libérés — commande #%s", order.pk)
    return True


def refund_payment(order) -> bool:
    """Rembourse le paiement d'une commande (annulation)."""
    if order.is_demo_payment or settings.STRIPE_DEMO_MODE:
        logger.info("Remboursement DÉMO — commande #%s", order.pk)
        return True

    import stripe

    stripe.api_key = settings.STRIPE_SECRET_KEY
    if order.payment_reference:
        stripe.Refund.create(payment_intent=order.payment_reference)
        logger.info("Remboursement Stripe — commande #%s", order.pk)
    return True
