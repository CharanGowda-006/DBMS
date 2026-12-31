import math

import networkx as nx
import plotly.graph_objects as go

if __package__:
    from . import ui
else:
    import ui


COLLABORATION_FILTERS = {
    "All Collaborations": None,
    "New Opportunities": 0,
    "Existing Co-authors": 1,
}

OVERLAP_BANDS = (
    "High potential overlap",
    "Moderate potential overlap",
    "Low potential overlap",
)

_OVERLAP_COLORS = {
    "High potential overlap": ui.GRAPH_GOLD,
    "Moderate potential overlap": ui.GRAPH_CYAN,
    "Low potential overlap": ui.GRAPH_PINK,
}


def _as_int(value):
    return int(value)


def _unique_collaborations(rows):
    unique = {}
    ordered = sorted(rows, key=lambda row: (
        -int(row["already_coauthored"]),
        -int(row["shared_topic_count"]),
        str(row["r1_name"]).casefold(),
        str(row["r2_name"]).casefold(),
        int(row["r1_id"]),
        int(row["r2_id"]),
    ))
    for source in ordered:
        row = dict(source)
        key = tuple(sorted((_as_int(row["r1_id"]), _as_int(row["r2_id"]))))
        unique.setdefault(key, row)
    return list(unique.values())


def filter_collaborations(rows, researcher_id=None, status_filter=None):
    filtered = []
    for row in _unique_collaborations(rows):
        r1_id = _as_int(row["r1_id"])
        r2_id = _as_int(row["r2_id"])
        if researcher_id is not None and int(researcher_id) not in (r1_id, r2_id):
            continue
        if status_filter is not None and int(row["already_coauthored"]) != status_filter:
            continue
        filtered.append(dict(row))
    filtered.sort(key=lambda row: (
        int(row["already_coauthored"]),
        -int(row["shared_topic_count"]),
        str(row["r1_name"]).casefold(),
        str(row["r2_name"]).casefold(),
        int(row["r1_id"]),
        int(row["r2_id"]),
    ))
    return filtered


def collaboration_metrics(rows):
    new_count = sum(int(row["already_coauthored"]) == 0 for row in rows)
    existing_count = sum(int(row["already_coauthored"]) == 1 for row in rows)
    return {
        "total": len(rows),
        "new": new_count,
        "existing": existing_count,
    }


def filter_similar_papers(rows, selected_paper_id=None, minimum_score=0, bands=None):
    allowed_bands = set(OVERLAP_BANDS if bands is None else bands)
    selected_id = int(selected_paper_id) if selected_paper_id is not None else None
    unique = {}
    for source in rows:
        row = dict(source)
        p1_id = int(row["p1_id"])
        p2_id = int(row["p2_id"])
        if selected_id is not None and selected_id not in (p1_id, p2_id):
            continue
        if selected_id == p1_id:
            other_id, other_title = p2_id, row["p2_title"]
            other_year = row.get("p2_year")
        elif selected_id == p2_id:
            other_id, other_title = p1_id, row["p1_title"]
            other_year = row.get("p1_year")
        else:
            other_id, other_title, other_year = None, None, None
        row.update({
            "similarity_score": float(row["similarity_score"]),
            "topic_jaccard": float(row["topic_jaccard"]),
            "keyword_jaccard": float(row["keyword_jaccard"]),
            "other_p_id": other_id,
            "other_title": other_title,
            "other_year": other_year,
        })
        if row["similarity_score"] < float(minimum_score):
            continue
        if row["overlap_band"] not in allowed_bands:
            continue
        key = (min(p1_id, p2_id), max(p1_id, p2_id))
        existing = unique.get(key)
        if existing is None or row["similarity_score"] > existing["similarity_score"]:
            unique[key] = row
    result = list(unique.values())
    result.sort(key=lambda row: (
        -row["similarity_score"],
        str(row.get("other_title") or row["p1_title"]).casefold(),
        int(row["other_p_id"] or row["p1_id"]),
    ))
    return result


