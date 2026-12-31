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


class SQLiteCursor:
    """Exercise the transaction logic with SQLite's equivalent SQL syntax."""

    def __init__(self, connection):
        self.cursor = connection.cursor()

    def execute(self, statement, params=()):
        self.cursor.execute(statement.replace("%s", "?").replace(" FOR UPDATE", ""), params)

    @property
    def rowcount(self):
        return self.cursor.rowcount

    @property
    def lastrowid(self):
        return self.cursor.lastrowid

    def fetchone(self):
        row = self.cursor.fetchone()
        return dict(row) if row is not None else None

    def fetchall(self):
        return [dict(row) for row in self.cursor.fetchall()]


class ResearcherDirectoryTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.addCleanup(self.conn.close)
        self.conn.executescript("""
            PRAGMA foreign_keys = ON;
            CREATE TABLE RESEARCHER (
                r_id INTEGER PRIMARY KEY, r_name TEXT, email TEXT, institution TEXT
            );
            CREATE UNIQUE INDEX unique_email ON RESEARCHER (LOWER(TRIM(email)));
            CREATE TABLE PAPER (p_id INTEGER PRIMARY KEY, p_title TEXT);
            CREATE TABLE PROJECT (project_id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE AUTHORS (
                p_id INTEGER REFERENCES PAPER(p_id),
                r_id INTEGER REFERENCES RESEARCHER(r_id) ON DELETE CASCADE,
                author_order INTEGER
            );
            CREATE TABLE WORKS_ON (
                project_id INTEGER REFERENCES PROJECT(project_id),
                r_id INTEGER REFERENCES RESEARCHER(r_id) ON DELETE CASCADE
            );
            CREATE TABLE APP_USER (
                user_id INTEGER PRIMARY KEY, full_name TEXT,
                researcher_id INTEGER REFERENCES RESEARCHER(r_id) ON DELETE SET NULL
            );
            CREATE TABLE AUDIT_LOG (
                actor_user_id INTEGER, action TEXT, entity_type TEXT,
                entity_id INTEGER, old_values TEXT, new_values TEXT
            );
            INSERT INTO RESEARCHER VALUES (1, 'Alice', 'alice@example.org', 'Institute');
            INSERT INTO PAPER VALUES (2, 'Paper');
            INSERT INTO PROJECT VALUES (3, 'Project');
            INSERT INTO AUTHORS VALUES (2, 1, 1);
            INSERT INTO WORKS_ON VALUES (3, 1);
            INSERT INTO APP_USER VALUES (4, 'Alice Account', 1);
        """)

        def transaction(operation):
            self.conn.execute("BEGIN")
            try:
                result = operation(SQLiteCursor(self.conn))
                self.conn.commit()
                return result
            except Exception:
                self.conn.rollback()
                raise

        self.transaction = patch.object(db, "transaction", side_effect=transaction)
        self.actor = patch.object(auth, "require_actor", return_value={"user_id": 9, "role": "ADMIN"})
        self.transaction.start()
        self.actor.start()
        self.addCleanup(self.transaction.stop)
        self.addCleanup(self.actor.stop)

    def test_add_normalizes_and_rejects_duplicates(self):
        values = {"r_name": " Bob ", "email": " BOB@example.org ", "institution": " Lab "}
        researcher_id = workflow.admin_create_entity("RESEARCHER", values)
        row = self.conn.execute("SELECT * FROM RESEARCHER WHERE r_id = ?", (researcher_id,)).fetchone()
        self.assertEqual((row["r_name"], row["email"], row["institution"]),
                         ("Bob", "bob@example.org", "Lab"))
        with self.assertRaisesRegex(ValueError, "already exists"):
            workflow.admin_create_entity("RESEARCHER", values)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM AUDIT_LOG").fetchone()[0], 1)

    def test_removal_preserves_papers_projects_and_accounts(self):
        preview = workflow.admin_researcher_removal_preview(1)
        self.assertEqual([len(preview[key]) for key in ("papers", "projects", "accounts")], [1, 1, 1])
        workflow.admin_remove_researcher(1, preview)
        for table in ("RESEARCHER", "AUTHORS", "WORKS_ON"):
            self.assertEqual(self.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], 0)
        for table in ("PAPER", "PROJECT", "APP_USER"):
            self.assertEqual(self.conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0], 1)
        self.assertIsNone(self.conn.execute("SELECT researcher_id FROM APP_USER").fetchone()[0])
        self.assertEqual(self.conn.execute("SELECT action FROM AUDIT_LOG").fetchone()[0],
                         "RESEARCHER_DELETED")

    def test_changed_links_require_new_review(self):
        preview = workflow.admin_researcher_removal_preview(1)
        self.conn.execute("UPDATE AUTHORS SET author_order = 2 WHERE r_id = 1")
        self.conn.commit()
        with self.assertRaisesRegex(ValueError, "changed"):
            workflow.admin_remove_researcher(1, preview)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM RESEARCHER").fetchone()[0], 1)

    def test_audit_failure_rolls_back_removal(self):
        preview = workflow.admin_researcher_removal_preview(1)
        with patch.object(workflow, "_audit", side_effect=RuntimeError("audit failed")):
            with self.assertRaises(RuntimeError):
                workflow.admin_remove_researcher(1, preview)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM AUTHORS").fetchone()[0], 1)
        self.assertEqual(self.conn.execute("SELECT researcher_id FROM APP_USER").fetchone()[0], 1)


class ResearcherDirectoryPageTests(unittest.TestCase):
    def test_review_and_confirm_removal(self):
        directory = pd.DataFrame([{
            "r_id": 1, "r_name": "Alice", "email": "alice@example.org",
            "institution": "Institute", "paper_count": 1, "project_count": 0, "account_count": 0,
        }])
        preview = {
            "researcher": {"r_id": 1}, "papers": [{"p_title": "Paper"}],
            "projects": [], "accounts": [],
        }
        with patch.object(auth, "require_role"), patch.object(
            workflow, "list_admin_researchers", return_value=directory
        ), patch.object(workflow, "admin_researcher_removal_preview", return_value=preview), \
             patch.object(workflow, "admin_remove_researcher") as remove:
            app = AppTest.from_file(str(ROOT / "app/pages/12_Admin_Researchers.py")).run()
            next(button for button in app.button if button.label == "Review removal").click().run()
            self.assertTrue(next(button for button in app.button if button.label == "Remove researcher").disabled)
            next(box for box in app.checkbox if "understand" in box.label).check().run()
            next(button for button in app.button if button.label == "Remove researcher").click().run()
        self.assertFalse(app.exception, [str(error.value) for error in app.exception])
        remove.assert_called_once_with(1, preview)


if __name__ == "__main__":
    unittest.main()
