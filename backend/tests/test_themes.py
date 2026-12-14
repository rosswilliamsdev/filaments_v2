"""Themes: the model, services, graph query and /api/themes (tag-themes-graph, step 20)."""

import json

import pytest
from django.db import IntegrityError, connection, transaction
from django.test.utils import CaptureQueriesContext

from filaments import queries, services
from filaments.models import Filament, Tag, Theme
from schemas import FilamentCreate

pytestmark = pytest.mark.django_db

CLAUDE = Filament.Source.CLAUDE


def note(*tags, title="Note") -> Filament:
    return services.create_filament(
        FilamentCreate(title=title, body="Body", tags=list(tags)), source=CLAUDE
    )


def theme_of(name: str) -> str | None:
    tag = Tag.objects.select_related("theme").get(name=name)
    return tag.theme.name if tag.theme else None


def post(client, url, payload):
    return client.post(url, json.dumps(payload), content_type="application/json")


# --- Model -----------------------------------------------------------------------


def test_theme_names_unique_ignoring_case():
    Theme.objects.create(name="Night", slot=0)
    with pytest.raises(IntegrityError), transaction.atomic():
        Theme.objects.create(name="night", slot=1)


def test_slots_unique_and_in_range():
    Theme.objects.create(name="Night", slot=0)
    with pytest.raises(IntegrityError), transaction.atomic():
        Theme.objects.create(name="Spirit", slot=0)
    with pytest.raises(IntegrityError), transaction.atomic():
        Theme.objects.create(name="Spirit", slot=12)


def test_a_loose_tag_has_no_theme():
    theme = Theme.objects.create(name="Night", slot=0)
    with pytest.raises(IntegrityError), transaction.atomic():
        Tag.objects.create(name="journal", theme=theme, loose=True)


def test_deleting_a_theme_keeps_its_tags():
    theme = Theme.objects.create(name="Night", slot=0)
    Tag.objects.create(name="ocean", theme=theme)
    theme.delete()
    assert theme_of("ocean") is None


# --- assign_theme ----------------------------------------------------------------


def test_new_theme_is_made_with_both_tags():
    note("lyrics", "songwriting")

    theme = services.assign_theme(["lyrics", "songwriting"], "Music")

    assert (theme.name, theme.slot) == ("Music", 0)
    assert theme_of("lyrics") == theme_of("songwriting") == "Music"


def test_existing_theme_reused_ignoring_case_and_keeps_its_spelling():
    note("dreams", "ocean")
    services.assign_theme(["dreams"], "Night")

    theme = services.assign_theme(["ocean"], "night")

    assert theme.name == "Night"
    assert Theme.objects.count() == 1
    assert theme_of("ocean") == "Night"


def test_one_theme_per_tag():
    note("dreams")
    services.assign_theme(["dreams"], "Night")
    services.assign_theme(["dreams"], "Spirit")

    assert theme_of("dreams") == "Spirit"


def test_loose_clears_the_theme():
    note("journal", "dreams")
    services.assign_theme(["journal", "dreams"], "Night")

    assert services.assign_theme(["journal"], None, loose=True) is None

    journal = Tag.objects.get(name="journal")
    assert (journal.theme, journal.loose) == (None, True)


def test_theming_a_loose_tag_clears_loose():
    note("journal")
    services.assign_theme(["journal"], None, loose=True)
    services.assign_theme(["journal"], "Days")

    assert Tag.objects.get(name="journal").loose is False


def test_no_theme_clears_both():
    note("ocean")
    services.assign_theme(["ocean"], "Night")
    services.assign_theme(["ocean"], None)

    ocean = Tag.objects.get(name="ocean")
    assert (ocean.theme, ocean.loose) == (None, False)


def test_unknown_tag_changes_nothing():
    note("ocean")

    with pytest.raises(services.TagNotFound) as exc:
        services.assign_theme(["ocean", "oceans"], "Night")

    assert str(exc.value) == "There's no tag oceans"
    assert theme_of("ocean") is None
    assert not Theme.objects.exists()


