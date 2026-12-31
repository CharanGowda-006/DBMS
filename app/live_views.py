"""Periodic refresh for read-only Streamlit views."""

import streamlit as st

import db

REFRESH_INTERVAL = "30s"


def ensure_selection(key, options):
    """Drop a saved selection when its database record has disappeared."""
    if key in st.session_state and st.session_state[key] not in options:
        del st.session_state[key]


@st.fragment(run_every=REFRESH_INTERVAL)
def live_table(sql):
    st.dataframe(db.query(sql), width="stretch", hide_index=True)
