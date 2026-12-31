# SQL Script Execution Guide

This document lists all database migration, schema definition, view generation, and stored procedure scripts in their strict execution order.

---

## Current Project Layout

- `app/` contains the Streamlit application.
- `sql/` contains the canonical schema, seed data, verification script, views, and stored procedures used by the dashboard.
- `basicSQL/` contains the earlier, staged SQL scripts (`RC_*.sql`) for creating and populating the basic relational model.
- The root-level `schema.sql` and `seed.sql` are byte-for-byte copies of `sql/schema.sql` and `sql/seed.sql`. Use the `sql/` paths below as the single documented source of truth.

For running the dashboard, use the `sql/` pipeline below. Do not mix it with `basicSQL/`: both sets create/populate the same database objects, and applying both can cause duplicate tables, triggers, or indexes.

The `basicSQL/` scripts are intended as an alternative introductory walkthrough. If you use that walkthrough, run them in this order:

1. `basicSQL/RC_schema.sql` — create the database and core entity tables.
2. `basicSQL/RC_populateDB.sql` — insert entity records.
3. `basicSQL/RC_relationship.sql` — create relationship tables and self-citation triggers.
4. `basicSQL/RC_populateRTable.sql` — populate relationship tables.
5. `basicSQL/RC_indices.sql` — add indexes and inspect foreign-key metadata.

Run the `basicSQL/` scripts in a MySQL client that supports `DELIMITER` directives (such as MySQL Workbench). The helper `run_sql.py` splits input on semicolons and is not suitable for scripts containing trigger or procedure bodies.

---

## Script Execution Order

| Step | Script File | Purpose | Output Artifacts / Objects Created |
|---|---|---|---|
| **1** | `sql/schema.sql` | DDL for core tables, indexes, foreign keys, triggers | 13 tables, primary/foreign keys, indexes, triggers |
| **2** | `sql/seed.sql` | Canonical database population | Initial 99 rows across all 13 tables |
| **3** | `sql/00_verify.sql` | Verification tests, row count checks, trigger integrity checks | Console report; verifies Error 1644 on self-citation |
| **4** | `sql/10_collab.sql` | Collaboration discovery view | `v_collaborators` |
| **5** | `sql/20_sim_parts.sql` | Isolated Jaccard similarity views for topics & keywords | `v_paper_topic_sim`, `v_paper_keyword_sim` |
| **6** | `sql/21_sim_final.sql` | Weighted composite publication similarity view | `v_paper_similarity` |
| **7** | `sql/30_citations.sql` | Recursive CTE citation traversal procedure with cycle guard | `sp_citations(start_p_id, direction, max_depth)` |
| **8** | `sql/40_search.sql` | Unified cross-entity search procedure | `sp_search(term)` |
| **9** | `sql/50_projects_analytics.sql` | Analytical aggregation views & project resource sharing views | `v_project_team`, `v_project_datasets`, `v_projects_shared`, `v_papers_per_conference`, `v_papers_per_year`, `v_papers_per_topic` |
| **10** | `sql/60_auth_rbac.sql` | Additive authentication and approval tables | Accounts, ownership, workflow, reviews, audit |
| **11** | `sql/61_visibility_views.sql` | Approved-only public discovery objects | Filtered views, `sp_search`, `sp_citations` |
| **12** | `sql/62_researcher_email_unique.sql` | Concurrent-safe normalized researcher email uniqueness | Functional unique index |
| **13** | `sql/63_paper_ingestion.sql` | Add storage for reviewed paper-import metadata | `PAPER_INGESTION` |
| **Optional** | `sql/64_demo_citation_network.sql` | Add a clearly labeled synthetic citation graph | 18 demo papers, 47 demo-to-demo links, 12 links from seeded papers |
| **Optional** | `sql/65_demo_conference_distribution.sql` | Add varied synthetic conference counts for chart demonstrations | 15 demo papers distributed across the three seeded conferences |

---

## Detailed Script Descriptions

### 1. `sql/schema.sql`
Defines the complete database DDL, including table definitions (`RESEARCHER`, `CONFERENCE`, `PAPER`, `TOPIC`, `KEYWORD`, `PROJECT`, `DATASET`, `AUTHORS`, `CITES`, `HAS_TOPIC`, `HAS_KEYWORD`, `WORKS_ON`, `USES`), check constraints, composite primary keys, foreign key cascade actions, and before-insert/before-update triggers.

