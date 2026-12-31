from html import escape

import networkx as nx
import plotly.graph_objects as go

if __package__:
    from . import ui
else:
    import ui

_DEPTH_COLORS = (ui.GRAPH_CYAN,)


def validate_depth(depth):
    if isinstance(depth, bool) or not isinstance(depth, int) or not 1 <= depth <= 5:
        raise ValueError("Maximum citation depth must be between 1 and 5.")
    return depth


def _paper_id(value):
    return int(value)


def _path_ids(value):
    if not isinstance(value, str):
        raise ValueError("Citation traversal returned an invalid path.")
    try:
        paper_ids = tuple(int(part) for part in value.strip(",").split(",") if part)
    except ValueError as exc:
        raise ValueError("Citation traversal returned an invalid path.") from exc
    if len(paper_ids) < 2:
        raise ValueError("Citation traversal returned an incomplete path.")
    return paper_ids


def graph_paper_ids(root_p_id, traversal_rows, graph_limit=150):
    root_p_id = _paper_id(root_p_id)
    shortest_depth = {}
    for row in traversal_rows:
        paper_id = _paper_id(row["p_id"])
        if paper_id == root_p_id:
            continue
        depth = int(row["depth"])
        if depth < 1:
            continue
        shortest_depth[paper_id] = min(depth, shortest_depth.get(paper_id, depth))
    related = sorted(shortest_depth, key=lambda paper_id: (shortest_depth[paper_id], paper_id))
    return [root_p_id, *related[:max(0, graph_limit - 1)]]


def build_citation_graph(
    root_p_id,
    traversal_rows,
    paper_rows,
    citation_rows,
    direction,
    graph_limit=150,
):
    root_p_id = _paper_id(root_p_id)
    direction = str(direction).lower()
    if direction not in {"forward", "reverse"}:
        raise ValueError("Citation direction must be forward or reverse.")

    papers = {_paper_id(row["p_id"]): row for row in paper_rows}
    if root_p_id not in papers:
        raise ValueError("The selected approved publication is unavailable.")

    paths_by_paper = {}
    depths = {}
    for row in traversal_rows:
        paper_id = _paper_id(row["p_id"])
        if paper_id == root_p_id:
            continue
        path = _path_ids(row["path"])
        if path[0] != root_p_id or path[-1] != paper_id:
            raise ValueError("Citation traversal returned a mismatched path.")
        if any(path_id not in papers for path_id in path):
            continue
        depth = int(row["depth"])
        if depth < 1:
            continue
        depths[paper_id] = min(depth, depths.get(paper_id, depth))
        paths_by_paper.setdefault(paper_id, set()).add(path)

    results = []
    for paper_id, paths in paths_by_paper.items():
        canonical_path = min(paths, key=lambda path: (len(path), path))
        paper = papers[paper_id]
        results.append({
            "depth": depths[paper_id],
            "p_id": paper_id,
            "p_title": paper.get("p_title") or "",
            "pub_year": paper.get("pub_year"),
            "path": " → ".join(f"Paper {path_id}" for path_id in canonical_path),
            "path_count": len(paths),
        })
    results.sort(key=lambda result: (result["depth"], result["p_id"]))

    selected_ids = set(graph_paper_ids(root_p_id, traversal_rows, graph_limit))
    selected_ids.intersection_update(papers)
    selected_ids.intersection_update({result["p_id"] for result in results})
    selected_ids.add(root_p_id)
    node_depths = {root_p_id: 0}
    node_depths.update({
        result["p_id"]: result["depth"]
        for result in results
        if result["p_id"] in selected_ids
    })

    traversed_edges = set()
    for row in traversal_rows:
        paper_id = _paper_id(row["p_id"])
        if paper_id == root_p_id or paper_id not in selected_ids:
            continue
        path = _path_ids(row["path"])
        for first, second in zip(path, path[1:]):
            if first not in selected_ids or second not in selected_ids:
                continue
            if direction == "forward":
                traversed_edges.add((first, second))
            else:
                traversed_edges.add((second, first))

    actual_edges = {
        (_paper_id(row["citing_p_id"]), _paper_id(row["cited_p_id"]))
        for row in citation_rows
    }
    edges = sorted(traversed_edges.intersection(actual_edges))
    incoming_counts = {}
    outgoing_counts = {}
    for citing_p_id, cited_p_id in edges:
        outgoing_counts[citing_p_id] = outgoing_counts.get(citing_p_id, 0) + 1
        incoming_counts[cited_p_id] = incoming_counts.get(cited_p_id, 0) + 1

    node_ids = sorted(selected_ids, key=lambda paper_id: (node_depths.get(paper_id, 0), paper_id))
    layout_graph = nx.DiGraph()
    layout_graph.add_nodes_from(
        (paper_id, {"depth": node_depths.get(paper_id, 0)})
        for paper_id in node_ids
    )
    layout_graph.add_edges_from(edges)
    layout_positions = nx.multipartite_layout(
        layout_graph,
        subset_key="depth",
        align="vertical",
        scale=1.5,
    )
    if direction == "reverse":
        layout_positions = {
            paper_id: (-position[0], position[1])
            for paper_id, position in layout_positions.items()
        }

    nodes = []
    for paper_id in node_ids:
        layer = node_depths.get(paper_id, 0)
        paper = papers[paper_id]
        title = str(paper.get("p_title") or "")
        year = paper.get("pub_year")
        x_position, y_position = layout_positions[paper_id]
        nodes.append({
            "id": paper_id,
            "title": title,
            "year": year,
            "depth": layer,
            "label": f"#{paper_id}",
            "x": float(x_position),
            "y": float(y_position),
            "is_root": paper_id == root_p_id,
            "incoming_count": incoming_counts.get(paper_id, 0),
            "outgoing_count": outgoing_counts.get(paper_id, 0),
        })

    reachable_count = len(results)
    return {
        "root_p_id": root_p_id,
        "direction": direction,
        "nodes": nodes,
        "edges": [{"citing_p_id": source, "cited_p_id": target} for source, target in edges],
        "results": results,
        "reachable_count": reachable_count,
        "direct_connections": sum(result["depth"] == 1 for result in results),
        "max_depth": max((result["depth"] for result in results), default=0),
        "graph_truncated": reachable_count > len(selected_ids) - 1,
    }


