from flask import Blueprint, abort, flash, g, redirect, render_template, request, url_for

from .db import get_db, log_event
from .documents import save_document
from .security import role_required

bp = Blueprint("practitioner", __name__, url_prefix="/practitioner")


def get_patient(patient_id):
    patient = get_db().execute(
        """
        SELECT p.*, u.email
        FROM patients p
        JOIN users u ON u.id = p.user_id
        WHERE p.id = ?
        """,
        (patient_id,),
    ).fetchone()
    if patient is None:
        abort(404)
    return patient


@bp.get("")
@role_required("practitioner")
def dashboard():
    patients = get_db().execute(
        """
        SELECT p.*, u.email,
               (SELECT COUNT(*) FROM documents d WHERE d.patient_id = p.id) AS document_count
        FROM patients p
        JOIN users u ON u.id = p.user_id
        ORDER BY p.created_at DESC
        """
    ).fetchall()
    return render_template("practitioner_dashboard.html", patients=patients)


@bp.get("/patients/<int:patient_id>")
@role_required("practitioner")
def patient_detail(patient_id):
    db = get_db()
    patient = get_patient(patient_id)
    documents = db.execute(
        "SELECT * FROM documents WHERE patient_id = ? ORDER BY created_at DESC",
        (patient_id,),
    ).fetchall()
    messages = db.execute(
        """
        SELECT m.*, u.full_name AS sender_name, u.role AS sender_role
        FROM messages m
        JOIN users u ON u.id = m.sender_id
        WHERE m.patient_id = ?
        ORDER BY m.created_at ASC
        """,
        (patient_id,),
    ).fetchall()
    events = db.execute(
        """
        SELECT e.*, u.full_name AS actor_name
        FROM audit_events e
        LEFT JOIN users u ON u.id = e.actor_id
        WHERE (e.target_type = 'patient' AND e.target_id = ?)
           OR (e.target_type = 'document' AND e.target_id IN (
               SELECT id FROM documents WHERE patient_id = ?
           ))
        ORDER BY e.created_at DESC
        LIMIT 20
        """,
        (patient_id, patient_id),
    ).fetchall()
    return render_template(
        "patient_detail.html",
        patient=patient,
        documents=documents,
        messages=messages,
        events=events,
    )


@bp.post("/patients/<int:patient_id>/validate")
@role_required("practitioner")
def validate_intake(patient_id):
    get_patient(patient_id)
    db = get_db()
    db.execute(
        """
        UPDATE patients
        SET intake_status = 'validated', intake_updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (patient_id,),
    )
    log_event(g.user["id"], "intake_validated", "patient", patient_id)
    db.commit()
    flash("La saisie administrative a été validée.")
    return redirect(url_for("practitioner.patient_detail", patient_id=patient_id))


@bp.post("/patients/<int:patient_id>/documents")
@role_required("practitioner")
def upload_document(patient_id):
    get_patient(patient_id)
    category = request.form.get("category", "medical")
    shared_with_patient = request.form.get("shared_with_patient") == "on"
    save_document(patient_id, category, shared_with_patient)
    return redirect(url_for("practitioner.patient_detail", patient_id=patient_id))


@bp.post("/patients/<int:patient_id>/messages")
@role_required("practitioner")
def send_message(patient_id):
    get_patient(patient_id)
    body = request.form.get("body", "").strip()
    if not body:
        flash("Écris un message avant de l’envoyer.")
        return redirect(url_for("practitioner.patient_detail", patient_id=patient_id))

    db = get_db()
    db.execute(
        "INSERT INTO messages (patient_id, sender_id, body) VALUES (?, ?, ?)",
        (patient_id, g.user["id"], body),
    )
    log_event(g.user["id"], "message_sent", "patient", patient_id)
    db.commit()
    flash("Ton message a été envoyé.")
    return redirect(url_for("practitioner.patient_detail", patient_id=patient_id))
