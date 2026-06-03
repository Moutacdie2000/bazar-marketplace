# Bazar — Marketplace de services (Django)

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.1-092E20?logo=django&logoColor=white)
![DRF](https://img.shields.io/badge/DRF-3.15-A30000)
![Celery](https://img.shields.io/badge/Celery-5.4-37814A?logo=celery&logoColor=white)
![Channels](https://img.shields.io/badge/Channels-4.2-092E20)
![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)
![Licence](https://img.shields.io/badge/Licence-MIT-green)

**Bazar** est une marketplace de services en ligne (type freelance) : des
**prestataires** publient des prestations, des **clients** les commandent et
les paient (entiercement façon Stripe Connect, avec un **mode démo** sans
clé), échangent par **messagerie temps réel**, puis laissent un **avis**.

Ce dépôt est une **pièce de portfolio « production »** qui met en œuvre, de
bout en bout, l'écosystème Django moderne : **API REST (DRF)**, **ORM &
admin**, **tâches asynchrones (Celery + Redis)**, **WebSockets temps réel
(Channels)**, **recherche plein-texte PostgreSQL**, **cache**, **auth JWT**,
**rate-limiting**, **documentation OpenAPI** et **tests automatisés**.

> Objectif de démonstration : tout démarre d'une seule commande,
> `docker compose up`, avec une base déjà peuplée et une API navigable.

---

## 🖼️ Aperçu

API documentée (**Swagger** / drf-spectacular), **API navigable** (DRF) et **admin Django** — le tout peuplé par le seed dès `docker compose up` :

| Swagger (OpenAPI) | API navigable (DRF) | Admin Django |
|---|---|---|
| ![Swagger](docs/swagger.png) | ![API navigable](docs/api-browsable.png) | ![Admin](docs/admin-login.png) |

---

## Sommaire

- [Ce que le projet démontre](#ce-que-le-projet-démontre)
- [Architecture](#architecture)
- [Applications & modèles](#applications--modèles)
- [Endpoints clés de l'API](#endpoints-clés-de-lapi)
- [Tâches Celery & planification](#tâches-celery--planification)
- [Temps réel (WebSockets)](#temps-réel-websockets)
- [Paiement (Stripe Connect / mode démo)](#paiement-stripe-connect--mode-démo)
- [Démarrage rapide (`docker compose up`)](#démarrage-rapide-docker-compose-up)
- [Développement local (sans Docker)](#développement-local-sans-docker)
- [Tests](#tests)
- [Comptes de démonstration](#comptes-de-démonstration)
- [Licence](#licence)

---

## Ce que le projet démontre

| Domaine | Mise en œuvre concrète |
|---|---|
| **API REST** | DRF : `ViewSets`, `serializers`, `routers`, pagination, tri |
| **Authentification** | JWT (`simplejwt`) + modèle utilisateur personnalisé (login e-mail) |
| **Permissions** | Par rôle (prestataire) et par propriété d'objet (owner) |
| **Recherche** | Plein-texte **PostgreSQL** (`SearchVector`/`SearchRank` + index GIN), repli portable |
| **Filtres** | `django-filter` (prix, catégorie, délai, prestataire) |
| **Rate-limiting** | `Throttling` DRF (anon, user, portées dédiées : commande, message…) |
| **Asynchrone** | **Celery + Redis** : notifications, miniatures (Pillow), paiements |
| **Planification** | **Celery beat** : digest hebdomadaire, réconciliation des paiements |
| **Temps réel** | **Channels** : chat WebSocket + push de notifications, auth JWT |
| **Cache** | Backend Redis (`django.core.cache`) |
| **Paiement** | **Stripe Connect** (entiercement) avec **mode démo** automatique |
| **Documentation** | **OpenAPI** via `drf-spectacular` + **Swagger UI** (`/api/docs/`) |
| **Admin** | Modèles enregistrés avec `list_display`, filtres, recherche, inlines |
| **Qualité** | Tests `pytest` + `factory_boy`, **CI GitHub Actions** |
| **Industrialisation** | `Dockerfile`, `docker-compose` (db, redis, web, worker, beat) |

---

## Architecture

```
                         ┌──────────────────────────┐
        HTTP  ───────────▶        web (Daphne)        │  ASGI
   WebSocket  ───────────▶   ProtocolTypeRouter       │
                         │   ├── http  → Django/DRF   │
                         │   └── ws    → Channels     │
                         └─────────┬───────┬──────────┘
                                   │       │
                ┌──────────────────┘       └────────────────┐
                ▼                                            ▼
        ┌───────────────┐   broker / résultats     ┌──────────────────┐
        │  PostgreSQL 16 │◀────────────┐            │     Redis 7       │
        │  (données +    │             │            │  cache +          │
        │  recherche FTS)│             │            │  channel layer +  │
        └───────────────┘             │            │  broker Celery    │
                ▲                      │            └────────┬──────────┘
                │                      │                     │
                │              ┌───────┴───────┐     ┌───────┴───────┐
                └──────────────│ worker Celery │     │  beat Celery  │
                  tâches async │ (notifs,      │     │ (digest,      │
                               │  paiements,   │     │  réconciliation)
                               │  miniatures)  │     └───────────────┘
                               └───────────────┘
```

- Le serveur **Daphne** sert l'application **ASGI** : le `ProtocolTypeRouter`
  aiguille le HTTP vers Django/DRF et le WebSocket vers Channels.
- **Redis** joue trois rôles : cache Django, *channel layer* (diffusion des
  WebSockets entre process) et broker/result-backend **Celery**.
- Le **worker** exécute les tâches asynchrones ; **beat** déclenche les
  tâches périodiques.
- **PostgreSQL** stocke les données et alimente la **recherche plein-texte**.

---

## Applications & modèles

| App | Rôle | Modèles |
|---|---|---|
| `accounts` | Comptes & profils | `User` (login e-mail, rôle), `Profile` |
| `catalog` | Catalogue & recherche | `Category`, `Service`, `ServiceImage` |
| `orders` | Commandes & paiement | `Order` (statut + statut de paiement/escrow) |
| `reviews` | Avis notés | `Review` (1 à 5, un par commande) |
| `chat` | Messagerie temps réel | `Conversation`, `Message` |
| `notifications` | Notifications | `Notification` (persistées + push WS) |

Points de conception notables :

- **Utilisateur personnalisé** authentifié par **e-mail** (`AUTH_USER_MODEL`),
  avec un **rôle** (`client`, `provider`, `both`) et un **profil** créé
  automatiquement par signal.
- **Service** porte un `SearchVectorField` indexé (**GIN**) pour la recherche.
- **Order** modélise un **entiercement** : `payment_status`
  (`unpaid → held → released`/`refunded`) distinct du `status` métier
  (`pending → paid → in_progress → delivered → completed`).
- **Review** est liée à une commande **terminée** (contrainte 1 avis/commande).

---

## Endpoints clés de l'API

Base : `/api/` — documentation interactive : **`/api/docs/`** (Swagger UI),
schéma brut : `/api/schema/`.

### Authentification
| Méthode | URL | Description |
|---|---|---|
| `POST` | `/api/auth/register/` | Inscription |
| `POST` | `/api/auth/token/` | Obtenir un couple de jetons JWT |
| `POST` | `/api/auth/token/refresh/` | Rafraîchir le jeton d'accès |
| `GET/PATCH` | `/api/me/` | Compte & profil de l'utilisateur courant |

### Catalogue
| Méthode | URL | Description |
|---|---|---|
| `GET` | `/api/categories/` | Catégories (avec nombre de services) |
| `GET` | `/api/services/` | Liste des services (publics) |
| `GET` | `/api/services/?search=django` | **Recherche plein-texte** |
| `GET` | `/api/services/?min_price=100&max_price=500&category=design` | **Filtres** |
| `GET` | `/api/services/?ordering=-price` | Tri |
| `POST` | `/api/services/` | Créer un service (**prestataire**) |
| `PATCH/DELETE` | `/api/services/{id}/` | Modifier/supprimer (**propriétaire**) |

### Commandes (flux de paiement)
| Méthode | URL | Description |
|---|---|---|
| `POST` | `/api/orders/` | Créer une commande |
| `POST` | `/api/orders/{id}/pay/` | Payer (entiercement) → tâche Celery |
| `POST` | `/api/orders/{id}/start/` | Démarrer (prestataire) |
| `POST` | `/api/orders/{id}/deliver/` | Livrer (prestataire) |
| `POST` | `/api/orders/{id}/accept/` | Accepter → **libération des fonds** |
| `POST` | `/api/orders/{id}/cancel/` | Annuler (remboursement si payé) |
| `POST` | `/api/payments/stripe/webhook/` | Webhook Stripe (mode réel) |

### Avis, messagerie, notifications
| Méthode | URL | Description |
|---|---|---|
| `GET/POST` | `/api/reviews/` | Lister / créer un avis (commande terminée) |
| `GET/POST` | `/api/conversations/` | Lister / démarrer une conversation |
| `GET/POST` | `/api/conversations/{id}/messages/` | Historique / envoyer un message |
| `GET` | `/api/notifications/` | Mes notifications |
| `POST` | `/api/notifications/{id}/read/` | Marquer comme lue |
| `GET` | `/api/notifications/unread_count/` | Compteur de non-lues |

---

## Tâches Celery & planification

Tâches asynchrones (app `worker`) :

| Tâche | Rôle | Déclencheur |
|---|---|---|
| `notifications.tasks.dispatch_notification` | Envoie l'e-mail + **push WebSocket** d'une notification | Création de notification |
| `orders.tasks.finalize_payment` | Notifie client & prestataire après paiement | `POST /orders/{id}/pay/` |
| `orders.tasks.release_order_funds` | **Libère les fonds** entiercés + notifie | `POST /orders/{id}/accept/` |
| `catalog.tasks.generate_thumbnail` | Génère une **miniature** (Pillow) | Ajout d'une image de service |

Tâches **planifiées** (`celery beat`, voir `bazar/celery.py`) :

| Tâche | Planification |
|---|---|
| `notifications.tasks.send_weekly_digest` | **Lundi 8h00** — résumé hebdomadaire par e-mail |
| `orders.tasks.reconcile_payments` | **Toutes les 15 min** — libère les commandes livrées non contestées |

> En test, Celery tourne en mode **eager** (`CELERY_TASK_ALWAYS_EAGER`) : les
> tâches s'exécutent de façon synchrone, sans worker ni broker.

---

## Temps réel (WebSockets)

Deux consumers Channels, authentifiés par **JWT** transmis en *query string*
(`?token=<access>`), avec une couche de canaux **Redis** :

| WebSocket | Consumer | Rôle |
|---|---|---|
| `ws/chat/<conversation_id>/` | `chat.consumers.ChatConsumer` | Messagerie temps réel : vérifie l'appartenance à la conversation, **persiste** chaque message, le **diffuse** au groupe et **notifie** l'autre participant |
| `ws/notifications/` | `notifications.consumers.NotificationConsumer` | Reçoit en direct les notifications poussées par les tâches Celery |

Le middleware `chat.middleware.JWTAuthMiddleware` décode le jeton et place
l'utilisateur dans le `scope`. Exemple d'usage côté client :

```javascript
const token = "<votre_jeton_access>";
const ws = new WebSocket(`ws://localhost:8000/ws/chat/1/?token=${token}`);
ws.onmessage = (e) => console.log("Message reçu :", JSON.parse(e.data));
ws.onopen = () => ws.send(JSON.stringify({ message: "Bonjour !" }));
```

---

## Paiement (Stripe Connect / mode démo)

Le paiement suit un modèle d'**entiercement** : à la commande, les fonds sont
« capturés » (`held`) ; à l'acceptation de la livraison, ils sont « libérés »
au prestataire (`released`), la plateforme prélevant une **commission** (10 %).

- **Mode réel** : si `STRIPE_SECRET_KEY` est défini, un `PaymentIntent`
  Stripe est créé (modèle *destination charge* de **Stripe Connect** :
  `application_fee_amount` + `transfer_data.destination`). Le webhook
  `/api/payments/stripe/webhook/` finalise la commande.
- **Mode démo (par défaut)** : **sans clé Stripe**, aucun appel réseau n'est
  effectué ; le paiement est **simulé** (référence factice) et déclenche les
  mêmes tâches Celery. C'est ce qui permet à `docker compose up` de
  fonctionner **sans aucune configuration**.

La logique est isolée dans `orders/payments.py` (interface unique pour les
deux modes).

---

## Démarrage rapide (`docker compose up`)

Pré-requis : **Docker** et **Docker Compose**.

```bash
docker compose up --build
```

Au démarrage, le service `web` attend PostgreSQL, **génère et applique les
migrations**, **peuple** la base (`seed`), collecte les fichiers statiques,
puis lance **Daphne**. Les services `worker` et `beat` démarrent ensuite.

Une fois lancé :

- API & Swagger UI : <http://localhost:8000/api/docs/>
- Schéma OpenAPI : <http://localhost:8000/api/schema/>
- Admin Django : <http://localhost:8000/admin/>

Aucune variable n'est requise (clés Stripe absentes ⇒ **mode démo**). Pour
personnaliser, copiez `.env.example` vers `.env`.

Services lancés par `docker-compose.yml` :

| Service | Image / rôle |
|---|---|
| `db` | `postgres:16` — base de données |
| `redis` | `redis:7` — cache, channel layer, broker Celery |
| `web` | Daphne (ASGI) sur le port **8000** ; migrate + seed au démarrage |
| `worker` | `celery worker` — tâches asynchrones |
| `beat` | `celery beat` — tâches planifiées |

---

## Développement local (sans Docker)

Nécessite un PostgreSQL et un Redis accessibles (ou ajustez `.env`).

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # ajustez les hôtes (db→localhost, etc.)

python manage.py migrate
python manage.py seed

# Serveur ASGI (HTTP + WebSocket) :
daphne -b 0.0.0.0 -p 8000 bazar.asgi:application

# Dans d'autres terminaux :
celery -A bazar worker -l info
celery -A bazar beat -l info
```

---

## Tests

La suite utilise **pytest** + **factory_boy**. Par défaut elle tourne sur
**SQLite en mémoire** avec **Celery en mode eager** et une **couche de canaux
en mémoire** — donc **sans aucun service externe** (rapide et reproductible).

```bash
pip install -r requirements-dev.txt
pytest
```

Couverture (≈ 28 tests) : création de service via l'API, **recherche** &
**filtres**, **permissions** (un prestataire ne modifie pas le service d'un
autre → `403`), **flux de commande** complet (création → paiement simulé →
tâche Celery déclenchée → notifications), **throttling** (`429`),
**sérialiseurs** (validations), **messagerie REST** et **WebSocket de chat
de bout en bout** (connexion JWT, diffusion, persistance).

> **Recherche plein-texte & SQLite.** `SearchVector` est propre à PostgreSQL.
> En test (SQLite), les vues basculent automatiquement sur un repli
> `icontains` — c'est ce repli qui est testé. Le **comportement plein-texte
> PostgreSQL** est validé en conditions réelles via `docker compose` (et la CI
> applique les migrations sur un vrai PostgreSQL). Voir
> `bazar/settings_test.py` pour le détail de ce choix.

---

## Comptes de démonstration

Créés par `python manage.py seed` (exécuté automatiquement par Docker).
Mot de passe commun : **`bazar-demo-2026`** (variable `SEED_DEMO_PASSWORD`).

| Compte | E-mail | Rôle |
|---|---|---|
| Admin | `admin@bazar.demo` | super-utilisateur |
| Prestataires | `alice@bazar.demo`, `bruno@bazar.demo`, `chloe@bazar.demo`, `david@bazar.demo` | prestataire |
| Clients | `emma@bazar.demo`, `farid@bazar.demo`, `greta@bazar.demo` | client |

La commande crée aussi des catégories, ~13 services, des commandes (dont des
terminées), des avis et une conversation — pour que l'API **et** l'admin
soient immédiatement parlants.

---

## Licence

Distribué sous licence **MIT** — voir le fichier [`LICENSE`](LICENSE).
© 2026 Noumabeu Moutacdie Jordan.
