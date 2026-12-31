import sqlite3
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

import auth
import db
import workflow


class Cursor:
    def __init__(self, connection):
        self.cursor = connection.cursor()

    def execute(self, statement, params=()):
        self.cursor.execute(statement.replace("%s", "?").replace(" FOR UPDATE", ""), params)

    def fetchone(self):
        row = self.cursor.fetchone()
        return dict(row) if row is not None else None

    @property
    def rowcount(self):
        return self.cursor.rowcount


class AdminRemovalTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.addCleanup(self.conn.close)
        self.conn.executescript("""
            PRAGMA foreign_keys = ON;
            CREATE TABLE PAPER (p_id INTEGER PRIMARY KEY, p_title TEXT, pub_year INTEGER);
            CREATE TABLE PAPER_WORKFLOW (p_id INTEGER REFERENCES PAPER ON DELETE CASCADE, status TEXT);
            CREATE TABLE PAPER_INGESTION (p_id INTEGER REFERENCES PAPER ON DELETE CASCADE, storage_key TEXT);
            CREATE TABLE AUTHORS (p_id INTEGER REFERENCES PAPER ON DELETE CASCADE);
            CREATE TABLE HAS_TOPIC (p_id INTEGER REFERENCES PAPER ON DELETE CASCADE);
            CREATE TABLE HAS_KEYWORD (p_id INTEGER REFERENCES PAPER ON DELETE CASCADE);
            CREATE TABLE CITES (
                citing_p_id INTEGER REFERENCES PAPER ON DELETE CASCADE,
                cited_p_id INTEGER REFERENCES PAPER ON DELETE CASCADE
            );
            CREATE TABLE PUBLICATION_REVIEW (p_id INTEGER REFERENCES PAPER ON DELETE CASCADE);
            CREATE TABLE PROJECT (project_id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE WORKS_ON (project_id INTEGER REFERENCES PROJECT ON DELETE CASCADE);
            CREATE TABLE USES (project_id INTEGER REFERENCES PROJECT ON DELETE CASCADE);
            CREATE TABLE PROJECT_OWNERSHIP (project_id INTEGER REFERENCES PROJECT ON DELETE CASCADE);
            CREATE TABLE AUDIT_LOG (
                actor_user_id INTEGER, action TEXT, entity_type TEXT, entity_id INTEGER,
                old_values TEXT, new_values TEXT
            );
            INSERT INTO PAPER VALUES (1, 'First', 2024), (2, 'Second', 2023);
            INSERT INTO PAPER_WORKFLOW VALUES (1, 'APPROVED');
            INSERT INTO PAPER_INGESTION VALUES (1, 'upload.pdf');
            INSERT INTO AUTHORS VALUES (1);
            INSERT INTO HAS_TOPIC VALUES (1);
            INSERT INTO HAS_KEYWORD VALUES (1);
            INSERT INTO CITES VALUES (2, 1);
            INSERT INTO PUBLICATION_REVIEW VALUES (1);
            INSERT INTO PROJECT VALUES (3, 'Project');
            INSERT INTO WORKS_ON VALUES (3);
            INSERT INTO USES VALUES (3);
            INSERT INTO PROJECT_OWNERSHIP VALUES (3);
        """)

        def transaction(operation):
            self.conn.execute("BEGIN")
            try:
                result = operation(Cursor(self.conn))
                self.conn.commit()
                return result
            except Exception:
                self.conn.rollback()
                raise

        transaction_patch = patch.object(db, "transaction", side_effect=transaction)
        actor_patch = patch.object(auth, "require_actor", return_value={"user_id": 9, "role": "ADMIN"})
        transaction_patch.start()
        actor_patch.start()
        self.addCleanup(transaction_patch.stop)
        self.addCleanup(actor_patch.stop)

    def test_paper_removal_commits_before_pdf_cleanup(self):
        preview = workflow.admin_removal_preview("PAPER", 1)
        self.assertEqual([preview[k] for k in ("authors", "topics", "keywords", "citations", "reviews")],
                         [1, 1, 1, 1, 1])

        def cleanup(key):
            self.assertEqual(key, "upload.pdf")
            self.assertFalse(self.conn.in_transaction)
            self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM PAPER WHERE p_id=1").fetchone()[0], 0)

        with patch.object(workflow.paper_storage, "delete_pdf", side_effect=cleanup) as delete:
            result = workflow.admin_remove_record("PAPER", 1, preview)
        delete.assert_called_once_with("upload.pdf")
        self.assertIsNone(result["cleanup_pending"])
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM PAPER").fetchone()[0], 1)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM CITES").fetchone()[0], 0)
        self.assertEqual(self.conn.execute("SELECT action FROM AUDIT_LOG").fetchone()[0], "PAPER_DELETED")

    def test_project_removal_and_stale_preview(self):
        preview = workflow.admin_removal_preview("PROJECT", 3)
        self.conn.execute("INSERT INTO WORKS_ON VALUES (3)")
        self.conn.commit()
        with self.assertRaisesRegex(ValueError, "changed"):
            workflow.admin_remove_record("PROJECT", 3, preview)
        preview = workflow.admin_removal_preview("PROJECT", 3)
        workflow.admin_remove_record("PROJECT", 3, preview)
        for table in ("PROJECT", "WORKS_ON", "USES", "PROJECT_OWNERSHIP"):
            self.assertEqual(self.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], 0)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM PAPER").fetchone()[0], 2)

    def test_audit_failure_keeps_paper_and_pdf(self):
        preview = workflow.admin_removal_preview("PAPER", 1)
        with patch.object(workflow, "_audit", side_effect=RuntimeError("failed")), \
             patch.object(workflow.paper_storage, "delete_pdf") as delete:
            with self.assertRaises(RuntimeError):
                workflow.admin_remove_record("PAPER", 1, preview)
        delete.assert_not_called()
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM PAPER WHERE p_id=1").fetchone()[0], 1)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM AUTHORS").fetchone()[0], 1)

    def test_pdf_cleanup_failure_is_reported_after_commit(self):
        preview = workflow.admin_removal_preview("PAPER", 1)
        with patch.object(workflow.paper_storage, "delete_pdf", side_effect=OSError("unavailable")):
            result = workflow.admin_remove_record("PAPER", 1, preview)
        self.assertEqual(result["cleanup_pending"], "upload.pdf")
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM PAPER WHERE p_id=1").fetchone()[0], 0)

    def test_unknown_entity_is_rejected(self):
        with self.assertRaises(ValueError):
            workflow.admin_removal_preview("OTHER", 1)


