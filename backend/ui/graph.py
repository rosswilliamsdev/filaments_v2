"""`/graph`: the tag graph and the theme list (openspec tag-graph, roadmap step 20).

The drawing is inline SVG laid out on the server (`ui.graph_layout`), so it works without
JavaScript; `static/js/graph.js` only adds neighbour highlighting. The theme list beside it
is the text version, and its two small forms rename a theme and move a tag. They post to
`/graph/themes` and `/graph/tags`, call the same services as the API, and answer HTMX with
the section again (422 with the message beside the field when refused), or otherwise with
a 303 back to `/graph`.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from functools import lru_cache

from django.shortcuts import redirect, render
from django.views import View
from pydantic import ValidationError

from filaments import services
from filaments.models import Theme
from filaments.queries import GraphEdge, GraphNode, tag_graph
from schemas import ThemeAssign, ThemeRename, normalize_tag
from ui.feed import feed_url
from ui.graph_layout import LABEL_GAP, Layout, layout
from ui.views import HtmxLoginRequiredMixin, _never_cached

# The tag form's choices. An existing theme is sent as THEME_PREFIX + its name, so no
# theme name (even "__new__") can be mistaken for one of the others.
THEME_PREFIX = "theme:"
NEW_THEME = "__new__"
NO_THEME = "__none__"
LOOSE = "__loose__"


@dataclass
class FormError:
    """A refused edit: which form (`theme:<name>` or `tag:<name>`), the message, and what
    was typed, so the form comes back as the user left it."""

    key: str
    message: str
    typed: dict[str, str] = field(default_factory=dict)


def _count_label(count: int) -> str:
    return f"{count} note" if count == 1 else f"{count} notes"


def _tag_item(node: GraphNode, error: FormError | None) -> dict:
    key = f"tag:{node.name}"
    mine = error if error and error.key == key else None
    return {
        "name": node.name,
        "count": node.count,
        "url": feed_url(tags=[node.name]),
        "current": (
            THEME_PREFIX + node.theme if node.theme else (LOOSE if node.loose else NO_THEME)
        ),
        "error": mine.message if mine else "",
        "typed": mine.typed if mine else {},
    }


@lru_cache(maxsize=4)
def _cached_layout(nodes: tuple[GraphNode, ...], edges: tuple[GraphEdge, ...]) -> Layout:
    """`layout()` is deterministic and its inputs are frozen, so the same tags, themes and
    edges reuse the last result. Since step 21 every home load, close and delete draws
    the graph, and a spring layout takes ~150 ms at 50 tags and ~800 ms at 300. Any
    change to a tag, theme or note's tags changes the key. The result is only read."""
    return layout(nodes, edges)


def _drawing(nodes: list[GraphNode], edges: list[GraphEdge]) -> dict:
    """The SVG's data for these nodes and edges: what `graph_drawing.html` draws."""
    drawn = _cached_layout(tuple(nodes), tuple(edges))
    loose = {node.name for node in nodes if node.loose}

    svg_nodes = [
        {
            "name": p.node.name,
            "slot": p.node.slot,
            "loose": p.node.loose,
            "x": p.x,
            "y": p.y,
            "r": round(p.r, 1),
            "label_x": round(p.x + p.r + LABEL_GAP, 1),
            "url": feed_url(tags=[p.node.name]),
            "aria": f"{p.node.name}, {_count_label(p.node.count)}",
            "neighbours": " ".join(p.neighbours),
        }
        for p in drawn.nodes
    ]
    svg_edges = [
        {
            "a": e.edge.a,
            "b": e.edge.b,
            "x1": e.x1,
            "y1": e.y1,
            "x2": e.x2,
            "y2": e.y2,
            "width": round(0.75 + 2.25 * e.edge.weight, 2),
            "loose": e.edge.a in loose or e.edge.b in loose,
        }
        for e in drawn.edges
    ]
    return {
        "width": drawn.width,
        "height": drawn.height,
        "nodes": svg_nodes,
        "edges": svg_edges,
        "themes": drawn.themes,
    }


def drawing_context() -> dict:
    """The graph alone (no theme list): for the home page's empty detail pane (step 21).
    Built by the same code as `/graph`, so the two drawings can't drift."""
    nodes, edges = tag_graph()
    return {"graph": _drawing(nodes, edges), "has_tags": bool(nodes)}


