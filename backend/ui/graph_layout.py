"""Where each tag goes on `/graph` (roadmap step 20): a pure function, no database.

Themes decide what belongs together; this only decides where things are drawn. Each
theme's tags start around their theme's own anchor, chosen by its colour slot, so a theme
stays roughly in place as notes are added. networkx's force layout then pulls tags that
share notes together (stronger for higher weights). A fixed seed and iteration count make
the same input always give the same picture.
"""

import math
import zlib
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

import networkx as nx

from filaments.queries import GraphEdge, GraphNode

WIDTH = 960
HEIGHT = 640
PAD = 16  # space kept clear at every edge of the canvas
LABEL_GAP = 4  # between a node and its label
TAG_FONT_PX = 13
THEME_FONT_PX = 15
# Average advance per character, as a share of the font size (Inter / JetBrains Mono).
TAG_CHAR_EM = 0.56
THEME_CHAR_EM = 0.62
THEME_LABEL_RISE = 14  # theme name sits this far above its highest node

SEED = 20
ITERATIONS = 200
SAME_THEME_PULL = 0.3  # extra weight between tags of one theme (layout only, not drawn)
GRAVITY = 0.3  # every tag's weak spring to the centre (layout only)
THEME_GRAVITY = 1.2  # a themed tag's spring to its theme's anchor (layout only)
CENTRE = "\x00centre"  # hidden layout-only nodes; no tag can contain a NUL
ANCHOR_RADIUS = 1.1  # theme anchors on a circle of this radius, in layout units
JITTER = 0.18
GOLDEN_ANGLE = math.pi * (3 - math.sqrt(5))  # spreads any few slots around the circle


@dataclass(frozen=True)
class PlacedNode:
    node: GraphNode
    x: float
    y: float
    r: float
    neighbours: tuple[str, ...]


@dataclass(frozen=True)
class PlacedEdge:
    edge: GraphEdge
    x1: float
    y1: float
    x2: float
    y2: float


@dataclass(frozen=True)
class ThemeLabel:
    name: str
    slot: int
    x: float
    y: float


@dataclass(frozen=True)
class Layout:
    nodes: list[PlacedNode]
    edges: list[PlacedEdge]
    themes: list[ThemeLabel]
    width: int = WIDTH
    height: int = HEIGHT


def node_radius(count: int) -> float:
    """A node's radius in px for a tag on `count` notes: its area grows with the count,
    so a tag on 8 notes looks about twice as big as one on 2, and a very common tag
    can't swamp the picture."""
    return min(5 + 3 * math.sqrt(count), 20)


def tag_label_width(name: str) -> float:
    return len(name) * TAG_FONT_PX * TAG_CHAR_EM


def theme_label_width(name: str) -> float:
    return len(name) * THEME_FONT_PX * THEME_CHAR_EM


def _stable_unit(text: str, salt: str) -> float:
    """A number in [-1, 1) from `text`, the same on every run (unlike `hash()`)."""
    return zlib.crc32(f"{salt}:{text}".encode()) / 2**31 - 1


def _anchor(slot: int | None) -> tuple[float, float]:
    if slot is None:  # unthemed and loose tags start in the middle
        return 0.0, 0.0
    angle = slot * GOLDEN_ANGLE - math.pi / 2
    return ANCHOR_RADIUS * math.cos(angle), ANCHOR_RADIUS * math.sin(angle)


def _initial(node: GraphNode) -> tuple[float, float]:
    ax, ay = _anchor(node.slot)
    return ax + JITTER * _stable_unit(node.name, "x"), ay + JITTER * _stable_unit(node.name, "y")


