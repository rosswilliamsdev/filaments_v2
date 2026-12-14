"""`/graph`: the tag graph, the theme list and its edits (tag-themes-graph, step 20)."""

import re
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from filaments import services
from filaments.models import Filament, Tag, Theme
from schemas import FilamentCreate

pytestmark = pytest.mark.django_db

HTMX = {"HX-Request": "true"}


@pytest.fixture
def web():
    client = Client()
    client.force_login(get_user_model().objects.create_user("ross", password="pw"))
    return client


def note(*tags, title="Note") -> Filament:
    return services.create_filament(
        FilamentCreate(title=title, body="Body", tags=list(tags)), source=Filament.Source.CLAUDE
    )


def theme_of(name: str) -> str | None:
    tag = Tag.objects.select_related("theme").get(name=name)
    return tag.theme.name if tag.theme else None


@pytest.fixture
def themed():
    """Night (dreams, ocean), Spirit (goddess), journal loose, todo unthemed."""
    note("dreams", "ocean", "journal")
    note("dreams", "goddess", title="Second")
    note("todo", title="Third")
    services.assign_theme(["dreams", "ocean"], "Night")
    services.assign_theme(["goddess"], "Spirit")
    services.assign_theme(["journal"], None, loose=True)


# --- The page --------------------------------------------------------------------


def test_signed_out_goes_to_login():
    response = Client().get("/graph")
    assert response.status_code == 302
    assert response["Location"] == "/accounts/login/?next=/graph"


def test_empty(web):
    html = web.get("/graph").text
    assert "No tags yet. Tags appear here as notes are saved." in html
    assert "<svg" not in html


def test_nodes_edges_and_links(web, themed):
    response = web.get("/graph")

    assert response.status_code == 200
    html = response.text
    assert 'role="group" aria-label="Tag graph" aria-describedby="theme-list"' in html
    assert '<a href="/?tag=dreams" aria-label="dreams, 2 notes">' in html
    assert '<a href="/?tag=ocean" aria-label="ocean, 1 note">' in html
    assert 'data-a="dreams" data-b="ocean"' in html
    assert 'data-a="dreams" data-b="goddess"' in html
    assert 'data-a="goddess" data-b="dreams"' not in html  # pairs are sorted: a < b
    assert 'data-a="dreams" data-b="journal"' in html
    assert 'data-tag="dreams" data-neighbours="goddess journal ocean"' in html


def test_colours_and_fading(web, themed):
    html = web.get("/graph").text

    night = Theme.objects.get(name="Night").slot
    assert f'class="graph-node slot-{night}" data-tag="dreams"' in html
    assert 'class="graph-node" data-tag="todo"' in html  # unthemed: the grey fallback
    assert 'class="graph-node graph-loose" data-tag="journal"' in html
    assert re.search(r'class="graph-edge graph-loose" data-a="dreams" data-b="journal"', html)
    assert re.search(rf'<text class="graph-theme-label slot-{night}"[^>]*>Night</text>', html)


def test_deleted_notes_are_left_out(web):
    note("dreams")
    services.soft_delete_filament(note("fashion", title="Gone"))

    html = web.get("/graph").text
    assert 'data-tag="dreams"' in html and 'data-tag="fashion"' not in html


def test_drawing_hidden_on_phones_and_list_always_there(web, themed):
    html = web.get("/graph").text
    assert re.search(r'<div class="hidden [^"]*md:block">\s*<svg', html)
    assert 'id="theme-list"' in html


def test_same_layout_twice(web, themed):
    circles = re.compile(r'<circle cx="([\d.]+)" cy="([\d.]+)"')
    assert circles.findall(web.get("/graph").text) == circles.findall(web.get("/graph").text)


def test_list_order(web, themed):
    html = web.get("/graph").text
    order = [html.index(heading) for heading in (">Night<", ">Spirit<", "No theme yet", "Loose<")]
    assert order == sorted(order)
    assert '<a href="/?tag=todo" class="tag tag-hit">todo</a>' in html


