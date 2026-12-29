# VirtualCab

Prototype de cabinet médical virtuel avec portail patient et portail praticien.

## Fonctionnalités MVP

- Inscription et connexion patient, authentification praticien
- Saisie administrative avec validation par le praticien
- Dossier patient et historique des informations
- Envoi et téléchargement contrôlé de documents
- Partage ou non des documents du praticien avec le patient
- Messagerie simple entre patient et praticien
- Journal d’activité et protection CSRF

## Stack

- Python 3.12
- Flask
- SQLite

## Démarrage local

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
flask --app run.py create-user --email dr@example.com --role practitioner --first-name Alice --last-name Martin
flask --app run.py run
```

La commande `create-user` demande le mot de passe de manière masquée. Le serveur écoute uniquement sur `127.0.0.1:5000`.

## Tests

```bash
python -m unittest discover -s tests
```

## Déploiement Vercel

`wsgi.py` expose l’instance Flask `app` au point d’entrée reconnu par Vercel. Sur Vercel, SQLite et les uploads sont placées dans `/tmp/virtualcab` par défaut. Ces données sont éphémères : pour un usage réel, configure une base de données externe et un stockage de fichiers persistant. Définis aussi une `SECRET_KEY` robuste dans les variables d’environnement Vercel.

## Avertissement

Ce prototype ne doit pas recevoir de vraies données de santé. La conformité HDS, le RGPD, la gestion des consentements, le chiffrement des fichiers au repos et la sécurisation de la production restent à traiter avant tout usage réel.
