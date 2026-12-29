import sqlite3

import click
from werkzeug.security import generate_password_hash

from .db import get_db


def register_cli(app):
    @app.cli.command("create-user")
    @click.option("--email", required=True)
    @click.option("--password", required=True, prompt=True, hide_input=True, confirmation_prompt=True)
    @click.option("--role", type=click.Choice(("patient", "practitioner")), required=True)
    @click.option("--first-name", required=True)
    @click.option("--last-name", required=True)
    def create_user(email, password, role, first_name, last_name):
        db = get_db()
        full_name = f"{first_name} {last_name}".strip()
        try:
            cursor = db.execute(
                """
                INSERT INTO users (email, password_hash, role, full_name)
                VALUES (?, ?, ?, ?)
                """,
                (email, generate_password_hash(password), role, full_name),
            )
            user_id = cursor.lastrowid
            if role == "patient":
                db.execute(
                    """
                    INSERT INTO patients (user_id, first_name, last_name)
                    VALUES (?, ?, ?)
                    """,
                    (user_id, first_name, last_name),
                )
            db.commit()
        except sqlite3.IntegrityError:
            db.rollback()
            raise click.ClickException("Cette adresse e-mail est déjà utilisée.")
        click.echo(f"Utilisateur {role} créé : {email}")