### 2. `sql/seed.sql`
Populates all tables with curated academic data representing real-world papers, authors, conferences (e.g. ICML, IEEE CV), topics, keywords, and citation structures. Re-running this dump is not a general-purpose reset operation; apply it to a newly created schema or a database prepared for the seed data.

### 3. `sql/10_collab.sql`
Computes researcher pairs who share at least 2 distinct topics across papers they authored.
- Prevents duplicates and reflexive pairs via `r1_id < r2_id`.
- Flags whether the researchers have already co-authored papers using `already_coauthored = 1`.

### 4. `sql/20_sim_parts.sql` & `sql/21_sim_final.sql`
Calculates set-theoretic Jaccard similarity:
$$\text{Jaccard}(A, B) = \frac{|A \cap B|}{|A \cup B|} = \frac{|A \cap B|}{|A| + |B| - |A \cap B|}$$
- Computes topic similarity and keyword similarity in independent views to avoid Cartesian fan-out.
- Weights: $w_t = 0.4$ (topic overlap), $w_k = 0.6$ (keyword overlap).
- Classifies overlap bands: $\ge 0.6$ ("High potential overlap"), $\ge 0.3$ ("Moderate potential overlap"), else ("Low potential overlap").

### 5. `sql/30_citations.sql`
Implements recursive common table expressions (CTEs) traversing multi-level citation pathways in both `forward` (papers cited) and `reverse` (papers citing) directions.
- Carries path string `,id1,id2,id3,` to detect cycles and prevent infinite loops.
- Enforces depth capping with default depth 5.

### 6. `sql/40_search.sql`
Executes single-term cross-entity search returning standardized `(result_type, ref_id, label, detail)` tuples across papers, researchers, conferences, projects, and datasets.

### 7. `sql/50_projects_analytics.sql`
Supplies aggregated metrics for dashboard charting, including publications per conference (handling conferences with 0 papers and unassigned papers), publications per year, and cross-project personnel/dataset sharing.

### 8. `sql/60_auth_rbac.sql`, `sql/61_visibility_views.sql`, and `sql/62_researcher_email_unique.sql`
These are additive upgrade migrations. Existing databases must not rerun `schema.sql` or `seed.sql`; back up first, then execute:

```powershell
mysql -u root -p -e "SOURCE sql/60_auth_rbac.sql"
mysql -u root -p -e "SOURCE sql/61_visibility_views.sql"
mysql -u root -p -e "SOURCE sql/62_researcher_email_unique.sql"
```

Before applying the third migration, run its documented duplicate-check query and resolve any normalized duplicate researcher emails manually. It adds a functional unique index only. `PAPER_WORKFLOW` stores new publication states. A paper with no row is a legacy APPROVED paper; no owner is fabricated for legacy records. The second migration filters non-approved records out of public search, citation traversal, collaboration, similarity, and publication analytics.

### 9. `sql/63_paper_ingestion.sql`
Adds the `PAPER_INGESTION` table for reviewed import metadata and private PDF storage references. It does not modify existing papers or workflow records.

Create the initial administrator only after these migrations:

```powershell
python -m app.bootstrap_admin
```

### Optional citation graph fixture

After loading the canonical seed and applying the visibility migrations, you can run `sql/64_demo_citation_network.sql` in MySQL Workbench to populate the citation explorer with a larger branching network. It adds 18 clearly marked synthetic papers and citation links without deleting or updating existing records. It is safe to run again; existing demo papers and edges are skipped. Synthetic papers have no authors and are visible as approved legacy records under the existing visibility rules.

This fixture is only for demonstrating graph navigation; its publication titles and citation relationships are generated examples, not bibliographic facts. Do not mix it into the canonical `sql/seed.sql`.

### Optional conference chart fixture

After loading the canonical seed and applying the visibility migrations, run `sql/65_demo_conference_distribution.sql` in MySQL Workbench to make the Overview conference chart more illustrative. It adds 8, 5, and 2 synthetic papers to the three seeded conferences, respectively; with the original seed records, the resulting counts are 10, 7, and 4. Every inserted title is prefixed with `[DEMO]`. The script is additive and safe to rerun; it does not change existing records. Do not mix it into the canonical `sql/seed.sql`.

It prompts for an administrator name, email, and hidden password and cannot create a second administrator.