def _context(error: FormError | None = None) -> dict:
    nodes, edges = tag_graph()

    # The list: themes in slot order, each with its tags most used first; then the rest.
    by_theme: dict[str, list[GraphNode]] = defaultdict(list)
    for node in nodes:  # already most used first, then by name
        if node.theme is not None:
            by_theme[node.theme].append(node)
    themes = []
    for theme in Theme.objects.filter(name__in=by_theme):
        key = f"theme:{theme.name}"
        mine = error if error and error.key == key else None
        themes.append(
            {
                "name": theme.name,
                "slot": theme.slot,
                "tags": [_tag_item(node, error) for node in by_theme[theme.name]],
                "error": mine.message if mine else "",
                "typed": mine.typed if mine else {},
            }
        )
    return {
        "graph": _drawing(nodes, edges),
        "themes": themes,
        "unthemed": [_tag_item(n, error) for n in nodes if n.theme is None and not n.loose],
        "loose": [_tag_item(n, error) for n in nodes if n.loose],
        "theme_choices": [
            {"value": THEME_PREFIX + name, "name": name}
            for name in Theme.objects.filter(name__in=by_theme).values_list("name", flat=True)
        ],
        "has_tags": bool(nodes),
        "NEW_THEME": NEW_THEME,
        "NO_THEME": NO_THEME,
        "LOOSE": LOOSE,
    }


def _page(request, error: FormError | None = None, status: int = 200):
    """The section alone for an HTMX edit, else the whole page."""
    partial = request.method == "POST" and bool(request.headers.get("HX-Request"))
    template = "ui/partials/graph_section.html" if partial else "ui/graph.html"
    return _never_cached(render(request, template, _context(error), status=status))


def _first_message(exc: ValidationError) -> str:
    return str(exc.errors()[0]["msg"])


class _GraphEdit(HtmxLoginRequiredMixin, View):
    """A theme edit from the list. Subclasses return a FormError, or None when saved."""

    def post(self, request):
        error = self.apply(request.POST)
        if error is not None:
            return _page(request, error, status=422)
        if request.headers.get("HX-Request"):
            return _page(request)
        response = redirect("graph")
        response.status_code = 303  # see other: the next GET shows the change
        return _never_cached(response)

    def apply(self, form) -> FormError | None:
        raise NotImplementedError


class GraphView(HtmxLoginRequiredMixin, View):
    def get(self, request):
        return _page(request)


class ThemeRenameView(_GraphEdit):
    """POST `/graph/themes`: `theme` (its current name) and `new_name`."""

    def apply(self, form) -> FormError | None:
        theme, new_name = form.get("theme", ""), form.get("new_name", "")
        key = f"theme:{theme}"
        try:
            data = ThemeRename(theme=theme, new_name=new_name)
            services.rename_theme(data.theme, data.new_name)
        except ValidationError as exc:
            return FormError(key, _first_message(exc), {"new_name": new_name})
        except services.ThemeError as exc:
            return FormError(key, str(exc), {"new_name": new_name})
        return None


class TagThemeView(_GraphEdit):
    """POST `/graph/tags`: `tag`, `target` (THEME_PREFIX + a theme's name, NEW_THEME,
    NO_THEME or LOOSE) and `new_theme` (the name, when `target` is NEW_THEME)."""

    def apply(self, form) -> FormError | None:
        tag, target = form.get("tag", ""), form.get("target", "")
        new_theme = form.get("new_theme", "")
        key = f"tag:{tag}"
        typed = {"target": target, "new_theme": new_theme}
        try:
            if target == NO_THEME:
                services.assign_theme([normalize_tag(tag)], None)
            elif target == LOOSE:
                data = ThemeAssign(tags=[tag], loose=True)
                services.assign_theme(data.tags, None, loose=True)
            else:
                name = new_theme if target == NEW_THEME else target.removeprefix(THEME_PREFIX)
                data = ThemeAssign(tags=[tag], theme=name)
                services.assign_theme(data.tags, data.theme)
        except ValidationError as exc:
            return FormError(key, _first_message(exc), typed)
        except ValueError as exc:  # normalize_tag
            return FormError(key, str(exc), typed)
        except (services.TagNotFound, services.ThemeError) as exc:
            return FormError(key, str(exc), typed)
        return None