def test_graph_script_on_graph_and_home(web, themed):
    # Step 21: the home page's empty pane draws the graph too, so base.html loads it.
    assert "js/graph.js" in web.get("/graph").text
    assert "js/graph.js" in web.get("/").text


def test_label_text_is_escaped(web):
    note("dreams")
    services.assign_theme(["dreams"], "<b>Night</b>")

    html = web.get("/graph").text
    assert "<b>Night</b>" not in html and "&lt;b&gt;Night&lt;/b&gt;" in html


# --- Rename a theme --------------------------------------------------------------


def test_rename_without_htmx_redirects(web, themed):
    response = web.post("/graph/themes", {"theme": "Night", "new_name": "The Deep"})

    assert (response.status_code, response["Location"]) == (303, "/graph")
    assert theme_of("dreams") == "The Deep"


def test_rename_with_htmx_returns_the_section(web, themed):
    response = web.post("/graph/themes", {"theme": "Night", "new_name": "The Deep"}, headers=HTMX)

    assert response.status_code == 200
    assert 'id="graph-section"' in response.text and "<html" not in response.text
    assert ">The Deep</text>" in response.text


def test_rename_to_a_taken_name(web, themed):
    response = web.post("/graph/themes", {"theme": "Night", "new_name": "spirit"}, headers=HTMX)

    assert response.status_code == 422
    assert "There&#x27;s already a theme Spirit; move the tags instead" in response.text
    assert 'value="spirit"' in response.text  # what was typed is kept
    assert theme_of("dreams") == "Night"


def test_rename_too_long(web, themed):
    response = web.post("/graph/themes", {"theme": "Night", "new_name": "x" * 41})

    assert response.status_code == 422
    assert "Theme names are at most 40 characters" in response.text
    assert "<html" in response.text  # no HTMX: the whole page comes back


# --- Move a tag ------------------------------------------------------------------


def test_move_to_another_theme(web, themed):
    response = web.post("/graph/tags", {"tag": "ocean", "target": "theme:Spirit"}, headers=HTMX)

    assert response.status_code == 200
    assert theme_of("ocean") == "Spirit"
    spirit = Theme.objects.get(name="Spirit").slot
    assert f'class="graph-node slot-{spirit}" data-tag="ocean"' in response.text


def test_move_to_a_new_theme(web, themed):
    web.post("/graph/tags", {"tag": "todo", "target": "__new__", "new_theme": "Days"})
    assert theme_of("todo") == "Days"


def test_move_to_no_theme_and_to_loose(web, themed):
    web.post("/graph/tags", {"tag": "ocean", "target": "__none__"})
    ocean = Tag.objects.get(name="ocean")
    assert (ocean.theme, ocean.loose) == (None, False)

    web.post("/graph/tags", {"tag": "ocean", "target": "__loose__"})
    assert Tag.objects.get(name="ocean").loose is True


def test_moving_the_last_tag_deletes_the_theme(web, themed):
    web.post("/graph/tags", {"tag": "goddess", "target": "theme:Night"})
    assert not Theme.objects.filter(name="Spirit").exists()


def test_move_refused_at_the_limit(web, themed):
    names = [f"tag-{n}" for n in range(10)]
    note(*names[:8], title="Many")
    note(*names[8:], title="More")
    for n, name in enumerate(names):
        services.assign_theme([name], f"Theme {n}")  # 12 themes in all

    response = web.post(
        "/graph/tags", {"tag": "todo", "target": "__new__", "new_theme": "Days"}, headers=HTMX
    )

    assert response.status_code == 422
    assert "There are already 12 themes; use one of them" in response.text
    assert 'value="Days"' in response.text
    assert theme_of("todo") is None


def test_move_unknown_tag(web, themed):
    response = web.post("/graph/tags", {"tag": "nope", "target": "theme:Night"}, headers=HTMX)
    assert response.status_code == 422


def test_move_select_marks_the_current_theme(web, themed):
    html = web.get("/graph").text
    assert '<option value="theme:Night" selected>Night</option>' in html
    assert '<option value="__loose__" selected>' in html  # journal's form


