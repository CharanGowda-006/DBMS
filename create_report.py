import sys
from pathlib import Path
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT

def add_heading(doc, text, level=1):
    heading = doc.add_heading(text, level=level)
    return heading

def add_paragraph(doc, text, style=None):
    p = doc.add_paragraph(text)
    if style:
        p.style = style
    return p

def main():
    doc = Document()
    # Title
    title = doc.add_heading('Research Media Database Project Report', 0)
    title.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
    doc.add_paragraph('')
    # Project Overview
    add_heading(doc, '1. Project Overview', level=1)
    add_paragraph(doc, "This project implements a research collaboration database (RCDB) to manage researchers, papers, conferences, topics, keywords, datasets, and projects. The system provides a MySQL backend with stored procedures, views, and triggers, and a Streamlit multi‑page dashboard for interactive exploration and data entry.")
    # Database Design
    add_heading(doc, '2. Database Design', level=1)
    add_paragraph(doc, "The schema consists of 13 tables, including RESEARCHER, PAPER, CONFERENCE, TOPIC, KEYWORD, DATASET, PROJECT, and junction tables (AUTHORS, HAS_TOPIC, HAS_KEYWORD, etc.). Key constraints include primary keys, foreign keys, a UNIQUE constraint on RESEARCHER.email, and triggers to prevent self‑citation updates.")
    add_paragraph(doc, "The following views and stored procedures are provided:")
    add_paragraph(doc, "• Views: v_collaborators, v_paper_topic_sim, v_paper_keyword_sim, v_paper_similarity, project analytics views, etc.")
    add_paragraph(doc, "• Stored Procedures: sp_citations (recursive citation traversal), sp_search (full‑text paper search), sp_insert_paper (atomic insertion of paper with authors, topics, keywords), and others.")
    # Data Loading
    add_heading(doc, '3. Data Loading & Seed Data', level=1)
    add_paragraph(doc, "Initial seed data (99 rows) is loaded via the provided SQL scripts in the `sql/` directory. The `run_sql.py` helper can be used to execute these scripts against a local MySQL 8.0 instance.")
    # Application UI
    add_heading(doc, '4. Streamlit Application UI', level=1)
    add_paragraph(doc, "The dashboard is built with Streamlit (v1.67.0) and provides the following pages:")
    add_paragraph(doc, "1️⃣ Home – overview and KPIs\n2️⃣ Overview – paper statistics and visualizations\n3️⃣ Search – full‑text search of papers\n4️⃣ Citations – recursive citation network explorer\n5️⃣ Projects – project‑team and dataset view\n6️⃣ Add Basic – forms for core entities (researcher, conference, topic, keyword, dataset, project)\n7️⃣ Add Paper – transactional paper registration with author order, topics, and keywords.")
    add_paragraph(doc, "All pages share a consistent dark‑navy sidebar style, blue gradient hero header, and styled KPI cards.")
    # Testing
    add_heading(doc, '5. Testing', level=1)
    add_paragraph(doc, "An 18‑case test matrix validates table counts, unique constraints, trigger behavior, stored procedure correctness, and UI edge cases. All tests pass (18/18). Test scripts are located in the `tests/` directory.")
    # Deployment
    add_heading(doc, '6. Deployment Instructions', level=1)
    add_paragraph(doc, "1. Ensure MySQL 8.0 is installed (default path: `C:\\Program Files\\MySQL\\MySQL Server 8.0\\bin`).\n2. Create the database and import the schema using `run_sql.py` or `mysqldump` scripts.\n3. Set the database password in `.env` (`DB_PASSWORD=Charan@123`).\n4. Install Python dependencies: `pip install -r requirements.txt`.\n5. Launch the Streamlit app (outside sandbox): `python -m streamlit run app/Home.py --server.headless=true`.\n6. Access the UI at `http://localhost:8501`.")
    # Limitations
    add_heading(doc, '7. Known Limitations', level=1)
    add_paragraph(doc, "- The current implementation assumes a single MySQL instance running locally.\n- No authentication or role‑based access control is enforced in the UI.\n- Large citation graphs may be slow beyond depth 6.")
    # Future Work
    add_heading(doc, '8. Future Work', level=1)
    add_paragraph(doc, "• Add user authentication and permission layers.\n• Implement pagination and caching for large result sets.\n• Extend the citation explorer with graph visualizations using PyVis or D3.\n• Deploy to a cloud platform (e.g., Cloud Run) with managed MySQL.")
    # Save document
    out_path = Path(r'c:\\Users\\admin\\OneDrive\\Documents\\DBMS PBL\\RESEARCH_MEDIA.docx')
    doc.save(out_path)
    print(f'Document saved to {out_path}')

if __name__ == '__main__':
    main()