def similarity_metrics(rows):
    counts = {band: 0 for band in OVERLAP_BANDS}
    for row in rows:
        band = row["overlap_band"]
        if band in counts:
            counts[band] += 1
    return {
        "total": len(rows),
        "high": counts["High potential overlap"],
        "moderate": counts["Moderate potential overlap"],
        "low": counts["Low potential overlap"],
    }


def compare_sets(values_a, values_b):
    set_a = set(values_a)
    set_b = set(values_b)
    return {
        "shared": sorted(set_a & set_b, key=str.casefold),
        "only_a": sorted(set_a - set_b, key=str.casefold),
        "only_b": sorted(set_b - set_a, key=str.casefold),
    }


def _collaboration_layout(network, selected_researcher_id=None):
    components = sorted(
        nx.connected_components(network),
        key=lambda component: (-len(component), min(component)),
    )
    if not components:
        return {}

    layout_options = {
        "weight": "weight",
        "iterations": 120,
    }
    if (
        len(components) == 1
        and selected_researcher_id is not None
        and int(selected_researcher_id) in network
    ):
        selected_id = int(selected_researcher_id)
        return nx.spring_layout(
            network,
            seed=23,
            pos={selected_id: (0.0, 0.0)},
            fixed=[selected_id],
            k=1.5 / math.sqrt(max(1, len(network))),
            **layout_options,
        )

    columns = math.ceil(math.sqrt(len(components)))
    rows = math.ceil(len(components) / columns)
    positions = {}
    for index, component in enumerate(components):
        component_graph = network.subgraph(component)
        component_positions = nx.spring_layout(
            component_graph,
            seed=23 + index,
            k=1.5 / math.sqrt(max(1, len(component_graph))),
            scale=0.62,
            **layout_options,
        )
        column = index % columns
        row = index // columns
        center_x = (column - (columns - 1) / 2) * 2.0
        center_y = ((rows - 1) / 2 - row) * 1.8
        positions.update({
            node_id: (
                float(position[0]) + center_x,
                float(position[1]) + center_y,
            )
            for node_id, position in component_positions.items()
        })
    return positions


