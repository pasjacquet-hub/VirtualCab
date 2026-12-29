from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .db import get_db, log_event
from .documents import save_document
from .security import role_required

bp = Blueprint("patient", __name__, url_prefix="/patient")

INTAKE_FIELDS = (
    "first_name",
    "last_name",
    "birth_date",
    "phone",
    "address",
    "insurance_number",
    "medical_history",
)


def get_patient():
    patient = get_db().execute(
        "SELECT * FROM patients WHERE user_id = ?", (g.user["id"],)
    ).fetchone()
    if patient is None:
        abort(404)
    return patient


@bp.get("")
@role_required("patient")
def dashboard():
    db = get_db()
    patient = get_patient()
    documents = db.execute(
        """
        SELECT * FROM documents
        WHERE patient_id = ? AND shared_with_patient = 1
        ORDER BY created_at DESC
        """,
        (patient["id"],),
    ).fetchall()
    messages = db.execute(
        """
        SELECT m.*, u.full_name AS sender_name, u.role AS sender_role
        FROM messages m
        JOIN users u ON u.id = m.sender_id
        WHERE m.patient_id = ?
        ORDER BY m.created_at ASC
        """,
        (patient["id"],),
    ).fetchall()
    return render_template(
        "patient_dashboard.html", patient=patient, documents=documents, messages=messages
    )


@bp.route("/intake", methods=("GET", "POST"))
@role_required("patient")
def intake():
    patient = get_patient()
    if request.method == "POST":
        values = {field: request.form.get(field, "").strip() for field in INTAKE_FIELDS}
        db = get_db()
        db.execute(
            """
            UPDATE patients
            SET first_name = ?, last_name = ?, birth_date = ?, phone = ?,
                address = ?, insurance_number = ?, medical_history = ?,
                intake_status = 'pending', intake_updated_at = CURRENT_TIMESTAMP
            WHERE id = ?
            """,
            (
                values["first_name"],
                values["last_name"],
                values["birth_date"],
                values["phone"],
                values["address"],
                values["insurance_number"],
                values["medical_history"],
                patient["id"],
            ),
        )
        db.execute(
            "UPDATE users SET full_name = ? WHERE id = ?",
            (f"{values['first_name']} {values['last_name']}", g.user["id"]),
        )
        log_event(g.user["id"], "intake_updated", "patient", patient["id"])
        db.commit()
        flash("Tes informations ont été enregistrées et sont en attente de validation.")
        return redirect(url_for("patient.dashboard"))

    return render_template("patient_form.html", patient=patient)


@bp.post("/documents")
@role_required("patient")
def upload_document():
    patient = get_patient()
    save_document(patient["id"], "admin", True)
    return redirect(url_for("patient.dashboard"))


@bp.post("/messages")
@role_required("patient")
def send_message():
    patient = get_patient()
    body = request.form.get("body", "").strip()
    if not body:
        flash("Écris un message avant de l’envoyer.")
        return redirect(url_for("patient.dashboard"))

    db = get_db()
    db.execute(
        "INSERT INTO messages (patient_id, sender_id, body) VALUES (?, ?, ?)",
        (patient["id"], g.user["id"], body),
    )
    log_event(g.user["id"], "message_sent", "patient", patient["id"])
    db.commit()
    flash("Ton message a été envoyé.")
    return redirect(url_for("patient.dashboard"))
