import sqlite3

from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db, log_event

bp = Blueprint("auth", __name__)


@bp.route("/register", methods=("GET", "POST"))
def register():
    if request.method == "POST":
        first_name = request.form.get("first_name", "").strip()
        last_name = request.form.get("last_name", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if not first_name or not last_name or not email or len(password) < 8:
            flash("Renseigne tous les champs avec un mot de passe d’au moins 8 caractères.")
            return render_template("register.html"), 400

        db = get_db()
        full_name = f"{first_name} {last_name}"
        try:
            cursor = db.execute(
                """
                INSERT INTO users (email, password_hash, role, full_name)
                VALUES (?, ?, 'patient', ?)
                """,
                (email, generate_password_hash(password), full_name),
            )
            user_id = cursor.lastrowid
            patient_cursor = db.execute(
                """
                INSERT INTO patients (user_id, first_name, last_name)
                VALUES (?, ?, ?)
                """,
                (user_id, first_name, last_name),
            )
            log_event(user_id, "patient_registered", "patient", patient_cursor.lastrowid)
            db.commit()
        except sqlite3.IntegrityError:
            db.rollback()
            flash("Cette adresse e-mail est déjà utilisée.")
            return render_template("register.html"), 400

        flash("Ton compte patient a été créé. Tu peux maintenant te connecter.")
        return redirect(url_for("auth.login"))

    return render_template("register.html")


@bp.route("/login", methods=("GET", "POST"))
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")
        user = get_db().execute(
            "SELECT * FROM users WHERE email = ? COLLATE NOCASE", (email,)
        ).fetchone()

        if user is None or not check_password_hash(user["password_hash"], password):
            flash("E-mail ou mot de passe incorrect.")
            return render_template("login.html"), 400

        session.clear()
        session["user_id"] = user["id"]
        next_url = request.args.get("next")
        if next_url and next_url.startswith("/") and not next_url.startswith("//"):
            return redirect(next_url)
        return redirect(url_for("index"))

    return render_template("login.html")


@bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
