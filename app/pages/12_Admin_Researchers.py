import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import auth
import db
import workflow
from live_views import REFRESH_INTERVAL, ensure_selection


auth.require_role("ADMIN")
st.title("Researchers and Authors")
st.caption("Browse researcher records and manage their database entries.")

notice = st.session_state.pop("researcher_directory_notice", None)
if notice:
    st.success(notice)

with st.form("add_directory_researcher", clear_on_submit=True):
    st.subheader("Add a researcher")
    name = st.text_input("Name", max_chars=150)
    email = st.text_input("Email", max_chars=245)
    institution = st.text_input("Institution (optional)", max_chars=255)
    add = st.form_submit_button("Add researcher", type="primary")

if add:
    try:
        researcher_id = workflow.admin_create_entity(
            "RESEARCHER",
            {"r_name": name, "email": email, "institution": institution},
        )
        st.session_state["researcher_directory_notice"] = f"Researcher #{researcher_id} added."
        st.rerun()
    except Exception as exc:
        st.error(db.friendly_error(exc))


def show_removal_review(researcher_id):
    preview = st.session_state.get("researcher_removal_preview")
    if preview and preview["researcher"]["r_id"] != researcher_id:
        st.session_state.pop("researcher_removal_preview", None)
        preview = None

    if st.button("Review removal", key="review_researcher_removal"):
        st.session_state.pop("researcher_removal_preview", None)
        preview = None
        try:
            preview = workflow.admin_researcher_removal_preview(researcher_id)
            st.session_state["researcher_removal_preview"] = preview
            st.session_state["researcher_review_version"] = (
                st.session_state.get("researcher_review_version", 0) + 1
            )
        except Exception as exc:
            st.error(db.friendly_error(exc))

    if not preview:
        return
    st.warning(
        "Removing this record also removes its authorship and project links and "
        "detaches linked account profiles. Papers, projects, and accounts remain."
    )
    for key, label, title in (
        ("papers", "Authorships", "p_title"),
        ("projects", "Project assignments", "name"),
        ("accounts", "Linked accounts", "full_name"),
    ):
        rows = preview[key]
        st.write(f"**{label} ({len(rows)})**")
        for row in rows:
            st.text(str(row[title]))

    version = st.session_state.get("researcher_review_version", 0)
    confirmed = st.checkbox(
        "I understand the linked records will be affected.",
        key=f"confirm_researcher_removal_{researcher_id}_{version}",
    )
    if st.button("Remove researcher", disabled=not confirmed, key="remove_researcher"):
        try:
            workflow.admin_remove_researcher(researcher_id, preview)
            st.session_state.pop("researcher_removal_preview", None)
            st.session_state["researcher_directory_notice"] = f"Researcher #{researcher_id} removed."
            st.rerun()
        except Exception as exc:
            st.session_state.pop("researcher_removal_preview", None)
            st.error(db.friendly_error(exc))


@st.fragment(run_every=REFRESH_INTERVAL)
def render_directory():
    st.subheader("Current researchers")
    try:
        researchers = workflow.list_admin_researchers()
        if researchers.empty:
            st.info("No researchers are registered.")
            return
        search = st.text_input("Search name, email, or institution", key="researcher_directory_search")
        if search.strip():
            matches = researchers[["r_name", "email", "institution"]].fillna("").astype(str)
            mask = matches.apply(
                lambda column: column.str.contains(search.strip(), case=False, regex=False)
            ).any(axis=1)
            researchers = researchers[mask]
        st.caption(f"{len(researchers)} researcher(s) shown.")
        if researchers.empty:
            st.info("No matching researchers.")
            return
        st.dataframe(
            researchers.rename(columns={
                "r_id": "ID", "r_name": "Name", "email": "Email",
                "institution": "Institution", "paper_count": "Papers",
                "project_count": "Projects", "account_count": "Linked accounts",
            }),
            width="stretch",
            hide_index=True,
        )
        labels = {
            int(row.r_id): f"#{int(row.r_id)} — {row.r_name} ({row.email})"
            for row in researchers.itertuples()
        }
        ensure_selection("directory_researcher_id", labels)
        selected = st.selectbox(
            "Select a researcher to remove",
            options=list(labels),
            format_func=labels.__getitem__,
            key="directory_researcher_id",
        )
        show_removal_review(selected)
    except Exception as exc:
        st.error(db.friendly_error(exc))


render_directory()
