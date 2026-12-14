"""The tag graph in the home page's empty detail pane (auto-tidy-graph-home, step 21)."""

import re

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from filaments import services
from filaments.models import Filament
from schemas import FilamentCreate

pytestmark = pytest.mark.django_db

ORIGIN = "https://myfilaments.dev"


@pytest.fixture
def web():
    client = Client()
    client.force_login(get_user_model().objects.create_user("ross", password="pw"))
    return client


def note(*tags, title="Note") -> Filament:
    return services.create_filament(
        FilamentCreate(title=title, body="Body", tags=list(tags)), source=Filament.Source.CLAUDE
    )


def pane_headers(current: str) -> dict:
    return {"HX-Request": "true", "HX-Target": "detail-pane", "HX-Current-URL": ORIGIN + current}


def home_graph(html: str) -> str:
    """The pane's graph block, or '' when the pane doesn't show it."""
    match = re.search(r'<div id="home-graph".*?(?=</section>|\Z)', html, re.S)
    return match.group(0) if match else ""


def node_positions(html: str) -> list[tuple[str, str, str]]:
    return re.findall(r'data-tag="([^"]+)".*?<circle cx="([^"]+)" cy="([^"]+)"', html, re.S)


@pytest.fixture
def themed():
    note("dreams", "ocean", "journal")
    note("dreams", "goddess", title="Second")
    services.assign_theme(["dreams", "ocean"], "Night")
    services.assign_theme(["journal"], None, loose=True)


# --- When it shows ------------------------------------------------------------------


def test_home_shows_the_graph(web, themed):
    graph = home_graph(web.get("/").text)

    assert graph
    assert "Select a filament to read it." not in graph
    assert '<svg class="graph-canvas"' in graph and 'aria-label="Tag graph"' in graph
    assert "aria-describedby" not in graph  # no theme list here to point at
    assert '<a href="/?tag=dreams" aria-label="dreams, 2 notes">' in graph
    assert 'class="graph-node slot-0"' in graph  # Night's colour
    assert '<a href="/graph"' in graph and ">Themes</a>" in graph
    assert "<form" not in graph  # theme edits stay on /graph


def test_hidden_on_phones(web, themed):
    graph = home_graph(web.get("/").text)
    classes = re.match(r'<div id="home-graph" class="([^"]+)"', graph).group(1).split()
    assert "hidden" in classes and "md:flex" in classes


def test_same_picture_as_graph_page(web, themed):
    home = node_positions(home_graph(web.get("/").text))
    page = node_positions(web.get("/graph").text)
    assert home and sorted(home) == sorted(page)


def test_no_tags(web):
    graph = home_graph(web.get("/").text)
    assert "No tags yet. Tags appear here as notes are saved." in graph
    assert "<svg" not in graph


def test_not_with_a_filament_open(web, themed):
    filament = Filament.objects.get(title="Note")
    assert not home_graph(web.get(f"/filaments/{filament.pk}").text)


def test_not_for_a_missing_filament(web, themed):
    response = web.get("/filaments/00000000-0000-0000-0000-000000000000")
    assert response.status_code == 404
    assert "doesn't exist or was deleted" in response.text
    assert not home_graph(response.text)


def test_close_returns_the_graph(web, themed):
    filament = Filament.objects.get(title="Note")
    response = web.get("/", headers=pane_headers(f"/filaments/{filament.pk}"))

    assert response.status_code == 200
    assert 'data-tag="dreams"' in home_graph(response.text)


def test_delete_returns_the_graph_without_the_deleted_tags(web, themed):
    filament = note("fashion", title="Only fashion")
    assert 'data-tag="fashion"' in home_graph(web.get("/").text)

    response = web.post(
        f"/filaments/{filament.pk}/delete", headers=pane_headers(f"/filaments/{filament.pk}")
    )

    graph = home_graph(response.text)
    assert 'data-tag="dreams"' in graph
    assert 'data-tag="fashion"' not in graph


def test_graph_script_loaded_on_the_shell(web):
    assert 'src="/static/js/graph.js"' in web.get("/").text


def test_graph_page_keeps_its_text_alternative(web, themed):
    html = web.get("/graph").text
    assert 'aria-describedby="theme-list"' in html
    assert html.count('src="/static/js/graph.js"') == 1


def test_layout_reused_until_the_graph_changes(web, themed, monkeypatch):
    # Every home load draws the graph (step 21); the same data reuses the layout.
    import ui.graph

    calls = []
    real = ui.graph.layout
    monkeypatch.setattr(ui.graph, "layout", lambda n, e: calls.append(1) or real(n, e))
    ui.graph._cached_layout.cache_clear()

    first = web.get("/").text
    second = web.get("/").text
    assert len(calls) == 1 and node_positions(first) == node_positions(second)

    services.assign_theme(["goddess"], "Spirit")  # a theme change is a new picture
    assert "slot-1" in home_graph(web.get("/").text)
    assert len(calls) == 2
