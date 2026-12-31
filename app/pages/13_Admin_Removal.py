import sys
from pathlib import Path

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import auth
import db
import workflow
from live_views import REFRESH_INTERVAL, ensure_selection


auth.require_role("ADMIN")
st.title("Remove Papers and Projects")
st.caption("Review the affected links before permanently removing a database record.")

notice = st.session_state.pop("admin_removal_notice", None)
if notice:
    level, message = notice
    getattr(st, level)(message)


def show_impact(entity, snapshot):
    if entity == "PAPER":
        st.write(f"**{snapshot['p_title']}** · {snapshot['pub_year']} · {snapshot['status']}")
        st.warning(
            "This removes the paper, its authorship, topic, keyword and citation links, "
            "review history, ownership and any uploaded PDF. Researchers and other papers remain."
        )
        fields = ("authors", "topics", "keywords", "citations", "reviews")
        if snapshot["storage_key"]:
            st.caption("An uploaded PDF is associated with this paper.")
    else:
        st.write(f"**{snapshot['name']}**")
        st.warning(
            "This removes the project and its researcher, dataset and ownership links. "
            "Researchers and datasets remain."
        )
        fields = ("researchers", "datasets", "ownerships")
    st.write("Linked records")
    st.dataframe(
        [{"Link type": field.title(), "Count": snapshot[field]} for field in fields],
        hide_index=True,
        width="stretch",
    )


@st.fragment(run_every=REFRESH_INTERVAL)
def render_removal(entity):
    prefix = entity.lower()
    try:
        if entity == "PAPER":
            records = workflow.admin_list_publications()
            labels = {
                int(row.p_id): f"#{int(row.p_id)} — {row.p_title} [{row.status}]"
                for row in records.itertuples()
            }
        else:
            records = workflow.list_projects()
            labels = {
                int(row.project_id): f"#{int(row.project_id)} — {row.name}"
                for row in records.itertuples()
            }
        if not labels:
            st.info(f"No {prefix}s are available.")
            st.session_state.pop(f"{prefix}_removal_preview", None)
            return
        selected_key = f"{prefix}_removal_selection"
        ensure_selection(selected_key, labels)
        selected = st.selectbox(
            f"Select a {prefix}", list(labels), format_func=labels.__getitem__, key=selected_key
        )
        preview_key = f"{prefix}_removal_preview"
        preview = st.session_state.get(preview_key)
        id_column = "p_id" if entity == "PAPER" else "project_id"
        if preview and preview[id_column] != selected:
            st.session_state.pop(preview_key, None)
            preview = None
        if st.button("Review removal", key=f"{prefix}_review_removal"):
            st.session_state.pop(preview_key, None)
            preview = None
            preview = workflow.admin_removal_preview(entity, selected)
            st.session_state[preview_key] = preview
            version_key = f"{prefix}_removal_version"
            st.session_state[version_key] = st.session_state.get(version_key, 0) + 1
        if preview:
            show_impact(entity, preview)
            version = st.session_state.get(f"{prefix}_removal_version", 0)
            confirmed = st.checkbox(
                "Confirm permanent removal",
                key=f"{prefix}_removal_confirm_{selected}_{version}",
            )
            if st.button(
                f"Remove {prefix} permanently", disabled=not confirmed,
                key=f"{prefix}_remove_permanently",
            ):
                try:
                    result = workflow.admin_remove_record(entity, selected, preview)
                except Exception as exc:
                    st.session_state.pop(preview_key, None)
                    st.error(db.friendly_error(exc))
                    return
                st.session_state.pop(preview_key, None)
                if result["cleanup_pending"]:
                    notice = (
                        "warning",
                        f"Paper removed. The stored PDF could not be deleted. "
                        f"Remove file {result['cleanup_pending']} from the upload directory.",
                    )
                else:
                    notice = ("success", f"{entity.title()} #{selected} removed.")
                st.session_state["admin_removal_notice"] = notice
                st.rerun()
    except Exception as exc:
        st.error(db.friendly_error(exc))


paper_tab, project_tab = st.tabs(["Papers", "Projects"])
with paper_tab:
    render_removal("PAPER")
with project_tab:
    render_removal("PROJECT")
