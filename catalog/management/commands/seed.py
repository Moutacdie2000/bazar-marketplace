"""
Commande `python manage.py seed` : peuple la base de données de démonstration.

Idempotente : peut être relancée sans créer de doublons (utilise des
`get_or_create` sur des clés naturelles). Crée :
  - un super-utilisateur admin ;
  - des prestataires et des clients ;
  - des catégories ;
  - une dizaine de services ;
  - quelques commandes (dont des terminées), avis et conversations.

Le mot de passe de tous les comptes de démo est `settings.SEED_DEMO_PASSWORD`
(par défaut « bazar-demo-2026 »).
"""

from decimal import Decimal

from django.conf import settings
from django.contrib.postgres.search import SearchVector
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from catalog.models import Category, Service
from chat.models import Conversation, Message
from orders.models import Order
from reviews.models import Review

from accounts.models import User

# --- Données de démonstration ---
PROVIDERS = [
    ("alice@bazar.demo", "Alice Martin", "Développeuse web full-stack"),
    ("bruno@bazar.demo", "Bruno Lefèvre", "Designer UI/UX"),
    ("chloe@bazar.demo", "Chloé Nguyen", "Rédactrice & traductrice"),
    ("david@bazar.demo", "David Costa", "Expert SEO & growth"),
]

CLIENTS = [
    ("emma@bazar.demo", "Emma Dubois"),
    ("farid@bazar.demo", "Farid Benali"),
    ("greta@bazar.demo", "Greta Olsen"),
]

CATEGORIES = [
    ("Développement web", "Sites, applications et intégrations sur mesure."),
    ("Design & graphisme", "Identité visuelle, maquettes, illustrations."),
    ("Rédaction & traduction", "Contenus, articles, traductions professionnelles."),
    ("Marketing & SEO", "Référencement, publicité, stratégie de croissance."),
    ("Vidéo & audio", "Montage, motion design, voix off."),
]

# (titre, catégorie, prix, délai (j), e-mail prestataire)
SERVICES = [
    ("Création d'un site vitrine Django", "Développement web", "650.00", 10, "alice@bazar.demo"),
    ("API REST sur mesure avec DRF", "Développement web", "900.00", 14, "alice@bazar.demo"),
    ("Intégration HTML/CSS responsive", "Développement web", "300.00", 5, "alice@bazar.demo"),
    ("Logo et charte graphique", "Design & graphisme", "450.00", 7, "bruno@bazar.demo"),
    ("Maquette d'application mobile (Figma)", "Design & graphisme", "550.00", 8, "bruno@bazar.demo"),
    ("Bannières publicitaires (jeu de 5)", "Design & graphisme", "180.00", 3, "bruno@bazar.demo"),
    ("Article de blog optimisé (1000 mots)", "Rédaction & traduction", "90.00", 2, "chloe@bazar.demo"),
    ("Traduction FR-EN professionnelle", "Rédaction & traduction", "120.00", 3, "chloe@bazar.demo"),
    ("Relecture & correction (10 pages)", "Rédaction & traduction", "70.00", 2, "chloe@bazar.demo"),
    ("Audit SEO complet d'un site", "Marketing & SEO", "400.00", 6, "david@bazar.demo"),
    ("Campagne Google Ads (mise en place)", "Marketing & SEO", "350.00", 5, "david@bazar.demo"),
    ("Stratégie de contenu sur 3 mois", "Marketing & SEO", "600.00", 9, "david@bazar.demo"),
    ("Montage vidéo (jusqu'à 5 min)", "Vidéo & audio", "220.00", 4, "bruno@bazar.demo"),
]


