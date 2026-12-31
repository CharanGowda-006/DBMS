import html
import sys
import textwrap
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import auth
import db
import ui
from live_views import REFRESH_INTERVAL


auth.require_login()
@st.fragment(run_every=REFRESH_INTERVAL)
def render_overview():
    ui.page_header("Research Overview", "Explore publication trends, research topics, and project resources.")

    try:
        df_year = db.query("SELECT * FROM v_papers_per_year ORDER BY pub_year")
        df_conf = db.query("SELECT * FROM v_papers_per_conference ORDER BY paper_count DESC, c_name")
        df_demo_conferences = db.query(
            """SELECT COUNT(*) AS demo_count
               FROM PAPER p
               LEFT JOIN PAPER_WORKFLOW w ON w.p_id = p.p_id
               WHERE p.p_title LIKE '[DEMO] Conference distribution paper %'
                 AND p.c_id IS NOT NULL
                 AND COALESCE(w.status, 'APPROVED') = 'APPROVED'"""
        )
        demo_conference_count = int(df_demo_conferences.iloc[0]["demo_count"])
        df_topic = db.query("SELECT * FROM v_papers_per_topic ORDER BY paper_count DESC, t_name")
        df_team = db.query(
            """SELECT team.*, r.email
               FROM v_project_team team
               JOIN RESEARCHER r ON r.r_id = team.r_id
               ORDER BY team.project_name, team.r_name"""
        )
        df_datasets = db.query("SELECT * FROM v_project_datasets ORDER BY project_name, dataset_name")

        metrics = st.columns(3)
        metrics[0].metric(
            "Approved Publications",
            int(df_year["paper_count"].sum()) if not df_year.empty else 0,
        )
        metrics[1].metric(
            "Research Topics",
            int(df_topic["t_id"].nunique()) if not df_topic.empty else 0,
        )
        metrics[2].metric(
            "Conferences",
            int(df_conf["c_id"].nunique()) if not df_conf.empty else 0,
        )

        left, right = st.columns([1.25, 1], gap="medium")
        with left:
            with st.container(border=True):
                ui.section_header("Publications by Conference")
                conference_rows = df_conf[df_conf["paper_count"] > 0].copy()
                unassigned_mask = conference_rows["c_id"].isna()
                unassigned_count = int(
                    conference_rows.loc[unassigned_mask, "paper_count"].sum()
                )
                conference_data = conference_rows.loc[~unassigned_mask].nlargest(
                    8, "paper_count"
                ).sort_values(["paper_count", "c_name"], ascending=[True, False])
                if conference_data.empty:
                    ui.empty_state("No approved publications are assigned to a conference.")
                else:
                    conference_data = conference_data.copy()
                    conference_data["conference_label"] = conference_data["c_name"].map(
                        lambda name: "<br>".join(
                            html.escape(line)
                            for line in textwrap.wrap(str(name), width=26)
                        )
                    )
                    fig = px.bar(
                        conference_data,
                        x="paper_count",
                        y="conference_label",
                        orientation="h",
                        text="paper_count",
                        custom_data=["c_id", "c_name"],
                        labels={
                            "conference_label": "Conference",
                            "paper_count": "Approved publications",
                        },
                        color_discrete_sequence=[ui.GRAPH_PURPLE],
                    )
                    fig.update_traces(
                        hovertemplate=(
                            "%{customdata[1]}<br>Approved publications: "
                            "%{x}<extra></extra>"
                        ),
                        texttemplate="%{x}",
                        textposition="outside",
                        textfont_color=ui.GRAPH_TEXT,
                        marker_line_width=0,
                        cliponaxis=False,
                    )
                    fig.update_layout(
                        height=max(320, min(480, 190 + len(conference_data) * 36)),
                        margin={"l": 8, "r": 40, "t": 8, "b": 8},
                        showlegend=False,
                        xaxis={
                            "title": None,
                            "showgrid": True,
                            "gridcolor": "#ECEEF5",
                            "rangemode": "tozero",
                        },
                        yaxis={
                            "title": None,
                            "showgrid": False,
                            "categoryorder": "total ascending",
                        },
                    )
                    ui.apply_plotly_theme(fig)
                    st.plotly_chart(
                        fig,
                        width="stretch",
                        config={"displaylogo": False},
                    )
                if unassigned_count:
                    st.caption(
                        f"{unassigned_count} approved publications have no conference assigned."
                    )
                if demo_conference_count:
                    st.caption(
                        f"Includes {demo_conference_count} synthetic [DEMO] papers."
                    )
                if len(conference_rows.loc[~unassigned_mask]) > 8:
                    st.caption(
                        "Showing the 8 conferences with the most approved publications. "
                        "See detailed analytics for the complete list."
                    )

        with right:
            with st.container(border=True):
                ui.section_header("Research Topic Mix")
                topic_data = (
                    df_topic[df_topic["paper_count"] > 0]
                    .sort_values(["paper_count", "t_name"], ascending=[False, True])
                    .copy()
                )
                if topic_data.empty:
                    ui.empty_state("No research-topic data is available.")
                else:
                    topic_chart_data = (
                        topic_data.head(5)[["t_name", "paper_count"]]
                        .rename(columns={"t_name": "topic_label"})
                        .reset_index(drop=True)
                    )
                    if len(topic_data) > 5:
                        topic_chart_data.loc[len(topic_chart_data)] = {
                            "topic_label": "Other topics",
                            "paper_count": int(topic_data.iloc[5:]["paper_count"].sum()),
                        }
                    topic_link_count = int(topic_data["paper_count"].sum())
                    fig = px.pie(
                        topic_chart_data,
                        names="topic_label",
                        values="paper_count",
                        hole=0.66,
                        color_discrete_sequence=[
                            ui.GRAPH_PURPLE,
                            ui.GRAPH_CYAN,
                            ui.GRAPH_GOLD,
                            ui.GRAPH_PINK,
                            "#7E9ED1",
                            "#B9BAD0",
                        ],
                        labels={"paper_count": "Paper-topic links"},
                    )
                    fig.update_traces(
                        textinfo="percent",
                        textposition="inside",
                        insidetextfont={"color": "#FFFFFF", "size": 11},
                        marker={"line": {"color": "#FFFFFF", "width": 3}},
                        hovertemplate=(
                            "%{label}<br>Approved paper-topic links: "
                            "%{value} (%{percent})<extra></extra>"
                        ),
                    )
                    fig.update_layout(
                        height=360,
                        margin={"l": 8, "r": 8, "t": 8, "b": 58},
                        legend={
                            "orientation": "h",
                            "yanchor": "top",
                            "y": -0.08,
                            "xanchor": "center",
                            "x": 0.5,
                            "font": {"size": 10},
                        },
                    )
                    fig.add_annotation(
                        text=f"<b>{topic_link_count}</b><br>topic links",
                        x=0.5,
                        y=0.5,
                        showarrow=False,
                        font={"size": 15, "color": ui.GRAPH_TEXT},
                    )
                    ui.apply_plotly_theme(fig)
                    st.plotly_chart(
                        fig,
                        width="stretch",
                        config={"displaylogo": False},
                    )
                st.caption(
                    "Papers can have multiple topics; the chart counts approved "
                    "paper-topic links, not unique publications."
                )

        with st.expander("Detailed Research Analytics"):
            year_tab, topic_tab, resources_tab = st.tabs([
                "Papers by Year & Conference",
                "Research Topics",
                "Projects & Datasets",
            ])
            with year_tab:
                if not df_year.empty:
                    year_chart_data = df_year.copy()
                    year_chart_data["pub_year"] = year_chart_data["pub_year"].astype(str)
                    year_fig = px.bar(
                        year_chart_data,
                        x="pub_year",
                        y="paper_count",
                        labels={"pub_year": "Publication year", "paper_count": "Papers"},
                        color_discrete_sequence=[ui.GRAPH_CYAN],
                    )
                    year_fig.update_traces(
                        hovertemplate=(
                            "%{x}<br>Approved publications: %{y}<extra></extra>"
                        ),
                    )
                    year_fig.update_layout(
                        height=300,
                        margin={"l": 8, "r": 8, "t": 8, "b": 8},
                        showlegend=False,
                        xaxis={"title": None, "showgrid": False},
                        yaxis={
                            "title": None,
                            "showgrid": True,
                            "gridcolor": "#ECEEF5",
                            "rangemode": "tozero",
                        },
                    )
                    ui.apply_plotly_theme(year_fig)
                    st.plotly_chart(
                        year_fig,
                        width="stretch",
                        config={"displaylogo": False},
                    )
                year_col, conf_col = st.columns(2)
                with year_col:
                    st.markdown("**By year**")
                    st.dataframe(
                        df_year.rename(columns={
                            "pub_year": "Year",
                            "paper_count": "Approved Papers",
                        }),
                        width="stretch",
                        hide_index=True,
                    )
                with conf_col:
                    st.markdown("**By conference**")
                    st.dataframe(
                        df_conf[["c_name", "paper_count"]].rename(columns={
                            "c_name": "Conference",
                            "paper_count": "Approved Papers",
                        }),
                        width="stretch",
                        hide_index=True,
                    )
            with topic_tab:
                st.dataframe(
                    df_topic[["t_name", "paper_count"]].rename(columns={
                        "t_name": "Research Topic",
                        "paper_count": "Approved Papers",
                    }),
                    width="stretch",
                    hide_index=True,
                )
            with resources_tab:
                team_col, dataset_col = st.columns(2)
                with team_col:
                    st.markdown("**Project Teams**")
                    team_columns = [
                        column for column in (
                            "project_name", "r_name", "email", "institution"
                        )
                        if column in df_team.columns
                    ]
                    st.dataframe(
                        df_team[team_columns].rename(columns={
                            "project_name": "Project",
                            "r_name": "Researcher",
                            "email": "Email",
                            "institution": "Institution",
                        }),
                        width="stretch",
                        hide_index=True,
                    )
                with dataset_col:
                    st.markdown("**Project Datasets**")
                    dataset_columns = [
                        column for column in ("project_name", "dataset_name", "source")
                        if column in df_datasets.columns
                    ]
                    st.dataframe(
                        df_datasets[dataset_columns].rename(columns={
                            "project_name": "Project",
                            "dataset_name": "Dataset",
                            "source": "Source / URL",
                        }),
                        width="stretch",
                        hide_index=True,
                    )
    except Exception as exc:
        st.error(db.friendly_error(exc))


render_overview()