def _positions(nodes: Sequence[GraphNode], edges: Sequence[GraphEdge]) -> dict[str, tuple]:
    graph = nx.Graph()
    graph.add_nodes_from(sorted(node.name for node in nodes))
    for edge in edges:
        graph.add_edge(edge.a, edge.b, weight=edge.weight)
    by_theme = defaultdict(list)
    for node in nodes:
        if node.theme is not None:
            by_theme[node.theme].append(node.name)
    for members in by_theme.values():
        members.sort()
        for i, a in enumerate(members):
            for b in members[i + 1 :]:
                weight = graph.edges[a, b]["weight"] if graph.has_edge(a, b) else 0.0
                graph.add_edge(a, b, weight=weight + SAME_THEME_PULL)
    if len(nodes) == 1:
        return {nodes[0].name: (0.0, 0.0)}
    # Gravity: a hidden centre node with a weak spring to every tag. Without it, a group
    # that shares no note with the rest (todo + work) drifts far off, and fitting the
    # canvas to it squeezes everything else into a corner. A theme's centre is its anchor,
    # so the same spring also keeps each theme on its own side.
    for theme, members in by_theme.items():
        anchor = f"{CENTRE}{theme}"
        graph.add_node(anchor)
        for name in members:
            graph.add_edge(anchor, name, weight=THEME_GRAVITY)
    graph.add_node(CENTRE)
    for node in nodes:
        graph.add_edge(CENTRE, node.name, weight=GRAVITY)
    slot_of = {node.theme: node.slot for node in nodes if node.theme is not None}
    start = {node.name: _initial(node) for node in nodes}
    start[CENTRE] = (0.0, 0.0)
    fixed = [CENTRE]
    for theme in by_theme:
        start[f"{CENTRE}{theme}"] = _anchor(slot_of[theme])
        fixed.append(f"{CENTRE}{theme}")
    # k: the ideal distance between nodes, loosened a little so labels have room.
    k = 2.4 / math.sqrt(len(nodes))
    placed = nx.spring_layout(graph, pos=start, fixed=fixed, k=k, iterations=ITERATIONS, seed=SEED)
    return {
        name: (float(x), float(y))
        for name, (x, y) in placed.items()
        if not str(name).startswith(CENTRE)
    }


def _fit(raw: dict[str, tuple], radii: dict[str, float]) -> dict:
    """Scale layout units to pixels so every node and its label (drawn to the right of
    the node) sit inside the canvas, with room above for theme labels."""
    xs = [x for x, _ in raw.values()]
    ys = [y for _, y in raw.values()]
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    r_max = max(radii.values())
    widest = max(radii[n] + LABEL_GAP + tag_label_width(n) for n in raw)
    left, right = PAD + r_max, WIDTH - PAD - widest
    top, bottom = PAD + THEME_FONT_PX + THEME_LABEL_RISE + r_max, HEIGHT - PAD - r_max

    def to_px(value: float, low: float, high: float, px_low: float, px_high: float) -> float:
        if high == low:
            return (px_low + px_high) / 2
        return px_low + (value - low) / (high - low) * (px_high - px_low)

    return {
        name: (to_px(x, min_x, max_x, left, right), to_px(y, min_y, max_y, top, bottom))
        for name, (x, y) in raw.items()
    }


def _theme_labels(placed: list[PlacedNode]) -> list[ThemeLabel]:
    groups: dict[str, list[PlacedNode]] = defaultdict(list)
    for item in placed:
        if item.node.theme is not None:
            groups[item.node.theme].append(item)
    labels = []
    for name, members in groups.items():
        half = theme_label_width(name) / 2
        centre = sum(m.x for m in members) / len(members)
        x = min(max(centre, PAD + half), WIDTH - PAD - half)
        y = max(min(m.y - m.r for m in members) - THEME_LABEL_RISE, PAD + THEME_FONT_PX)
        labels.append(ThemeLabel(name, members[0].node.slot, x, y))
    return sorted(labels, key=lambda label: label.slot)


def layout(nodes: Sequence[GraphNode], edges: Sequence[GraphEdge]) -> Layout:
    """Pixel positions for every tag, edge and theme label on a WIDTH × HEIGHT canvas."""
    if not nodes:
        return Layout([], [], [])
    radii = {node.name: node_radius(node.count) for node in nodes}
    at = _fit(_positions(nodes, edges), radii)
    neighbours = defaultdict(set)
    for edge in edges:
        neighbours[edge.a].add(edge.b)
        neighbours[edge.b].add(edge.a)
    placed = [
        PlacedNode(
            node,
            round(at[node.name][0], 1),
            round(at[node.name][1], 1),
            radii[node.name],
            tuple(sorted(neighbours[node.name])),
        )
        for node in nodes
    ]
    where = {item.node.name: item for item in placed}
    placed_edges = [
        PlacedEdge(e, where[e.a].x, where[e.a].y, where[e.b].x, where[e.b].y) for e in edges
    ]
    return Layout(placed, placed_edges, _theme_labels(placed))