class AdminRemovalPageTests(unittest.TestCase):
    def test_review_and_confirm(self):
        papers = pd.DataFrame([{"p_id": 1, "p_title": "First", "status": "APPROVED"}])
        projects = pd.DataFrame([{"project_id": 3, "name": "Project"}])
        preview = {
            "p_id": 1, "p_title": "First", "pub_year": 2024, "status": "APPROVED",
            "storage_key": None, "authors": 1, "topics": 0, "keywords": 0,
            "citations": 0, "reviews": 0,
        }
        with patch.object(auth, "require_role"), \
             patch.object(workflow, "admin_list_publications", return_value=papers), \
             patch.object(workflow, "list_projects", return_value=projects), \
             patch.object(workflow, "admin_removal_preview", return_value=preview), \
             patch.object(workflow, "admin_remove_record", return_value={"cleanup_pending": None}) as remove:
            app = AppTest.from_file(str(ROOT / "app/pages/13_Admin_Removal.py")).run()
            next(b for b in app.button if b.key == "paper_review_removal").click().run()
            self.assertTrue(next(b for b in app.button if b.key == "paper_remove_permanently").disabled)
            next(c for c in app.checkbox if c.key.startswith("paper_removal_confirm")).check().run()
            next(b for b in app.button if b.key == "paper_remove_permanently").click().run()
        self.assertFalse(app.exception, [str(error.value) for error in app.exception])
        remove.assert_called_once_with("PAPER", 1, preview)


if __name__ == "__main__":
    unittest.main()
