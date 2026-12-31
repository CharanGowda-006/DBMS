-- Optional, additive synthetic fixture for demonstrating conference charts.
-- Safe to re-run: marked demo papers are inserted only once.
-- Requires the canonical schema, seed data, and visibility views.

USE research_collaboration_db;

DROP TEMPORARY TABLE IF EXISTS demo_conference_papers;
CREATE TEMPORARY TABLE demo_conference_papers (
    demo_no TINYINT UNSIGNED NOT NULL PRIMARY KEY,
    p_title VARCHAR(500) NOT NULL,
    pub_year SMALLINT UNSIGNED NOT NULL,
    conference_name VARCHAR(255) NOT NULL
) ENGINE=InnoDB;

INSERT INTO demo_conference_papers
    (demo_no, p_title, pub_year, conference_name)
VALUES
    (1, '[DEMO] Conference distribution paper 01 - Adaptive Learning Models', 2024,
        'International Conference on Machine Learning'),
    (2, '[DEMO] Conference distribution paper 02 - Efficient Neural Training', 2024,
        'International Conference on Machine Learning'),
    (3, '[DEMO] Conference distribution paper 03 - Interpretable Predictions', 2024,
        'International Conference on Machine Learning'),
    (4, '[DEMO] Conference distribution paper 04 - Learning from Few Examples', 2024,
        'International Conference on Machine Learning'),
    (5, '[DEMO] Conference distribution paper 05 - Robust Model Evaluation', 2024,
        'International Conference on Machine Learning'),
    (6, '[DEMO] Conference distribution paper 06 - Distributed Optimization', 2024,
        'International Conference on Machine Learning'),
    (7, '[DEMO] Conference distribution paper 07 - Responsible Machine Learning', 2024,
        'International Conference on Machine Learning'),
    (8, '[DEMO] Conference distribution paper 08 - Models for Changing Data', 2024,
        'International Conference on Machine Learning'),
    (9, '[DEMO] Conference distribution paper 09 - Visual Recognition Benchmarks', 2025,
        'IEEE Conference on Computer Vision'),
    (10, '[DEMO] Conference distribution paper 10 - Compact Vision Networks', 2025,
        'IEEE Conference on Computer Vision'),
    (11, '[DEMO] Conference distribution paper 11 - Object Tracking Methods', 2025,
        'IEEE Conference on Computer Vision'),
    (12, '[DEMO] Conference distribution paper 12 - Image Segmentation Study', 2025,
        'IEEE Conference on Computer Vision'),
    (13, '[DEMO] Conference distribution paper 13 - Visual Quality Measures', 2025,
        'IEEE Conference on Computer Vision'),
    (14, '[DEMO] Conference distribution paper 14 - Data Quality Analysis', 2025,
        'International Conference on Data Science'),
    (15, '[DEMO] Conference distribution paper 15 - Reproducible Data Pipelines', 2025,
        'International Conference on Data Science');

START TRANSACTION;

INSERT INTO PAPER (p_title, abstract, pub_year, c_id)
SELECT
    demo.p_title,
    'Synthetic demonstration record. This is not a real publication.',
    demo.pub_year,
    conference.c_id
FROM demo_conference_papers AS demo
JOIN CONFERENCE AS conference
    ON conference.c_name = demo.conference_name
WHERE NOT EXISTS (
    SELECT 1
    FROM PAPER AS existing
    WHERE existing.p_title = demo.p_title
);

COMMIT;

SELECT COUNT(*) AS synthetic_demo_papers
FROM PAPER
WHERE p_title LIKE '[DEMO] Conference distribution paper %';

SELECT c_name, paper_count AS approved_publications
FROM v_papers_per_conference
WHERE c_id IS NOT NULL
ORDER BY paper_count DESC, c_name;
