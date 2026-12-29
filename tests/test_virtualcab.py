import io
import os
import tempfile
import unittest

from werkzeug.security import generate_password_hash

from app import create_app
from app.db import get_db


class VirtualCabTestCase(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.app = create_app(
            {
                "TESTING": True,
                "SECRET_KEY": "test-secret",
                "DATABASE": os.path.join(self.tempdir.name, "test.sqlite"),
                "UPLOAD_FOLDER": os.path.join(self.tempdir.name, "uploads"),
                "CSRF_ENABLED": False,
            }
        )
        self.client = self.app.test_client()
        with self.app.app_context():
            db = get_db()
            self.create_user(db, "dr@example.com", "practitioner", "Alice Martin")
            self.create_patient(db, "patient@example.com", "Alice", "Patient")
            self.create_patient(db, "other@example.com", "Bob", "Other")

    def tearDown(self):
        self.tempdir.cleanup()

    @staticmethod
    def create_user(db, email, role, full_name):
        cursor = db.execute(
            """
            INSERT INTO users (email, password_hash, role, full_name)
            VALUES (?, ?, ?, ?)
            """,
            (email, generate_password_hash("password123"), role, full_name),
        )
        db.commit()
        return cursor.lastrowid

    def create_patient(self, db, email, first_name, last_name):
        user_id = self.create_user(db, email, "patient", f"{first_name} {last_name}")
        cursor = db.execute(
            "INSERT INTO patients (user_id, first_name, last_name) VALUES (?, ?, ?)",
            (user_id, first_name, last_name),
        )
        db.commit()
        return cursor.lastrowid

    def login(self, email):
        return self.client.post(
            "/login", data={"email": email, "password": "password123"}
        )

    def get_patient_id(self, email):
        with self.app.app_context():
            row = get_db().execute(
                """
                SELECT p.id FROM patients p
                JOIN users u ON u.id = p.user_id
                WHERE u.email = ?
                """,
                (email,),
            ).fetchone()
            return row["id"]

    def test_registration_creates_patient_account(self):
        response = self.client.post(
            "/register",
            data={
                "first_name": "Charlie",
                "last_name": "Durand",
                "email": "charlie@example.com",
                "password": "password123",
            },
        )

        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            user = get_db().execute(
                "SELECT * FROM users WHERE email = ?", ("charlie@example.com",)
            ).fetchone()
            self.assertEqual(user["role"], "patient")
            patient = get_db().execute(
                "SELECT * FROM patients WHERE user_id = ?", (user["id"],)
            ).fetchone()
            self.assertIsNotNone(patient)

    def test_patient_can_update_intake(self):
        self.login("patient@example.com")
        response = self.client.post(
            "/patient/intake",
            data={
                "first_name": "Alice",
                "last_name": "Patient",
                "birth_date": "1990-01-01",
                "phone": "0600000000",
                "address": "1 rue de Test",
                "insurance_number": "123456",
                "medical_history": "Aucun antécédent",
            },
        )

        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            patient = get_db().execute(
                "SELECT * FROM patients WHERE id = ?", (self.get_patient_id("patient@example.com"),)
            ).fetchone()
            self.assertEqual(patient["intake_status"], "pending")
            self.assertEqual(patient["phone"], "0600000000")

    def test_practitioner_can_validate_intake(self):
        patient_id = self.get_patient_id("patient@example.com")
        self.login("dr@example.com")
        response = self.client.post(f"/practitioner/patients/{patient_id}/validate")

        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            patient = get_db().execute(
                "SELECT * FROM patients WHERE id = ?", (patient_id,)
            ).fetchone()
            self.assertEqual(patient["intake_status"], "validated")

    def test_patient_can_upload_and_download_own_document(self):
        self.login("patient@example.com")
        response = self.client.post(
            "/patient/documents",
            data={"document": (io.BytesIO(b"doc-content"), "resultat.pdf")},
            content_type="multipart/form-data",
        )

        self.assertEqual(response.status_code, 302)
        with self.app.app_context():
            document = get_db().execute(
                "SELECT * FROM documents ORDER BY id DESC LIMIT 1"
            ).fetchone()
            document_id = document["id"]

        with self.client.get(f"/documents/{document_id}/download") as download:
            self.assertEqual(download.status_code, 200)
            self.assertEqual(download.data, b"doc-content")

    def test_patient_cannot_download_another_patients_document(self):
        self.login("other@example.com")
        self.client.post(
            "/patient/documents",
            data={"document": (io.BytesIO(b"secret"), "secret.pdf")},
            content_type="multipart/form-data",
        )
        with self.app.app_context():
            document_id = get_db().execute(
                "SELECT id FROM documents ORDER BY id DESC LIMIT 1"
            ).fetchone()["id"]

        self.client.post("/logout")
        self.login("patient@example.com")
        response = self.client.get(f"/documents/{document_id}/download")
        self.assertEqual(response.status_code, 403)

    def test_practitioner_can_control_document_sharing(self):
        patient_id = self.get_patient_id("patient@example.com")
        self.login("dr@example.com")
        self.client.post(
            f"/practitioner/patients/{patient_id}/documents",
            data={
                "category": "medical",
                "document": (io.BytesIO(b"private-note"), "note.pdf"),
            },
            content_type="multipart/form-data",
        )
        with self.app.app_context():
            document_id = get_db().execute(
                "SELECT id FROM documents ORDER BY id DESC LIMIT 1"
            ).fetchone()["id"]

        self.client.post("/logout")
        self.login("patient@example.com")
        self.assertEqual(self.client.get(f"/documents/{document_id}/download").status_code, 403)

        self.client.post("/logout")
        self.login("dr@example.com")
        with self.client.get(f"/documents/{document_id}/download") as response:
            self.assertEqual(response.status_code, 200)

    def test_role_based_access(self):
        self.login("patient@example.com")
        self.assertEqual(self.client.get("/practitioner").status_code, 403)

        self.client.post("/logout")
        response = self.client.get("/patient")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.headers["Location"])

    def test_messages_are_visible_to_practitioner(self):
        patient_id = self.get_patient_id("patient@example.com")
        self.login("patient@example.com")
        self.client.post("/patient/messages", data={"body": "Bonjour Docteur"})

        self.client.post("/logout")
        self.login("dr@example.com")
        response = self.client.get(f"/practitioner/patients/{patient_id}")
        self.assertIn("Bonjour Docteur", response.get_data(as_text=True))
    def test_portal_pages_render(self):
        self.assertEqual(self.client.get("/login").status_code, 200)
        self.assertEqual(self.client.get("/register").status_code, 200)

        self.login("patient@example.com")
        self.assertEqual(self.client.get("/patient").status_code, 200)
        self.assertEqual(self.client.get("/patient/intake").status_code, 200)

        self.client.post("/logout")
        self.login("dr@example.com")
        self.assertEqual(self.client.get("/practitioner").status_code, 200)
        patient_id = self.get_patient_id("patient@example.com")
        self.assertEqual(
            self.client.get(f"/practitioner/patients/{patient_id}").status_code, 200
        )


if __name__ == "__main__":
    unittest.main()