def test_a_theme_named_like_a_choice_is_still_a_theme(web, themed):
    """Review fix: theme options are prefixed, so a theme called __loose__ can be chosen."""
    services.assign_theme(["goddess"], "__loose__")

    web.post("/graph/tags", {"tag": "ocean", "target": "theme:__loose__"})

    ocean = Tag.objects.select_related("theme").get(name="ocean")
    assert (ocean.theme.name, ocean.loose) == ("__loose__", False)


@pytest.mark.parametrize("url", ["/graph/themes", "/graph/tags"])
def test_signed_out_edit_gets_401_with_htmx(url):
    assert Client().post(url, {}, headers=HTMX).status_code == 401


# --- The entrance animation (graph-entrance-animation, step 22) ----------------------
# The motion itself runs in the browser (checked by hand, docs/roadmap.md step 22); these
# check what the server controls: the script can hide the graph before the first paint,
# and without JavaScript nothing is hidden.

GRAPH_SCRIPT = re.compile(r"<script[^>]*js/graph\.js[^>]*>")


@pytest.mark.parametrize("url", ["/graph", "/"])
def test_graph_script_runs_before_first_paint(web, themed, url):
    tags = GRAPH_SCRIPT.findall(web.get(url).text)
    assert len(tags) == 1
    assert "defer" not in tags[0] and "async" not in tags[0]


@pytest.mark.parametrize("url", ["/graph", "/"])
def test_graph_not_hidden_without_javascript(web, themed, url):
    html = web.get(url).text
    assert "data-graph" in html
    # The gate attributes are only ever set by graph.js.
    assert "data-graph-ready" not in html and "data-graph-motion" not in html


def test_css_gate_needs_the_script():
    from tests.test_web_mobile import SOURCE_CSS

    css = re.sub(r"/\*.*?\*/", "", SOURCE_CSS.read_text(encoding="utf-8"), flags=re.S)
    hiding = re.findall(r"([^{}]*)\{\s*visibility:\s*hidden", css)
    graph_rules = [selector.strip() for selector in hiding if "data-graph" in selector]
    assert graph_rules == ["[data-graph-motion] [data-graph]:not([data-graph-ready])"]


def test_ripple_style_beats_the_dot_style():
    # The ripple <circle> sits in the node's <g>: its ring style must outrank
    # `.graph-node circle` (the dot's fill), or each ripple is drawn as a filled disc.
    from tests.test_web_mobile import SOURCE_CSS

    css = re.sub(r"/\*.*?\*/", "", SOURCE_CSS.read_text(encoding="utf-8"), flags=re.S)

    def specificity(selector: str) -> tuple[int, int]:
        classes = len(re.findall(r"[.:\[]", selector))
        types = len(re.findall(r"(?:^|[\s>+~])[a-z]+", selector))
        return classes, types

    rules = {s.strip(): body for s, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)}
    ripple = next(s for s, body in rules.items() if "graph-ripple" in s and "fill: none" in body)
    assert specificity(ripple) > specificity(".graph-node circle")


# --- Idle drift (step 23) ------------------------------------------------------------
# The drift is all in graph.js; the server's part is to draw a still graph, so that
# without JavaScript (or with reduced motion) nothing moves.

GRAPH_JS = Path(__file__).resolve().parents[1] / "ui" / "static" / "js" / "graph.js"


@pytest.mark.parametrize("url", ["/graph", "/"])
def test_graph_drawn_still(web, themed, url):
    html = web.get(url).text
    nodes = re.findall(r'<g class="graph-node[^>]*>', html)
    assert nodes
    assert not any("transform" in node for node in nodes)


def test_drift_respects_reduced_motion():
    # A source check (no JS runner): the drift never starts, and stops on its next frame,
    # when reduced motion is on. The behaviour itself is checked by hand (roadmap step 23).
    script = GRAPH_JS.read_text(encoding="utf-8")
    for fn in ("function startDrift(", "function driftStep("):
        body = script[script.index(fn) :]
        body = body[: body.index("\n  function ", 1)]
        assert re.search(r"if \(reducedMotion\.matches\b", body), fn
