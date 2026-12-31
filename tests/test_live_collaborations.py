import sqlite3
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))

from collaboration_data import COLLABORATION_SQL
from insights import collaboration_figure


class LiveCollaborationTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.addCleanup(self.conn.close)
        self.conn.executescript("""
            CREATE TABLE RESEARCHER (r_id INTEGER, r_name TEXT, email TEXT, institution TEXT);
            CREATE TABLE PAPER (p_id INTEGER);
            CREATE TABLE PAPER_WORKFLOW (p_id INTEGER, status TEXT);
            CREATE TABLE AUTHORS (p_id INTEGER, r_id INTEGER);
            CREATE TABLE HAS_TOPIC (p_id INTEGER, t_id INTEGER);
            CREATE TABLE TOPIC (t_id INTEGER, t_name TEXT);
            INSERT INTO RESEARCHER VALUES
                (1, 'Alice', 'a@example.org', 'A'),
                (2, 'Bob', 'b@example.org', 'B'),
                (3, 'Carol', 'c@example.org', 'C');
            INSERT INTO PAPER VALUES (1), (2), (3);
            INSERT INTO PAPER_WORKFLOW VALUES (3, 'PENDING');
            INSERT INTO AUTHORS VALUES (1, 1), (2, 2), (3, 1), (3, 3);
            INSERT INTO TOPIC VALUES (1, 'AI'), (2, 'Vision');
            INSERT INTO HAS_TOPIC VALUES (1, 1), (1, 2), (2, 1), (2, 2);
        """)

    def pairs(self, researcher=None):
        # SQLite supports the same relational query with a different
        # GROUP_CONCAT spelling. MySQL supplies the ordered separator.
        sql = COLLABORATION_SQL.replace(
            "GROUP_CONCAT(DISTINCT a.t_name ORDER BY a.t_name SEPARATOR ', ')",
            "GROUP_CONCAT(DISTINCT a.t_name)",
        ).replace("%s", "?")
        return [dict(row) for row in self.conn.execute(sql, (researcher,) * 3)]

    def test_changes_are_reflected_without_restarting(self):
        first = self.pairs()
        self.assertEqual([(r["r1_id"], r["r2_id"], r["already_coauthored"])
                          for r in first], [(1, 2, 0)])
        self.conn.execute("INSERT INTO AUTHORS VALUES (1, 2)")
        self.conn.execute("UPDATE PAPER_WORKFLOW SET status = 'APPROVED' WHERE p_id = 3")
        self.conn.execute("UPDATE RESEARCHER SET r_name = 'Caroline' WHERE r_id = 3")
        updated = {(r["r1_id"], r["r2_id"]): r for r in self.pairs()}
        self.assertEqual(updated[(1, 2)]["already_coauthored"], 1)
        self.assertEqual(updated[(1, 3)]["shared_topic_count"], 0)
        self.assertEqual(updated[(1, 3)]["already_coauthored"], 1)
        self.assertEqual(updated[(1, 3)]["r2_name"], "Caroline")
        self.assertEqual(len(self.pairs(3)), 1)
        self.conn.execute("DELETE FROM AUTHORS WHERE p_id = 3 AND r_id = 3")
        self.assertEqual(self.pairs(3), [])

    def test_graph_includes_approved_authors_without_edges(self):
        figure, nodes, edges, truncated = collaboration_figure(
            [], all_researchers=[{"r_id": 3, "r_name": "Carol", "email": "c@example.org"}]
        )
        self.assertEqual((nodes, edges, truncated), (1, 0, False))
        self.assertIn("Carol", list(figure.data[-1].text))


if __name__ == "__main__":
    unittest.main()
