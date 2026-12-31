import html
import math

import streamlit as st


GRAPH_BACKGROUND = "#FFFFFF"
GRAPH_PANEL = "#F5F6FA"
GRAPH_TEXT = "#34364B"
GRAPH_MUTED = "#85889A"
GRAPH_EDGE = "#B8BBCA"
GRAPH_PURPLE = "#6064B5"
GRAPH_CYAN = "#5DBDB5"
GRAPH_CYAN_BORDER = "#3E9B93"
GRAPH_GOLD = "#F07874"
GRAPH_GOLD_BORDER = "#D95C59"
GRAPH_PINK = "#8D91D0"

_STATUS_STYLES = {
    "APPROVED": ("#348A72", "Approved"),
    "PENDING": ("#B87B2C", "Pending"),
    "REJECTED": ("#CA5B65", "Rejected"),
    "ARCHIVED": ("#777B8F", "Archived"),
    "ACTIVE": ("#348A72", "Active"),
    "INACTIVE": ("#777B8F", "Inactive"),
}


def apply_plotly_theme(figure):
    figure.update_layout(
        paper_bgcolor=GRAPH_BACKGROUND,
        plot_bgcolor=GRAPH_BACKGROUND,
        font={"family": "Inter, Segoe UI, sans-serif", "color": GRAPH_TEXT},
        hoverlabel={
            "bgcolor": GRAPH_PANEL,
            "bordercolor": "#DDE0EA",
            "font": {"color": GRAPH_TEXT},
        },
        legend={
            "font": {"color": GRAPH_TEXT},
            "bgcolor": "rgba(255, 255, 255, 0.92)",
        },
    )
    return figure


def add_graph_edges(figure, edges, positions, directed=False, label_limit=12):
    import plotly.graph_objects as go

    line_groups = {}
    hover_x = []
    hover_y = []
    hover_data = []
    show_edge_labels = len(edges) <= label_limit

    for edge in edges:
        source_id = int(edge["source"])
        target_id = int(edge["target"])
        source = positions.get(source_id)
        target = positions.get(target_id)
        if source is None or target is None:
            continue
        x1, y1 = float(source[0]), float(source[1])
        x2, y2 = float(target[0]), float(target[1])
        color = edge.get("color", GRAPH_EDGE)
        dash = edge.get("dash", "solid")
        name = edge.get("group")
        group_key = (color, dash, name)
        group = line_groups.setdefault(group_key, {"x": [], "y": []})
        group["x"].extend((x1, x2, None))
        group["y"].extend((y1, y2, None))
        hover_x.append((x1 + x2) / 2)
        hover_y.append((y1 + y2) / 2)
        hover_data.append([
            edge.get("label", "Relationship"),
            edge.get("detail", ""),
        ])

        if directed:
            figure.add_annotation(
                x=x2,
                y=y2,
                ax=x1,
                ay=y1,
                xref="x",
                yref="y",
                axref="x",
                ayref="y",
                arrowhead=3,
                arrowsize=1,
                arrowwidth=1.6,
                arrowcolor=color,
                standoff=24,
                startstandoff=24,
                showarrow=True,
            )

        label = edge.get("label")
        if show_edge_labels and label:
            angle = math.degrees(math.atan2(y2 - y1, x2 - x1))
            if angle > 90:
                angle -= 180
            elif angle < -90:
                angle += 180
            figure.add_annotation(
                x=(x1 + x2) / 2,
                y=(y1 + y2) / 2,
                text=html.escape(str(label)),
                textangle=angle,
                showarrow=False,
                font={"size": 10, "color": GRAPH_TEXT},
                bgcolor=GRAPH_BACKGROUND,
                borderpad=2,
            )

    for (color, dash, name), coordinates in line_groups.items():
        figure.add_trace(go.Scatter(
            x=coordinates["x"],
            y=coordinates["y"],
            mode="lines",
            line={"color": color, "width": 2, "dash": dash},
            name=name,
            showlegend=bool(name),
            hoverinfo="skip",
        ))

    if hover_data:
        figure.add_trace(go.Scatter(
            x=hover_x,
            y=hover_y,
            mode="markers",
            marker={"size": 16, "color": "rgba(0,0,0,0.01)"},
            customdata=hover_data,
            hovertemplate="%{customdata[0]}<br>%{customdata[1]}<extra></extra>",
            showlegend=False,
        ))


