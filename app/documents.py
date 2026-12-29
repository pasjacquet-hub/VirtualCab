import os
from uuid import uuid4

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    g,
    request,
    send_from_directory,
)
from werkzeug.utils import secure_filename

from .db import get_db, log_event
from .security import login_required

bp = Blueprint("documents", __name__)

ALLOWED_EXTENSIONS = {"pdf", "png", "jpg", "jpeg", "doc", "docx", "txt"}


def save_document(patient_id, category, shared_with_patient):
    file = request.files.get("document")
    if file is None or file.filename == "":
        flash("Choisis un fichier à envoyer.")
        return False

    original_name = secure_filename(file.filename)
    extension = original_name.rsplit(".", 1)[-1].lower() if "." in original_name else ""
    if not original_name or extension not in ALLOWED_EXTENSIONS:
        flash("Format de fichier non autorisé.")
        return False

    stored_name = f"{uuid4().hex}.{extension}"
    patient_folder = os.path.join(current_app.config["UPLOAD_FOLDER"], str(patient_id))
    os.makedirs(patient_folder, exist_ok=True)
    destination = os.path.join(patient_folder, stored_name)
    file.save(destination)

    db = get_db()
    try:
        cursor = db.execute(
            """
            INSERT INTO documents (
                patient_id, uploader_id, original_name, stored_name,
                mime_type, size, category, shared_with_patient
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                patient_id,
                g.user["id"],
                original_name,
                stored_name,
                file.mimetype or "application/octet-stream",
                os.path.getsize(destination),
                category,
                1 if shared_with_patient else 0,
            ),
        )
        log_event(g.user["id"], "document_uploaded", "document", cursor.lastrowid, original_name)
        db.commit()
    except Exception:
        db.rollback()
        if os.path.exists(destination):
            os.remove(destination)
        raise

    flash("Le document a été envoyé.")
    return True


@bp.get("/documents/<int:document_id>/download")
@login_required
def download_document(document_id):
    db = get_db()
    document = db.execute(
        """
        SELECT d.*, p.user_id AS patient_user_id
        FROM documents d
        JOIN patients p ON p.id = d.patient_id
        WHERE d.id = ?
        """,
        (document_id,),
    ).fetchone()
    if document is None:
        abort(404)

    if g.user["role"] == "patient":
        if document["patient_user_id"] != g.user["id"] or not document["shared_with_patient"]:
            abort(403)
    elif g.user["role"] != "practitioner":
        abort(403)

    folder = os.path.join(current_app.config["UPLOAD_FOLDER"], str(document["patient_id"]))
    path = os.path.join(folder, document["stored_name"])
    if not os.path.isfile(path):
        abort(404)

    log_event(g.user["id"], "document_downloaded", "document", document["id"])
    db.commit()
    return send_from_directory(
        folder,
        document["stored_name"],
        as_attachment=True,
        download_name=document["original_name"],
    )