def test_emptied_theme_is_deleted():
    note("lyrics", "dreams")
    services.assign_theme(["lyrics"], "Music")
    services.assign_theme(["lyrics"], "Night")

    assert list(Theme.objects.values_list("name", flat=True)) == ["Night"]


def test_theme_limit():
    names = [f"tag-{n}" for n in range(13)]
    note(*names[:8])
    note(*names[8:])
    for n in range(12):
        services.assign_theme([names[n]], f"Theme {n}")

    with pytest.raises(services.ThemeLimit) as exc:
        services.assign_theme([names[12]], "Thirteenth")

    assert str(exc.value) == "There are already 12 themes; use one of them"
    assert theme_of(names[12]) is None
    # A 13th tag can still join an existing theme.
    services.assign_theme([names[12]], "Theme 3")
    assert theme_of(names[12]) == "Theme 3"


def test_slot_is_reused_and_others_keep_theirs():
    note("a-tag", "b-tag", "c-tag")
    services.assign_theme(["a-tag"], "A")
    services.assign_theme(["b-tag"], "B")
    services.assign_theme(["a-tag"], "B")  # A is emptied and deleted, freeing slot 0

    c = services.assign_theme(["c-tag"], "C")

    assert Theme.objects.get(name="B").slot == 1
    assert c.slot == 0


# --- rename_theme ----------------------------------------------------------------


def test_rename_keeps_tags_and_slot():
    note("dreams")
    theme = services.assign_theme(["dreams"], "Night")

    assert services.rename_theme("night", "The Deep") == ("Night", "The Deep")

    renamed = Theme.objects.get()
    assert (renamed.pk, renamed.name, renamed.slot) == (theme.pk, "The Deep", theme.slot)
    assert theme_of("dreams") == "The Deep"


def test_rename_case_only_is_allowed():
    note("dreams")
    services.assign_theme(["dreams"], "night")
    services.rename_theme("night", "Night")
    assert Theme.objects.get().name == "Night"


def test_rename_to_a_taken_name():
    note("dreams", "goddess")
    services.assign_theme(["dreams"], "Night")
    services.assign_theme(["goddess"], "Spirit")

    with pytest.raises(services.ThemeNameTaken) as exc:
        services.rename_theme("Night", "spirit")

    assert str(exc.value) == "There's already a theme Spirit; move the tags instead"


def test_rename_unknown_theme():
    with pytest.raises(services.ThemeNotFound) as exc:
        services.rename_theme("Nite", "Night")
    assert str(exc.value) == "There's no theme Nite"


# --- Merging keeps themes --------------------------------------------------------


def test_merge_carries_the_theme_over():
    note("dreams")
    Tag.objects.create(name="dream")
    services.assign_theme(["dreams"], "Night")

    services.merge_tags("dreams", "dream")

    assert theme_of("dream") == "Night"


def test_merge_carries_loose_over():
    note("journals")
    Tag.objects.create(name="journal")
    services.assign_theme(["journals"], None, loose=True)

    services.merge_tags("journals", "journal")

    assert Tag.objects.get(name="journal").loose is True


def test_merge_target_keeps_its_theme_and_empty_theme_goes():
    note("dreams")
    note("goddess", title="Second").tags.add(Tag.objects.create(name="dream"))
    services.assign_theme(["dreams"], "Night")
    services.assign_theme(["dream"], "Spirit")

    services.merge_tags("dreams", "dream")

    assert theme_of("dream") == "Spirit"
    assert not Theme.objects.filter(name="Night").exists()


# --- unthemed_tags and tag_counts ------------------------------------------------


def test_unthemed_tags_on_the_filament():
    note("dreams", "journal")
    services.assign_theme(["dreams"], "Night")
    services.assign_theme(["journal"], None, loose=True)

    filament = note("dreams", "journal", "ocean", "fear", title="Second")

    assert sorted(filament.unthemed_tags) == ["fear", "ocean"]