def install_styles():
    st.markdown(
        """
        <style>
        :root {
            color-scheme: light;
        }
        .stApp {
            --primary-color: #6064B5;
            --background-color: #F4F5FA;
            --secondary-background-color: #FFFFFF;
            --text-color: #34364B;
            --font: "Inter", "Segoe UI", sans-serif;
            color-scheme: light;
            background: #F4F5FA;
            color: #34364B;
            font-family: Inter, "Segoe UI", sans-serif;
        }
        html, body, [data-testid="stAppViewContainer"], [data-testid="stMain"] {
            background: #F4F5FA;
            color: #34364B;
            font-family: Inter, "Segoe UI", sans-serif;
        }
        [data-testid="stHeader"] {
            background: #F4F5FA;
        }
        [data-testid="stMainBlockContainer"] {
            max-width: 1500px;
            padding-top: 1.35rem;
            padding-right: 2rem;
            padding-bottom: 2rem;
            padding-left: 2rem;
        }
        [data-testid="stSidebar"],
        [data-testid="stSidebar"] > div:first-child {
            background: #FFFFFF;
        }
        [data-testid="stSidebar"] {
            border-right: 1px solid #E5E7EF;
        }
        [data-testid="stSidebarNav"] {
            padding-top: 0.5rem;
        }
        [data-testid="stSidebarNavLink"] {
            border-radius: 8px;
            color: #55586D !important;
        }
        [data-testid="stSidebarNavLink"]:hover {
            background: #F0F0FA;
            color: #6064B5 !important;
        }
        [data-testid="stSidebarNavLink"][aria-current="page"] {
            background: #EEEEFA;
            color: #5559AC !important;
            font-weight: 600;
        }
        [data-testid="stSidebar"] p,
        [data-testid="stSidebar"] a,
        [data-testid="stSidebar"] a *,
        [data-testid="stSidebar"] button {
            color: #55586D !important;
        }
        [data-testid="stSidebar"] a:hover,
        [data-testid="stSidebar"] a:hover * {
            color: #5559AC !important;
        }
        [data-testid="stSidebar"] a[aria-current="page"],
        [data-testid="stSidebar"] a[aria-current="page"] * {
            color: #5559AC !important;
        }
        [data-testid="stMain"] h1 {
            display: flex;
            align-items: center;
            box-sizing: border-box;
            min-height: 3.5rem;
            margin: 0 0 1.25rem;
            padding: 0.75rem 1.15rem;
            border-radius: 8px;
            background: #6064B5;
            box-shadow: 0 2px 6px rgba(49, 51, 104, 0.12);
            color: #FFFFFF !important;
            font-size: 1.28rem !important;
            font-weight: 650 !important;
            line-height: 1.35 !important;
        }
        h2, h3, [data-testid="stSubheader"] {
            color: #4C508F;
        }
        [data-testid="stCaptionContainer"] {
            color: #777B8F;
        }
        [data-testid="stMetric"] {
            min-height: 5.2rem;
            border: 1px solid #E7E8F0;
            border-radius: 8px;
            padding: 0.85rem 1rem;
            background: #FFFFFF;
            box-shadow: 0 2px 6px rgba(35, 38, 71, 0.045);
        }
        [data-testid="stMetricLabel"] {
            color: #666A80;
        }
        [data-testid="stMetricValue"] {
            color: #34364B;
            font-weight: 600;
        }
        [data-testid="stDataFrame"], [data-testid="stTable"] {
            border: 1px solid #E7E8F0;
            border-radius: 8px;
            background: #FFFFFF;
        }
        [data-testid="stAlert"] {
            border-radius: 8px;
        }
        [data-testid="stButton"] button, [data-testid="stFormSubmitButton"] button {
            min-height: 2.45rem;
            border-radius: 7px;
            border-color: #D9DBE8;
            color: #5559AC;
            background: #FFFFFF;
        }
        [data-testid="stButton"] button:hover,
        [data-testid="stFormSubmitButton"] button:hover {
            border-color: #777BC7;
            color: #4C508F;
            background: #F6F6FC;
        }
        [data-testid="stButton"] button[kind="primary"],
        [data-testid="stFormSubmitButton"] button[kind="primary"] {
            border-color: #6064B5;
            color: #FFFFFF;
            background: #6064B5;
        }
        [data-testid="stButton"] button[kind="primary"]:hover,
        [data-testid="stFormSubmitButton"] button[kind="primary"]:hover {
            border-color: #50549F;
            color: #FFFFFF;
            background: #50549F;
        }
        [data-testid="stDownloadButton"] button,
        [data-testid="stPageLink"] a {
            border-radius: 7px;
        }
        [data-testid="stTextInput"] input,
        [data-testid="stTextArea"] textarea,
        [data-testid="stSelectbox"] [role="combobox"],
        [data-testid="stNumberInput"] input,
        [data-testid="stDateInput"] input {
            border-color: #D9DBE8;
            border-radius: 7px;
            color: #34364B;
            background: #FFFFFF;
        }
        [data-testid="stTextInput"] input:focus,
        [data-testid="stTextArea"] textarea:focus,
        [data-testid="stSelectbox"] [role="combobox"]:focus {
            outline: 2px solid #8588CF;
            outline-offset: 1px;
        }
        [data-testid="stVerticalBlock"] > [data-testid="stVerticalBlockBorderWrapper"] {
            border-color: #E7E8F0;
            border-radius: 8px;
            background: #FFFFFF;
            box-shadow: 0 2px 6px rgba(35, 38, 71, 0.04);
        }
        [data-testid="stExpander"] {
            border-color: #E1E3ED;
            border-radius: 8px;
            background: #FFFFFF;
        }
        [data-testid="stTabs"] button[role="tab"][aria-selected="true"] {
            color: #5559AC;
        }
        [data-testid="stTabs"] [data-baseweb="tab-highlight"] {
            background: #6064B5;
        }
        [data-testid="stPopover"] button {
            color: #5559AC;
        }
        a {
            color: #5559AC;
        }
        @media (max-width: 720px) {
            [data-testid="stMetricValue"] { font-size: 1.45rem; }
            [data-testid="stMainBlockContainer"] {
                padding-right: 1rem;
                padding-left: 1rem;
            }
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def page_header(title, subtitle=None):
    st.title(title)
    if subtitle:
        st.caption(subtitle)


def section_header(title, description=None):
    st.subheader(title)
    if description:
        st.caption(description)


def empty_state(message):
    st.info(message)


def researcher_contact_label(name, email):
    name_text = str(name).strip() if name is not None else "Unknown researcher"
    email_text = str(email).strip() if email is not None else ""
    if email_text.casefold() in {"", "nan", "none", "<na>"}:
        return name_text
    return f"{name_text} <{email_text}>"


def status_badge(status):
    key = str(status).upper()
    color, label = _STATUS_STYLES.get(key, ("#777B8F", str(status).title()))
    st.markdown(
        f'<span style="display:inline-block;padding:0.18rem 0.55rem;'
        f'border-radius:999px;border:1px solid {color};color:{color};'
        f'background-color:{color}18;'
        f'font-size:0.78rem;font-weight:600">{html.escape(label)}</span>',
        unsafe_allow_html=True,
    )
