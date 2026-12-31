"""Live collaboration pairs derived from approved publications."""

import db


# Potential partners share at least two topics. Actual coauthors are included
# even when their papers have no topics or their other interests differ.
COLLABORATION_SQL = """
WITH approved_authors AS (
    SELECT DISTINCT a.p_id, a.r_id
    FROM AUTHORS a
    JOIN PAPER p ON p.p_id = a.p_id
    LEFT JOIN PAPER_WORKFLOW w ON w.p_id = p.p_id
    WHERE COALESCE(w.status, 'APPROVED') = 'APPROVED'
), researcher_topics AS (
    SELECT DISTINCT a.r_id, ht.t_id, t.t_name
    FROM approved_authors a
    JOIN HAS_TOPIC ht ON ht.p_id = a.p_id
    JOIN TOPIC t ON t.t_id = ht.t_id
), shared_topics AS (
    SELECT a.r_id AS r1_id, b.r_id AS r2_id,
           COUNT(DISTINCT a.t_id) AS shared_topic_count,
           GROUP_CONCAT(DISTINCT a.t_name ORDER BY a.t_name SEPARATOR ', ') AS shared_topics
    FROM researcher_topics a
    JOIN researcher_topics b ON a.t_id = b.t_id AND a.r_id < b.r_id
    GROUP BY a.r_id, b.r_id
), coauthors AS (
    SELECT DISTINCT a.r_id AS r1_id, b.r_id AS r2_id
    FROM approved_authors a
    JOIN approved_authors b ON a.p_id = b.p_id AND a.r_id < b.r_id
), collaboration_pairs AS (
    SELECT r1_id, r2_id FROM shared_topics WHERE shared_topic_count >= 2
    UNION
    SELECT r1_id, r2_id FROM coauthors
)
SELECT c.r1_id, r1.r_name AS r1_name, r1.email AS r1_email,
       r1.institution AS r1_institution,
       c.r2_id, r2.r_name AS r2_name, r2.email AS r2_email,
       r2.institution AS r2_institution,
       COALESCE(s.shared_topic_count, 0) AS shared_topic_count,
       COALESCE(s.shared_topics, '') AS shared_topics,
       CASE WHEN ca.r1_id IS NULL THEN 0 ELSE 1 END AS already_coauthored
FROM collaboration_pairs c
JOIN RESEARCHER r1 ON r1.r_id = c.r1_id
JOIN RESEARCHER r2 ON r2.r_id = c.r2_id
LEFT JOIN shared_topics s ON s.r1_id = c.r1_id AND s.r2_id = c.r2_id
LEFT JOIN coauthors ca ON ca.r1_id = c.r1_id AND ca.r2_id = c.r2_id
WHERE (%s IS NULL OR c.r1_id = %s OR c.r2_id = %s)
ORDER BY already_coauthored, shared_topic_count DESC, r1_name, r2_name
"""


def load_collaborations(researcher_id=None):
    return db.query(
        COLLABORATION_SQL, (researcher_id, researcher_id, researcher_id)
    ).to_dict("records")
