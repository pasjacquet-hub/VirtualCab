import hmac
import secrets
from functools import wraps

from flask import abort, current_app, g, redirect, request, session, url_for


def login_required(view):
    @wraps(view)
    def wrapped_view(**kwargs):
        if g.user is None:
            return redirect(url_for("auth.login", next=request.path))
        return view(**kwargs)

    return wrapped_view


def role_required(role):
    def decorator(view):
        @wraps(view)
        def wrapped_view(**kwargs):
            if g.user is None:
                return redirect(url_for("auth.login", next=request.path))
            if g.user["role"] != role:
                abort(403)
            return view(**kwargs)

        return wrapped_view

    return decorator


def generate_csrf_token():
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_hex(32)
    return session["_csrf_token"]


def csrf_protect():
    if not current_app.config.get("CSRF_ENABLED", True):
        return
    if request.method != "POST":
        return
    token = session.get("_csrf_token")
    sent_token = request.form.get("_csrf_token", "")
    if not token or not sent_token or not hmac.compare_digest(token, sent_token):
        abort(400, "Jeton CSRF invalide")
