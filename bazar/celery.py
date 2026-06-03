"""
Application Celery du projet « Bazar ».

Déclare l'app Celery, charge la configuration depuis les réglages Django
(préfixe `CELERY_`), active la découverte automatique des tâches
(`tasks.py` de chaque app) et planifie les tâches périodiques (beat).
"""

from celery import Celery
from celery.schedules import crontab

import os

# Indique à Celery quel module de réglages Django utiliser.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "bazar.settings")

app = Celery("bazar")

# Toutes les clés de configuration préfixées par CELERY_ dans settings.py
# sont chargées ici (broker, backend, sérialisation…).
app.config_from_object("django.conf:settings", namespace="CELERY")

# Recherche automatiquement un module `tasks.py` dans chaque application
# installée (notifications, orders, catalog…).
app.autodiscover_tasks()


# ---------------------------------------------------------------------------
# Planification périodique (Celery beat)
# ---------------------------------------------------------------------------
app.conf.beat_schedule = {
    # Digest hebdomadaire : tous les lundis à 8h00, on envoie à chaque
    # utilisateur un résumé de son activité de la semaine.
    "digest-hebdomadaire": {
        "task": "notifications.tasks.send_weekly_digest",
        "schedule": crontab(hour=8, minute=0, day_of_week="mon"),
    },
    # Réconciliation des paiements : toutes les 15 minutes, on finalise
    # les commandes payées dont le versement au prestataire est en attente.
    "reconciliation-paiements": {
        "task": "orders.tasks.reconcile_payments",
        "schedule": crontab(minute="*/15"),
    },
}


@app.task(bind=True)
def debug_task(self):
    """Tâche de diagnostic : affiche la requête courante."""
    print(f"Requête Celery : {self.request!r}")