def paper_similarity_figure(rows, selected_paper_id, edge_limit=40):
    selected_id = int(selected_paper_id)
    ordered_rows = sorted(
        (dict(row) for row in rows),
        key=lambda row: (
            -float(row["similarity_score"]),
            int(row["other_p_id"]),
        ),
    )
    graph_truncated = len(ordered_rows) > edge_limit
    ordered_rows = ordered_rows[:edge_limit]

    root = None
    papers = {}
    for row in ordered_rows:
        p1_id = int(row["p1_id"])
        p2_id = int(row["p2_id"])
        if selected_id not in (p1_id, p2_id):
            continue
        if selected_id == p1_id:
            root = (p1_id, row["p1_title"], row.get("p1_year"))
            other = (p2_id, row["p2_title"], row.get("p2_year"))
        else:
            root = (p2_id, row["p2_title"], row.get("p2_year"))
            other = (p1_id, row["p1_title"], row.get("p1_year"))
        papers[other[0]] = other

    if root is None:
        raise ValueError("Similarity graph requires at least one pair for the selected paper.")

    score_by_paper = {
        int(row["other_p_id"]): float(row["similarity_score"])
        for row in ordered_rows
    }
    band_by_paper = {
        int(row["other_p_id"]): row["overlap_band"]
        for row in ordered_rows
    }
    ordered_papers = sorted(
        papers.values(),
        key=lambda paper: (-score_by_paper[paper[0]], paper[0]),
    )
    network = nx.Graph()
    network.add_node(selected_id)
    graph_edges = []
    for row in ordered_rows:
        other_id = int(row["other_p_id"])
        if other_id not in papers:
            continue
        score = float(row["similarity_score"])
        network.add_edge(selected_id, other_id, weight=score)
        graph_edges.append({
            "source": selected_id,
            "target": other_id,
            "label": f"{score:.0%}",
            "detail": (
                f"{row['other_title']} · shared topics: "
                f"{row.get('shared_topics') or 'None'} · shared keywords: "
                f"{row.get('shared_keywords') or 'None'}"
            ),
            "color": _OVERLAP_COLORS.get(row["overlap_band"], ui.GRAPH_EDGE),
            "group": row["overlap_band"],
        })
    positions = nx.spring_layout(
        network,
        seed=17,
        weight="weight",
        pos={selected_id: (0.0, 0.0)},
        fixed=[selected_id],
        iterations=120,
        k=1.3 / math.sqrt(max(1, len(network))),
    )
    figure = go.Figure()
    ui.add_graph_edges(figure, graph_edges, positions, label_limit=12)

    node_ids = [selected_id, *[paper[0] for paper in ordered_papers]]
    node_data = {selected_id: root}
    node_data.update({paper[0]: paper for paper in ordered_papers})
    figure.add_trace(go.Scatter(
        x=[positions[paper_id][0] for paper_id in node_ids],
        y=[positions[paper_id][1] for paper_id in node_ids],
        mode="markers+text",
        text=[f"#{paper_id}" for paper_id in node_ids],
        textposition="bottom center",
        textfont={"size": 10, "color": ui.GRAPH_TEXT},
        customdata=[
            [
                node_data[paper_id][1],
                node_data[paper_id][2] or "Year unknown",
                "Selected paper" if paper_id == selected_id else band_by_paper[paper_id],
                "—" if paper_id == selected_id else f"{score_by_paper[paper_id]:.0%}",
            ]
            for paper_id in node_ids
        ],
        hovertemplate=(
            "%{customdata[0]}<br>Year: %{customdata[1]}"
            "<br>%{customdata[2]} · %{customdata[3]}<extra></extra>"
        ),
        marker={
            "size": [
                40 if paper_id == selected_id
                else 24 + 14 * score_by_paper[paper_id]
                for paper_id in node_ids
            ],
            "color": [
                ui.GRAPH_GOLD if paper_id == selected_id
                else ui.GRAPH_CYAN
                for paper_id in node_ids
            ],
            "line": {
                "width": 2,
                "color": [
                    ui.GRAPH_GOLD_BORDER if paper_id == selected_id
                    else ui.GRAPH_CYAN_BORDER
                    for paper_id in node_ids
                ],
            },
        },
        name="Publications",
        showlegend=False,
    ))
    figure.update_layout(
        height=560,
        margin={"l": 24, "r": 24, "t": 28, "b": 50},
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "xanchor": "left", "x": 0},
        xaxis={"visible": False, "showgrid": False, "zeroline": False},
        yaxis={"visible": False, "showgrid": False, "zeroline": False, "scaleanchor": "x"},
        hovermode="closest",
        dragmode="pan",
    )
    ui.apply_plotly_theme(figure)
    return figure, len(node_ids), len(ordered_rows), graph_truncated