def test_tag_counts_include_theme_and_loose():
    note("dreams", "journal", "todo")
    note("dreams", title="Second")
    services.assign_theme(["dreams"], "Night")
    services.assign_theme(["journal"], None, loose=True)

    assert queries.tag_counts() == [
        {"name": "dreams", "count": 2, "theme": "Night", "loose": False},
        {"name": "journal", "count": 1, "theme": None, "loose": True},
        {"name": "todo", "count": 1, "theme": None, "loose": False},
    ]


# --- tag_graph -------------------------------------------------------------------


def test_graph_edge_from_a_shared_note():
    note("dreams", "ocean")
    services.assign_theme(["dreams", "ocean"], "Night")

    nodes, edges = queries.tag_graph()

    assert [(n.name, n.count, n.theme, n.slot, n.loose) for n in nodes] == [
        ("dreams", 1, "Night", 0, False),
        ("ocean", 1, "Night", 0, False),
    ]
    assert [(e.a, e.b, e.shared, e.weight) for e in edges] == [("dreams", "ocean", 1, 1.0)]


def test_graph_weight_is_ochiai():
    # journal on 8 notes, dreams on 5, sharing 3: 3 / sqrt(40) = 0.474.
    for n in range(3):
        note("journal", "dreams", title=f"Both {n}")
    for n in range(5):
        note("journal", title=f"Journal {n}")
    for n in range(2):
        note("dreams", title=f"Dream {n}")

    _, edges = queries.tag_graph()

    (edge,) = edges
    assert (edge.a, edge.b, edge.shared) == ("dreams", "journal", 3)
    assert round(edge.weight, 3) == 0.474


def test_graph_ignores_deleted_notes():
    note("dreams", "ocean")
    services.soft_delete_filament(note("dreams", "fashion", title="Gone"))

    nodes, edges = queries.tag_graph()

    assert [n.name for n in nodes] == ["dreams", "ocean"]
    assert [(e.a, e.b) for e in edges] == [("dreams", "ocean")]


def test_graph_no_self_edges_or_duplicates():
    note("a-tag", "b-tag", "c-tag")
    note("a-tag", "b-tag", title="Second")

    _, edges = queries.tag_graph()

    assert [(e.a, e.b, e.shared) for e in edges] == [
        ("a-tag", "b-tag", 2),
        ("a-tag", "c-tag", 1),
        ("b-tag", "c-tag", 1),
    ]


def test_graph_empty():
    assert queries.tag_graph() == ([], [])


# --- API -------------------------------------------------------------------------


def test_api_assign(client):
    note("ocean", "fear")

    response = post(client, "/api/themes/assign", {"tags": ["Ocean", "fear"], "theme": "Night"})

    assert response.status_code == 200
    assert response.json() == {"tags": ["ocean", "fear"], "theme": "Night", "loose": False}
    assert theme_of("ocean") == "Night"


def test_api_assign_loose(client):
    note("journal")

    response = post(client, "/api/themes/assign", {"tags": ["journal"], "loose": True})

    assert response.json() == {"tags": ["journal"], "theme": None, "loose": True}


def test_api_assign_unknown_tag(client):
    response = post(client, "/api/themes/assign", {"tags": ["oceans"], "theme": "Night"})

    assert (response.status_code, response.json()) == (404, {"detail": "There's no tag oceans"})


def test_api_assign_limit(client):
    names = [f"tag-{n}" for n in range(13)]
    note(*names[:8])
    note(*names[8:])
    for n in range(12):
        services.assign_theme([names[n]], f"Theme {n}")

    response = post(client, "/api/themes/assign", {"tags": [names[12]], "theme": "New"})

    assert response.status_code == 422
    assert response.json() == {"detail": "There are already 12 themes; use one of them"}


