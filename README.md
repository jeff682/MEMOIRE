# Mémoire Écrite

Plateforme web Django pour la publication, la critique et la modération d'œuvres académiques (mémoires, thèses, articles, essais).

## Fonctionnalités

- **Catalogue d'œuvres** : consultation par domaine d'expertise, recherche avancée (titre, auteur, institution, année, type), pagination
- **Contributeurs** : soumission d'articles en mode brouillon, workflow de validation par l'équipe, auto-promotion vers contributeur dès que le seuil de commentaires/critiques approuvés est atteint
- **Reviews & commentaires** : système de critiques notées (0–5 étoiles), commentaires avec réponses imbriquées, signalements (3 signalements → masquage automatique)
- **Modération** : dashboards dédiés pour l'administration, modération a priori des utilisateurs non fiables, actions en lot (approuver/rejeter/publier/rejeter)
- **API REST** : endpoints DRF avec authentification JWT et clés API scopées (lecture/écriture/suppression, rate limiting)
- **Ingestion externe** : import CSV et API POST pour intégrer des œuvres, commentaires et critiques provenant de sources tierces (avec logs détaillés des erreurs)
- **Sécurité** : sanitisation HTML (bleach), CSRF, rate limiting, verrouillage de compte après 5 tentatives infructueuses, scan antivirus optionnel (ClamAV), en-têtes HTTPS/STS
- **RGPD** : consentement, export des données personnelles, suppression à la demande
- **Blog** : actualités et éditoriaux gérés par l'administration (événements avec date/lieu, articles libres liés à une catégorie ou une œuvre)
- **Audit & traçabilité** : journal d'audit complet, tableau de bord de traçabilité, notifications internes

## Stack technique

- **Backend** : Django 5.1.5 + Django REST Framework 3.17
- **Auth** : SimpleJWT + backend personnalisé (lockout, rôles)
- **API docs** : drf-spectacular (Swagger UI)
- **Filtres** : django-filter
- **Sécurité** : bleach, django-ratelimit, pyclamd
- **Tâches asynchrones** : Celery + Redis
- **Frontend** : Templates Django inline avec Tailwind CSS
- **Éditeur WYSIWYG** : Quill
- **Base de données** : PostgreSQL (production) / SQLite (développement)

## Structure du projet

```
memoire-ecrite/
├── core/                  # Configuration (settings, urls, celery, wsgi/asgi)
├── catalogue/             # Cœur métier : œuvres, commentaires, reviews, API, modération
│   ├── api/               # ViewSets DRF, serializers, filtres, permissions
│   ├── management/        # Commande custom (recalc_views)
│   └── templatetags/      # Tags personnalisés
├── blog/                  # Actualités et éditoriaux
├── userprofile/           # Auth, rôles, dashboards admin/contributor/user, stats, CSV import
├── memories/              # (app stub — réservé pour extension future)
├── template/              # Templates Django (DIRS)
│   ├── core/              # Pages publiques : accueil, recherche, CGU, etc.
│   ├── include/           # Navbar, footer, hero
│   └── userprofile/       # Vues utilisateur (dashboard, profil, admin…)
├── docs/                  # Cahier des charges, maquettes, samples CSV
├── media/                 # Fichiers uploadés (avatars, PDFs, couvertures)
├── staticfiles/           # Fichiers statiques collectés
└── scripts/               # Scripts de diagnostic
```

## Installation rapide

### Prérequis

- Python 3.10+
- PostgreSQL (ou SQLite en développement)
- Redis (pour Celery)

### Étapes

```bash
# Créer l'environnement virtuel
python -m venv venv
source venv/bin/activate      # Linux/Mac
venv\Scripts\activate         # Windows

# Installer les dépendances
pip install -r requirements.txt

# Copier les variables d'environnement
cp .env.example .env

# Configurer la base de données dans .env
# migrations
python manage.py migrate

# Lancer le serveur
python manage.py runserver
```

### Variables d'environnement

Copier `.env.example` en `.env` et ajuster les valeurs selon votre environnement. Les variables les plus importantes :

| Variable | Description | Défaut |
|---|---|---|
| `SECRET_KEY` | Clé secrète Django (OBLIGATOIRE en prod) | — |
| `DEBUG` | Mode debug | `False` |
| `DB_ENGINE` | Moteur de base de données | `django.db.backends.postgresql` |
| `DB_NAME` | Nom de la base de données | `memoire` |
| `EMAIL_HOST` | Serveur SMTP | `smtp.gmail.com` |
| `REDIS_URL` | URL Redis pour Celery | `redis://localhost:6379/0` |

## Tests

```bash
python manage.py test
```

## Développement

- **Ajouter une catégorie** : via l'admin Django ou en seedant avec le CSV dans `docs/`
- **Tester l'API** : `GET /api/docs/` pour la documentation Swagger interactive
- **Logs d'audit** : dashboard accessible aux admins (`/user/traceability/`)
- **Import CSV** : interface admin dédiée avec rapport d'erreurs détaillé

## Rôles utilisateurs

| Rôle | Droits |
|---|---|
| **Utilisateur** | Consulter œuvres publiées, commenter, noter, suivre |
| **Contributeur** | + publier des articles, accès dashboard personnel, auto-promotion |
| **Admin** | Modération complète, gestion utilisateurs, import CSV, stats, audit |

## Déploiement

En production :
- Serveur derrière un reverse proxy (Nginx) avec HTTPS
- `DEBUG=False` et `SECURE_SSL_REDIRECT=True`
- Variables d'environnement injectées (ne jamais commit `.env`)
- `python manage.py collectstatic` pour les fichiers statiques
- Service Celery + Redis actif pour les rappels de révision

## Licence

Projet académique — Mémoire de fin d'études.