def collaboration_figure(rows, selected_researcher_id=None, node_limit=80, edge_limit=160,
                         all_researchers=()):
    unique_rows = _unique_collaborations(rows)
    graph_truncated = len(unique_rows) > edge_limit
    ordered_rows = unique_rows[:edge_limit]
    researchers = {}
    for row in ordered_rows:
        for side in ("r1", "r2"):
            researcher_id = int(row[f"{side}_id"])
            researchers.setdefault(researcher_id, {
                "id": researcher_id,
                "name": str(row[f"{side}_name"]),
                "email": row.get(f"{side}_email"),
                "institution": str(row.get(f"{side}_institution") or "Institution not listed"),
            })

    # Include approved authors without qualifying edges in the unfiltered graph.
    for row in all_researchers:
        researcher_id = int(row["r_id"])
        researchers.setdefault(researcher_id, {
            "id": researcher_id,
            "name": str(row["r_name"]),
            "email": row.get("email"),
            "institution": str(row.get("institution") or "Institution not listed"),
        })

    if selected_researcher_id is not None:
        selected_id = int(selected_researcher_id)
        neighbor_ids = {selected_id}
        for row in ordered_rows:
            pair = (int(row["r1_id"]), int(row["r2_id"]))
            if selected_id in pair:
                neighbor_ids.update(pair)
        researchers = {
            researcher_id: researcher
            for researcher_id, researcher in researchers.items()
            if researcher_id in neighbor_ids
        }
    if len(researchers) > node_limit:
        graph_truncated = True
        connected_ids = {int(row[side]) for row in ordered_rows for side in ("r1_id", "r2_id")}
        priority_ids = sorted(researchers, key=lambda rid: (rid not in connected_ids, rid))
        if selected_researcher_id is not None:
            selected_id = int(selected_researcher_id)
            priority_ids = [selected_id, *(
                researcher_id for researcher_id in priority_ids
                if researcher_id != selected_id
            )]
        keep_ids = set(priority_ids[:node_limit])
        researchers = {key: value for key, value in researchers.items() if key in keep_ids}
        ordered_rows = [
            row for row in ordered_rows
            if int(row["r1_id"]) in researchers and int(row["r2_id"]) in researchers
        ]

    researcher_ids = sorted(researchers)
    network = nx.Graph()
    network.add_nodes_from(researcher_ids)
    graph_edges = []
    for row in ordered_rows:
        first = int(row["r1_id"])
        second = int(row["r2_id"])
        if first not in researchers or second not in researchers:
            continue
        existing = bool(int(row["already_coauthored"]))
        shared_count = int(row["shared_topic_count"])
        label = "CO-AUTHORED" if existing else "SHARED TOPICS"
        group = "Already co-authored" if existing else "Potential opportunity"
        color = ui.GRAPH_CYAN if existing else ui.GRAPH_PINK
        network.add_edge(first, second, weight=max(1, shared_count))
        graph_edges.append({
            "source": first,
            "target": second,
            "label": label,
            "detail": (
                f"{ui.researcher_contact_label(row['r1_name'], row.get('r1_email'))} ↔ "
                f"{ui.researcher_contact_label(row['r2_name'], row.get('r2_email'))} · "
                f"{shared_count} shared topics: {row.get('shared_topics') or 'Not listed'} · "
                f"{group}"
            ),
            "color": color,
            "dash": "solid" if existing else "dash",
            "group": group,
        })
    positions = _collaboration_layout(network, selected_researcher_id)
    figure = go.Figure()
    ui.add_graph_edges(figure, graph_edges, positions, label_limit=8)

    if researchers:
        root_id = int(selected_researcher_id) if selected_researcher_id is not None else None
        figure.add_trace(go.Scatter(
            x=[positions[researcher_id][0] for researcher_id in researcher_ids],
            y=[positions[researcher_id][1] for researcher_id in researcher_ids],
            mode="markers+text",
            text=[researchers[researcher_id]["name"] for researcher_id in researcher_ids],
            textposition="bottom center",
            textfont={"size": 10, "color": ui.GRAPH_TEXT},
            customdata=[
                [
                    ui.researcher_contact_label(
                        researchers[researcher_id]["name"],
                        researchers[researcher_id]["email"],
                    ),
                    researchers[researcher_id]["institution"],
                ]
                for researcher_id in researcher_ids
            ],
            hovertemplate=(
                "%{customdata[0]}<br>Institution: %{customdata[1]}<extra></extra>"
            ),
            marker={
                "size": [38 if researcher_id == root_id else 30 for researcher_id in researcher_ids],
                "color": [ui.GRAPH_GOLD if researcher_id == root_id else ui.GRAPH_CYAN
                          for researcher_id in researcher_ids],
                "line": {
                    "width": 2,
                    "color": [
                        ui.GRAPH_GOLD_BORDER if researcher_id == root_id
                        else ui.GRAPH_CYAN_BORDER
                        for researcher_id in researcher_ids
                    ],
                },
            },
            name="Researchers",
            showlegend=False,
        ))

    figure.update_layout(
        height=520,
        uirevision="collaboration-network",
        margin={"l": 20, "r": 20, "t": 28, "b": 40},
        dragmode="pan",
        hovermode="closest",
        xaxis={"visible": False, "showgrid": False, "zeroline": False},
        yaxis={"visible": False, "showgrid": False, "zeroline": False},
        legend={"orientation": "h", "y": 1.02, "x": 0},
    )
    ui.apply_plotly_theme(figure)
    return figure, len(researchers), len(ordered_rows), graph_truncated
