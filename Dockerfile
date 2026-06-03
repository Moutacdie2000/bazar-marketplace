# === Bazar — image de production légère ===
FROM python:3.12-slim

# Réglages Python : pas de .pyc, sortie non bufferisée (logs immédiats).
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Dépendances système :
#  - libpq5      : client PostgreSQL (requis par psycopg2-binary à l'exécution)
#  - gcc/libpq-dev : compilation d'éventuelles extensions (retirés ensuite)
#  - postgresql-client : fournit `pg_isready` pour l'attente de la base
#  - les bibliothèques d'images (jpeg, zlib) pour Pillow.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        gcc \
        libpq-dev \
        libpq5 \
        postgresql-client \
        libjpeg62-turbo \
        zlib1g \
    && rm -rf /var/lib/apt/lists/*

# Installation des dépendances Python (couche cache séparée).
COPY requirements.txt requirements-dev.txt ./
RUN pip install -r requirements.txt

# Code de l'application.
COPY . .

# Le script d'entrée attend la base, applique migrations + seed, puis démarre.
RUN chmod +x /app/entrypoint.sh

# Daphne (serveur ASGI) écoute sur le port 8000.
EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["daphne", "-b", "0.0.0.0", "-p", "8000", "bazar.asgi:application"]
