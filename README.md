# VirtualCab

Prototype de cabinet médical virtuel avec portail patient et portail praticien.

## Stack

- Python 3.12
- Flask
- SQLite

## Démarrage local

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
flask --app run.py run
```

Le serveur écoute uniquement sur `127.0.0.1:5000`.

## Tests

```bash
python -m unittest discover -s tests
```

## Avertissement

Ce prototype ne doit pas recevoir de vraies données de santé. La conformité HDS, le RGPD, la gestion des consentements et la sécurisation de la production restent à traiter avant tout usage réel.