def test_api_assign_validation(client):
    response = post(client, "/api/themes/assign", {"tags": ["ocean"], "theme": "x" * 41})

    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == "Theme names are at most 40 characters"


def test_api_rename(client):
    note("dreams")
    services.assign_theme(["dreams"], "Night")

    response = post(client, "/api/themes/rename", {"theme": "Night", "new_name": "The Deep"})

    assert response.json() == {"old_name": "Night", "new_name": "The Deep"}


def test_api_rename_errors(client):
    note("dreams", "goddess")
    services.assign_theme(["dreams"], "Night")
    services.assign_theme(["goddess"], "Spirit")

    taken = post(client, "/api/themes/rename", {"theme": "Night", "new_name": "spirit"})
    missing = post(client, "/api/themes/rename", {"theme": "Nite", "new_name": "X"})

    assert (taken.status_code, taken.json()["detail"]) == (
        422,
        "There's already a theme Spirit; move the tags instead",
    )
    assert (missing.status_code, missing.json()["detail"]) == (404, "There's no theme Nite")


@pytest.mark.parametrize("url", ["/api/themes/assign", "/api/themes/rename"])
def test_api_needs_the_token(anon_client, url):
    assert post(anon_client, url, {}).status_code == 401


def test_api_tags_list_themes(client):
    note("dreams", "journal")
    services.assign_theme(["dreams"], "Night")
    services.assign_theme(["journal"], None, loose=True)

    assert client.get("/api/tags").json() == [
        {"name": "dreams", "count": 1, "theme": "Night", "loose": False},
        {"name": "journal", "count": 1, "theme": None, "loose": True},
    ]


def test_api_create_and_update_name_unthemed_tags(client):
    note("dreams")
    services.assign_theme(["dreams"], "Night")

    created = post(
        client, "/api/filaments", {"title": "T", "body": "B", "tags": ["dreams", "ocean"]}
    )
    filament_id = created.json()["id"]
    updated = client.patch(
        f"/api/filaments/{filament_id}",
        json.dumps({"tags": ["dreams", "ocean", "fear"]}),
        content_type="application/json",
    )
    services.assign_theme(["ocean", "fear"], "Night")
    read = client.get(f"/api/filaments/{filament_id}")

    assert created.json()["unthemed_tags"] == ["ocean"]
    assert updated.json()["unthemed_tags"] == ["fear", "ocean"]
    assert read.json()["unthemed_tags"] == []


# --- Review fixes ----------------------------------------------------------------


def test_themes_with_no_live_notes_dont_count_toward_the_limit():
    """A tag keeps its row and theme when its notes go; such themes show nowhere."""
    notes = [note(f"tag-{n}", title=f"Note {n}") for n in range(12)]
    for n in range(12):
        services.assign_theme([f"tag-{n}"], f"Theme {n}")
    for filament in notes[:3]:
        services.soft_delete_filament(filament)
    note("fresh", title="Fresh")

    theme = services.assign_theme(["fresh"], "Brand new")

    assert theme.name == "Brand new"
    assert not Theme.objects.filter(name__in=["Theme 0", "Theme 1", "Theme 2"]).exists()
    assert {t["theme"] for t in queries.tag_counts()} == {f"Theme {n}" for n in range(3, 12)} | {
        "Brand new"
    }


def test_a_hidden_theme_doesnt_block_a_rename():
    services.soft_delete_filament(note("old-tag"))
    services.assign_theme(["old-tag"], "Night")  # now hidden: no live note
    note("goddess", title="Second")
    services.assign_theme(["goddess"], "Spirit")

    assert services.rename_theme("Spirit", "Night") == ("Spirit", "Night")


def test_edge_query_joins_the_tag_links_twice_only():
    note("a-tag", "b-tag")
    with CaptureQueriesContext(connection) as ctx:
        queries.tag_graph()
    # FROM the link table, plus one join back to it for the other tag; not a third.
    assert ctx.captured_queries[-1]["sql"].count('JOIN "filaments_filament_tags"') == 1
