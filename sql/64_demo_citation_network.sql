-- Optional, additive synthetic fixture for exercising citation visualizations.
-- Safe to re-run: marked demo papers and citation links are inserted only once.
-- Requires the canonical schema and seed data. No existing records are changed.

USE research_collaboration_db;

DROP TEMPORARY TABLE IF EXISTS demo_citation_papers;
CREATE TEMPORARY TABLE demo_citation_papers (
    demo_no TINYINT UNSIGNED NOT NULL PRIMARY KEY,
    p_title VARCHAR(255) NOT NULL,
    pub_year SMALLINT UNSIGNED NOT NULL
) ENGINE=InnoDB;

INSERT INTO demo_citation_papers (demo_no, p_title, pub_year) VALUES
(1, '[DEMO] Citation network paper 01 - Foundational Graph Models', 2006),
(2, '[DEMO] Citation network paper 02 - Ranking Research Documents', 2007),
(3, '[DEMO] Citation network paper 03 - Link Analysis Methods', 2008),
(4, '[DEMO] Citation network paper 04 - Community Detection', 2009),
(5, '[DEMO] Citation network paper 05 - Topic-Aware Retrieval', 2010),
(6, '[DEMO] Citation network paper 06 - Network Embeddings', 2011),
(7, '[DEMO] Citation network paper 07 - Scholarly Knowledge Graphs', 2012),
(8, '[DEMO] Citation network paper 08 - Influence Measurement', 2013),
(9, '[DEMO] Citation network paper 09 - Temporal Graph Analysis', 2014),
(10, '[DEMO] Citation network paper 10 - Collaborative Filtering', 2015),
(11, '[DEMO] Citation network paper 11 - Graph Representation Learning', 2016),
(12, '[DEMO] Citation network paper 12 - Research Trend Discovery', 2017),
(13, '[DEMO] Citation network paper 13 - Heterogeneous Networks', 2018),
(14, '[DEMO] Citation network paper 14 - Explainable Recommendations', 2019),
(15, '[DEMO] Citation network paper 15 - Scalable Citation Search', 2020),
(16, '[DEMO] Citation network paper 16 - Cross-Domain Discovery', 2021),
(17, '[DEMO] Citation network paper 17 - Robust Network Metrics', 2022),
(18, '[DEMO] Citation network paper 18 - Interactive Literature Maps', 2023);

DROP TEMPORARY TABLE IF EXISTS demo_citation_target_papers;
CREATE TEMPORARY TABLE demo_citation_target_papers LIKE demo_citation_papers;
INSERT INTO demo_citation_target_papers
SELECT demo_no, p_title, pub_year
FROM demo_citation_papers;

DROP TEMPORARY TABLE IF EXISTS demo_citation_edges;
CREATE TEMPORARY TABLE demo_citation_edges (
    citing_title VARCHAR(255) NOT NULL,
    cited_title VARCHAR(255) NOT NULL,
    PRIMARY KEY (citing_title, cited_title)
) ENGINE=InnoDB;

INSERT INTO demo_citation_edges (citing_title, cited_title)
SELECT citing.p_title, cited.p_title
FROM demo_citation_papers AS citing
JOIN demo_citation_target_papers AS cited
    ON cited.demo_no = citing.demo_no - 1
WHERE citing.demo_no >= 2;

INSERT INTO demo_citation_edges (citing_title, cited_title)
SELECT citing.p_title, cited.p_title
FROM demo_citation_papers AS citing
JOIN demo_citation_target_papers AS cited
    ON cited.demo_no = citing.demo_no - 2
WHERE citing.demo_no >= 3;

INSERT INTO demo_citation_edges (citing_title, cited_title)
SELECT citing.p_title, cited.p_title
FROM demo_citation_papers AS citing
JOIN demo_citation_target_papers AS cited
    ON cited.demo_no = citing.demo_no - 5
WHERE citing.demo_no >= 6;

INSERT INTO demo_citation_edges (citing_title, cited_title)
VALUES (
    '[DEMO] Citation network paper 18 - Interactive Literature Maps',
    '[DEMO] Citation network paper 01 - Foundational Graph Models'
);

INSERT INTO demo_citation_edges (citing_title, cited_title)
VALUES
    ('Deep Learning for Image Classification',
     '[DEMO] Citation network paper 03 - Link Analysis Methods'),
    ('Deep Learning for Image Classification',
     '[DEMO] Citation network paper 07 - Scholarly Knowledge Graphs'),
    ('Convolutional Neural Networks for Object Detection',
     '[DEMO] Citation network paper 05 - Topic-Aware Retrieval'),
    ('Convolutional Neural Networks for Object Detection',
     '[DEMO] Citation network paper 08 - Influence Measurement'),
    ('Natural Language Processing Using Transformers',
     '[DEMO] Citation network paper 06 - Network Embeddings'),
    ('Natural Language Processing Using Transformers',
     '[DEMO] Citation network paper 10 - Collaborative Filtering'),
    ('Applications of Machine Learning in Healthcare',
     '[DEMO] Citation network paper 04 - Community Detection'),
    ('Applications of Machine Learning in Healthcare',
     '[DEMO] Citation network paper 11 - Graph Representation Learning'),
    ('Advanced Image Recognition Using Deep Learning',
     '[DEMO] Citation network paper 08 - Influence Measurement'),
    ('Advanced Image Recognition Using Deep Learning',
     '[DEMO] Citation network paper 12 - Research Trend Discovery'),
    ('Transformer-Based Text Classification',
     '[DEMO] Citation network paper 10 - Collaborative Filtering'),
    ('Transformer-Based Text Classification',
     '[DEMO] Citation network paper 14 - Explainable Recommendations');

START TRANSACTION;

INSERT INTO PAPER (p_title, abstract, pub_year, c_id)
SELECT
    demo.p_title,
    'Synthetic demonstration record. This is not a real publication.',
    demo.pub_year,
    NULL
FROM demo_citation_papers AS demo
WHERE NOT EXISTS (
    SELECT 1
    FROM PAPER AS existing
    WHERE existing.p_title = demo.p_title
);

INSERT INTO CITES (citing_p_id, cited_p_id)
SELECT citing.p_id, cited.p_id
FROM demo_citation_edges AS edge
JOIN PAPER AS citing ON citing.p_title = edge.citing_title
JOIN PAPER AS cited ON cited.p_title = edge.cited_title
WHERE citing.p_id <> cited.p_id
  AND NOT EXISTS (
      SELECT 1
      FROM CITES AS existing
      WHERE existing.citing_p_id = citing.p_id
        AND existing.cited_p_id = cited.p_id
  );

COMMIT;

SELECT COUNT(*) AS synthetic_demo_papers
FROM PAPER
WHERE p_title LIKE '[DEMO] Citation network paper %';

SELECT COUNT(*) AS citation_links_between_demo_papers
FROM CITES AS citation
JOIN PAPER AS citing ON citing.p_id = citation.citing_p_id
JOIN PAPER AS cited ON cited.p_id = citation.cited_p_id
WHERE citing.p_title LIKE '[DEMO] Citation network paper %'
  AND cited.p_title LIKE '[DEMO] Citation network paper %';
