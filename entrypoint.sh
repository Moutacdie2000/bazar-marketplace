#!/usr/bin/env bash
# === Bazar — script d'entrée du conteneur web ===
# 1. Attend que PostgreSQL soit prêt.
# 2. Génère et applique les migrations.
# 3. Peuple la base de démonstration (idempotent).
# 4. Collecte les fichiers statiques.
# 5. Lance la commande passée (par défaut Daphne).
#
# Les étapes de migration/seed sont désactivables via RUN_MIGRATIONS=0
# et RUN_SEED=0 (utile pour les conteneurs worker/beat).

set -e

POSTGRES_HOST="${POSTGRES_HOST:-db}"
POSTGRES_PORT="${POSTGRES_PORT:-5432}"
POSTGRES_USER="${POSTGRES_USER:-bazar}"

echo "[entrypoint] Attente de PostgreSQL sur ${POSTGRES_HOST}:${POSTGRES_PORT}…"
until pg_isready -h "${POSTGRES_HOST}" -p "${POSTGRES_PORT}" -U "${POSTGRES_USER}" >/dev/null 2>&1; do
  sleep 1
done
echo "[entrypoint] PostgreSQL est prêt."

if [ "${RUN_MIGRATIONS:-1}" = "1" ]; then
  echo "[entrypoint] Génération des migrations…"
  python manage.py makemigrations --noinput
  echo "[entrypoint] Application des migrations…"
  python manage.py migrate --noinput
fi

if [ "${RUN_SEED:-1}" = "1" ]; then
  echo "[entrypoint] Chargement des données de démonstration…"
  python manage.py seed
fi

if [ "${RUN_COLLECTSTATIC:-1}" = "1" ]; then
  echo "[entrypoint] Collecte des fichiers statiques…"
  python manage.py collectstatic --noinput >/dev/null 2>&1 || true
fi

echo "[entrypoint] Démarrage : $*"
exec "$@"
