"""ui.graph_layout: positions for /graph, without the database (tag-themes-graph)."""

import itertools
import math
import time

from ui import graph_layout
from ui.graph_layout import HEIGHT, PAD, WIDTH, layout, tag_label_width, theme_label_width

from filaments.queries import GraphEdge, GraphNode


def node(name, count=1, theme=None, slot=None, loose=False):
    return GraphNode(name, count, theme, slot, loose)


def edge(a, b, shared=1, weight=1.0):
    a, b = sorted((a, b))
    return GraphEdge(a, b, shared, weight)


def sample():
    """Two themes with tight insides and no edge between them, plus a loose hub."""
    night = [node(n, 2, "Night", 0) for n in ("dreams", "ocean", "fear", "the-greys")]
    spirit = [node(n, 3, "Spirit", 1) for n in ("goddess", "surrender", "letting-go")]
    nodes = [*night, *spirit, node("journal", 8, loose=True)]
    edges = [edge(a.name, b.name) for a, b in itertools.combinations(night, 2)]
    edges += [edge(a.name, b.name) for a, b in itertools.combinations(spirit, 2)]
    edges += [edge("journal", "dreams", weight=0.3), edge("journal", "goddess", weight=0.3)]
    return nodes, edges


def test_empty():
    assert layout([], []).nodes == []


def test_single_node_is_inside():
    (placed,) = layout([node("solo", 1)], []).nodes
    assert 0 < placed.x < WIDTH and 0 < placed.y < HEIGHT


def test_same_input_same_picture():
    first, second = layout(*sample()), layout(*sample())
    assert [(n.x, n.y) for n in first.nodes] == [(n.x, n.y) for n in second.nodes]


def test_nodes_and_labels_inside_the_canvas():
    result = layout(*sample())
    for placed in result.nodes:
        assert placed.x - placed.r >= PAD - 0.5
        assert placed.x + placed.r + tag_label_width(placed.node.name) <= WIDTH - PAD + 0.5
        assert PAD - 0.5 <= placed.y - placed.r and placed.y + placed.r <= HEIGHT - PAD + 0.5
    for label in result.themes:
        half = theme_label_width(label.name) / 2
        assert PAD - 0.5 <= label.x - half and label.x + half <= WIDTH - PAD + 0.5
        assert label.y >= PAD


def _mean_distance(points_a, points_b):
    pairs = [(a, b) for a in points_a for b in points_b if a is not b]
    return sum(math.dist(a, b) for a, b in pairs) / len(pairs)


def test_themes_cluster():
    result = layout(*sample())
    at = {p.node.name: (p.x, p.y) for p in result.nodes}
    night = [at[n] for n in ("dreams", "ocean", "fear", "the-greys")]
    spirit = [at[n] for n in ("goddess", "surrender", "letting-go")]

    within = (_mean_distance(night, night) + _mean_distance(spirit, spirit)) / 2
    assert _mean_distance(night, spirit) > 1.5 * within


def test_neighbours_and_edges():
    result = layout(*sample())
    journal = next(p for p in result.nodes if p.node.name == "journal")
    assert journal.neighbours == ("dreams", "goddess")
    placed = {p.node.name: p for p in result.nodes}
    for e in result.edges:
        assert (e.x1, e.y1) == (placed[e.edge.a].x, placed[e.edge.a].y)
        assert (e.x2, e.y2) == (placed[e.edge.b].x, placed[e.edge.b].y)


def test_theme_labels_in_slot_order_above_their_tags():
    result = layout(*sample())
    assert [(t.name, t.slot) for t in result.themes] == [("Night", 0), ("Spirit", 1)]
    night_top = min(p.y - p.r for p in result.nodes if p.node.theme == "Night")
    assert result.themes[0].y < night_top


def test_node_radius_grows_and_is_capped():
    radius = graph_layout.node_radius
    assert radius(1) < radius(2) < radius(8)
    assert radius(1000) == radius(10_000)


def test_300_nodes_are_quick():
    nodes = [node(f"tag-{n}", 1 + n % 7, f"T{n % 12}", n % 12) for n in range(300)]
    edges = [edge(f"tag-{n}", f"tag-{(n * 7 + 1) % 300}", weight=0.5) for n in range(300)]
    edges = list({(e.a, e.b): e for e in edges if e.a != e.b}.values())

    started = time.perf_counter()
    layout(nodes, edges)
    assert time.perf_counter() - started < 2.0