def citation_figure(graph):
    positions = {node["id"]: (node["x"], node["y"]) for node in graph["nodes"]}
    figure = go.Figure()
    graph_edges = [
        {
            "source": edge["citing_p_id"],
            "target": edge["cited_p_id"],
            "label": "CITES",
            "detail": (
                f"Paper #{edge['citing_p_id']} cites "
                f"paper #{edge['cited_p_id']}"
            ),
            "color": ui.GRAPH_EDGE,
        }
        for edge in graph["edges"]
    ]
    ui.add_graph_edges(
        figure,
        graph_edges,
        positions,
        directed=True,
        label_limit=15,
    )

    show_node_labels = len(graph["nodes"]) <= 40
    for depth in sorted({node["depth"] for node in graph["nodes"]}):
        group = [node for node in graph["nodes"] if node["depth"] == depth]
        is_root = depth == 0
        figure.add_trace(go.Scatter(
            x=[node["x"] for node in group],
            y=[node["y"] for node in group],
            mode="markers+text" if show_node_labels else "markers",
            name="Selected paper" if is_root else f"Depth {depth}",
            text=[node["label"] if show_node_labels else "" for node in group],
            textposition="bottom center",
            textfont={"size": 10, "color": ui.GRAPH_TEXT},
            customdata=[
                [
                    node["id"],
                    escape(node["title"]),
                    node["year"] or "Unknown",
                    node["depth"],
                    node.get("incoming_count", 0),
                    node.get("outgoing_count", 0),
                ]
                for node in group
            ],
            hovertemplate=(
                "Paper #%{customdata[0]}<br>%{customdata[1]}"
                "<br>Year: %{customdata[2]} · Depth: %{customdata[3]}"
                "<br>In-graph citations received: %{customdata[4]}"
                " · In-graph references: %{customdata[5]}<extra></extra>"
            ),
            marker={
                "size": [
                    38 if node["is_root"] else
                    22 + 2 * min(
                        8,
                        node.get("incoming_count", 0)
                        + node.get("outgoing_count", 0),
                    )
                    for node in group
                ],
                "color": ui.GRAPH_GOLD if is_root else _DEPTH_COLORS[(depth - 1) % len(_DEPTH_COLORS)],
                "line": {
                    "width": 2,
                    "color": ui.GRAPH_GOLD_BORDER if is_root else ui.GRAPH_CYAN_BORDER,
                },
            },
        ))

    depth_positions = {}
    for node in graph["nodes"]:
        depth_positions.setdefault(node["depth"], []).append(node["x"])
    layer_positions = {
        depth: sum(values) / len(values)
        for depth, values in depth_positions.items()
    }
    ordered_layers = sorted(layer_positions, key=lambda depth: layer_positions[depth])
    tick_values = [layer_positions[depth] for depth in ordered_layers]
    tick_text = [
        "Selected paper" if depth == 0 else f"Depth {depth}"
        for depth in ordered_layers
    ]
    height = min(1600, max(560, 420 + len(graph["nodes"]) * 20))
    figure.update_layout(
        height=height,
        margin={"l": 24, "r": 24, "t": 28, "b": 50},
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "left",
            "x": 0,
        },
        xaxis={
            "visible": True,
            "side": "top",
            "tickmode": "array",
            "tickvals": tick_values,
            "ticktext": tick_text,
            "showgrid": True,
            "gridcolor": "#ECEEF5",
            "zeroline": False,
            "title": "Traversal depth · arrows always point from citing to cited paper",
        },
        yaxis={"visible": False, "showgrid": False, "zeroline": False},
        hovermode="closest",
        dragmode="pan",
        showlegend=True,
    )
    ui.apply_plotly_theme(figure)
    return figure