class Command(BaseCommand):
    help = "Peuple la base avec des données de démonstration (idempotent)."

    @transaction.atomic
    def handle(self, *args, **options):
        password = settings.SEED_DEMO_PASSWORD
        self.stdout.write("Création des données de démonstration…")

        admin = self._create_superuser(password)
        providers = self._create_users(PROVIDERS, User.Role.PROVIDER, password)
        clients = self._create_users(
            [(e, n) for e, n in CLIENTS], User.Role.CLIENT, password
        )
        categories = self._create_categories()
        services = self._create_services(categories)
        self._create_orders_reviews(services, clients)
        self._create_conversations(services, clients)
        self._refresh_search_vectors()

        self.stdout.write(
            self.style.SUCCESS(
                "Données de démo prêtes.\n"
                f"  Admin       : {admin.email} / {password}\n"
                f"  Prestataires: {', '.join(e for e, *_ in PROVIDERS)}\n"
                f"  Clients     : {', '.join(e for e, *_ in CLIENTS)}\n"
                f"  Mot de passe (tous) : {password}"
            )
        )

    # ------------------------------------------------------------------ #
    def _create_superuser(self, password: str) -> User:
        admin, created = User.objects.get_or_create(
            email="admin@bazar.demo",
            defaults={
                "full_name": "Administrateur Bazar",
                "role": User.Role.BOTH,
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if created:
            admin.set_password(password)
            admin.save()
        return admin

    def _create_users(self, rows, role, password) -> dict[str, User]:
        users: dict[str, User] = {}
        for row in rows:
            email = row[0]
            full_name = row[1]
            headline = row[2] if len(row) > 2 else ""
            user, created = User.objects.get_or_create(
                email=email,
                defaults={"full_name": full_name, "role": role},
            )
            if created:
                user.set_password(password)
                user.save()
            # Le profil est créé par signal ; on l'enrichit.
            profile = user.profile
            if headline and not profile.headline:
                profile.headline = headline
                profile.location = "Paris, France"
                profile.save()
            users[email] = user
        return users

    def _create_categories(self) -> dict[str, Category]:
        categories: dict[str, Category] = {}
        for name, description in CATEGORIES:
            category, _ = Category.objects.get_or_create(
                name=name, defaults={"description": description}
            )
            categories[name] = category
        return categories

    def _create_services(self, categories) -> list[Service]:
        services: list[Service] = []
        for title, cat_name, price, days, provider_email in SERVICES:
            provider = User.objects.get(email=provider_email)
            service, _ = Service.objects.get_or_create(
                title=title,
                provider=provider,
                defaults={
                    "category": categories[cat_name],
                    "description": (
                        f"{title}. Prestation réalisée par "
                        f"{provider.full_name}. Livraison soignée, "
                        "communication réactive et révisions incluses."
                    ),
                    "price": Decimal(price),
                    "delivery_days": days,
                    "is_active": True,
                },
            )
            services.append(service)
        return services

    def _create_orders_reviews(self, services, clients) -> None:
        """Crée quelques commandes terminées + avis, et une commande payée."""
        client_list = list(clients.values())
        if not client_list:
            return

        # Commande terminée + avis (service 0, premier client).
        completed = self._ensure_order(
            buyer=client_list[0],
            service=services[0],
            status=Order.Status.COMPLETED,
            payment_status=Order.PaymentStatus.RELEASED,
            completed=True,
        )
        Review.objects.get_or_create(
            order=completed,
            defaults={
                "service": completed.service,
                "author": completed.buyer,
                "rating": 5,
                "comment": "Travail impeccable, livré en avance. Je recommande !",
            },
        )

        # Une autre commande terminée + avis (service 3, deuxième client).
        if len(client_list) > 1:
            completed2 = self._ensure_order(
                buyer=client_list[1],
                service=services[3],
                status=Order.Status.COMPLETED,
                payment_status=Order.PaymentStatus.RELEASED,
                completed=True,
            )
            Review.objects.get_or_create(
                order=completed2,
                defaults={
                    "service": completed2.service,
                    "author": completed2.buyer,
                    "rating": 4,
                    "comment": "Très bon design, quelques allers-retours mais bon résultat.",
                },
            )

        # Une commande payée (fonds entiercés), non terminée.
        self._ensure_order(
            buyer=client_list[0],
            service=services[6],
            status=Order.Status.PAID,
            payment_status=Order.PaymentStatus.HELD,
            completed=False,
        )

    def _ensure_order(
        self, *, buyer, service, status, payment_status, completed
    ) -> Order:
        fee = (service.price * Decimal("0.10")).quantize(Decimal("0.01"))
        order, created = Order.objects.get_or_create(
            buyer=buyer,
            service=service,
            provider=service.provider,
            defaults={
                "amount": service.price,
                "platform_fee": fee,
                "status": status,
                "payment_status": payment_status,
                "is_demo_payment": True,
                "payment_reference": "demo_seed",
                "paid_at": timezone.now(),
                "completed_at": timezone.now() if completed else None,
            },
        )
        return order

    def _create_conversations(self, services, clients) -> None:
        client_list = list(clients.values())
        if not client_list:
            return
        service = services[0]
        client = client_list[0]
        provider = service.provider

        # Conversation à deux participants autour d'un service.
        existing = (
            Conversation.objects.filter(participants=client)
            .filter(participants=provider)
            .filter(service=service)
            .first()
        )
        if existing is None:
            conversation = Conversation.objects.create(service=service)
            conversation.participants.add(client, provider)
            Message.objects.create(
                conversation=conversation,
                sender=client,
                content="Bonjour, votre service m'intéresse. Quel est le délai ?",
            )
            Message.objects.create(
                conversation=conversation,
                sender=provider,
                content="Bonjour ! Comptez environ 10 jours. Je reste disponible.",
            )

    def _refresh_search_vectors(self) -> None:
        """Met à jour les vecteurs de recherche (PostgreSQL uniquement)."""
        engine = settings.DATABASES["default"]["ENGINE"]
        if "postgresql" not in engine:
            return
        Service.objects.update(
            search_vector=SearchVector("title", weight="A")
            + SearchVector("description", weight="B")
        )
