import os
import secrets

from flask import Flask, g, jsonify, redirect, session, url_for

from . import db as db_module
from .security import csrf_protect, generate_csrf_token


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    is_vercel = os.environ.get("VERCEL") == "1"
    runtime_dir = "/tmp/virtualcab" if is_vercel else app.instance_path
    secret_key = os.environ.get("SECRET_KEY")
    if not secret_key:
        secret_key = secrets.token_hex(32) if is_vercel else "virtualcab-dev-only"

    app.config.from_mapping(
        SECRET_KEY=secret_key,
        DATABASE=os.environ.get(
            "DATABASE_PATH", os.path.join(runtime_dir, "virtualcab.sqlite")
        ),
        UPLOAD_FOLDER=os.environ.get(
            "UPLOAD_FOLDER", os.path.join(runtime_dir, "uploads")
        ),
        MAX_CONTENT_LENGTH=10 * 1024 * 1024,
        CSRF_ENABLED=True,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SECURE=is_vercel,
        SESSION_COOKIE_SAMESITE="Lax",
    )

    if test_config:
        app.config.update(test_config)

    os.makedirs(runtime_dir, exist_ok=True)
    os.makedirs(os.path.dirname(app.config["DATABASE"]), exist_ok=True)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
    app.teardown_appcontext(db_module.close_db)

    from . import auth, documents, patient, practitioner
    from .cli import register_cli

    app.register_blueprint(auth.bp)
    app.register_blueprint(patient.bp)
    app.register_blueprint(practitioner.bp)
    app.register_blueprint(documents.bp)
    register_cli(app)

    @app.before_request
    def load_logged_in_user():
        user_id = session.get("user_id")
        if user_id is None:
            g.user = None
        else:
            g.user = db_module.get_db().execute(
                "SELECT id, email, role, full_name FROM users WHERE id = ?", (user_id,)
            ).fetchone()

    @app.before_request
    def protect_csrf():
        csrf_protect()

    @app.context_processor
    def inject_csrf_token():
        return {"csrf_token": generate_csrf_token}

    @app.get("/")
    def index():
        if g.user is None:
            return redirect(url_for("auth.login"))
        if g.user["role"] == "patient":
            return redirect(url_for("patient.dashboard"))
        return redirect(url_for("practitioner.dashboard"))

    @app.get("/health")
    def health():
        return jsonify(status="ok")

    with app.app_context():
        db_module.init_db()

    return app
