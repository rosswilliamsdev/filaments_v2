"""Close-tag refusals, merging tags and the cleanup command (add-tag-dedup)."""

import importlib
import json
from io import StringIO

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client

from filaments import services
from filaments.default_guide import DEFAULT_GUIDE
from filaments.models import Dictation, Filament, Tag
from schemas import FilamentCreate
from tests.test_web_detail import ORIGIN

pytestmark = pytest.mark.django_db

CLAUDE = Filament.Source.CLAUDE
REFUSED = "dreams is close to your existing tag dream; use dream"
guide_rule = importlib.import_module("filaments.migrations.0004_guide_tag_rule")


def note(*tags, title="Note", **extra) -> Filament:
    data = FilamentCreate(title=title, body="Body", tags=list(tags), **extra)
    return services.create_filament(data, source=CLAUDE)


def legacy_tag(name: str) -> Tag:
    """A tag stored before this change, bypassing the check (like today's `dreams`)."""
    return Tag.objects.create(name=name)


def tag_names(filament) -> list[str]:
    return sorted(filament.tags.values_list("name", flat=True))


def send(client, method, url, payload):
    return getattr(client, method)(url, json.dumps(payload), content_type="application/json")


# --- Refusing close tags ---------------------------------------------------------


def test_create_with_a_close_new_tag_is_refused_and_stores_nothing():
    note("dream")

    with pytest.raises(services.CloseTag) as exc:
        note("dreams", "ocean", title="Second", dictation="words")

    assert str(exc.value) == REFUSED
    assert Filament.objects.count() == 1
    assert Dictation.objects.count() == 0
    assert not Tag.objects.filter(name__in=["dreams", "ocean"]).exists()


def test_existing_tag_is_reused():
    note("dream")
    assert tag_names(note("dream", title="Second")) == ["dream"]


def test_the_most_used_close_tag_is_named():
    note("dream", title="A")
    note("dream", title="B")
    legacy_tag("dreamz")  # unused, alphabetically later anyway

    with pytest.raises(services.CloseTag) as exc:
        note("dreams")
    assert exc.value.existing == "dream"


def test_two_new_close_tags_in_one_request():
    with pytest.raises(services.CloseTag) as exc:
        note("ideas", "idea")
    assert str(exc.value) == "ideas and idea are the same tag; use ideas"


def test_a_tag_only_on_deleted_notes_blocks_nothing():
    note("dream").soft_delete()  # `dream` is no longer in list_tags

    assert tag_names(note("dreams", title="Second")) == ["dreams"]


def test_update_keeps_a_tag_the_note_already_has():
    filament = note("dream")
    legacy = legacy_tag("dreams")
    filament.tags.add(legacy)

    services.update_filament(filament, {"tags": ["dreams", "ocean"]})
    assert tag_names(filament) == ["dreams", "ocean"]


def test_refused_update_writes_nothing():
    note("dream")
    filament = note("ocean", title="Sea")
    before = filament.updated_at

    with pytest.raises(services.CloseTag):
        services.update_filament(filament, {"title": "New", "tags": ["dreams"]}, dictation="x")

    filament.refresh_from_db()
    assert (filament.title, filament.updated_at) == ("Sea", before)
    assert tag_names(filament) == ["ocean"] and filament.dictations.count() == 0


def test_containment_is_allowed():
    note("gratitude")
    assert tag_names(note("gratitude-journal", title="Second")) == ["gratitude-journal"]


# --- API -------------------------------------------------------------------------


def test_api_create_refused(client):
    note("dream")
    response = send(
        client, "post", "/api/filaments", {"title": "T", "body": "B", "tags": ["Dreams"]}
    )

    assert response.status_code == 422
    detail = response.json()["detail"]
    assert [(e["loc"][-1], e["msg"]) for e in detail] == [("tags", REFUSED)]


def test_api_update_refused(client):
    note("dream")
    filament = note("ocean", title="Sea")
    response = send(client, "patch", f"/api/filaments/{filament.pk}", {"tags": ["dreams"]})

    assert response.status_code == 422
    assert response.json()["detail"][0]["msg"] == REFUSED


# --- Web editor ------------------------------------------------------------------


def test_web_edit_refused_with_the_message():
    web = Client()
    web.force_login(get_user_model().objects.create_user("ross", password="pw"))
    note("dream")
    filament = note("ocean", title="Sea")

    response = web.post(
        f"/filaments/{filament.pk}/edit",
        {"tags": "dreams", "version": filament.updated_at.isoformat()},
        headers={"HX-Request": "true", "HX-Current-URL": f"{ORIGIN}/filaments/{filament.pk}"},
    )

    assert response.status_code == 422
    assert REFUSED in response.text
    assert tag_names(filament) == ["ocean"]


# --- Merging ---------------------------------------------------------------------


def test_merge_moves_notes_and_removes_the_tag():
    note("dream", title="A")
    legacy = legacy_tag("dreams")
    moved = note("ocean", title="B")
    moved.tags.add(legacy)
    before = moved.updated_at

    assert services.merge_tags("dreams", "dream") == 1

    moved.refresh_from_db()
    assert tag_names(moved) == ["dream", "ocean"]
    assert moved.updated_at == before  # retagging isn't an edit
    assert not Tag.objects.filter(name="dreams").exists()


def test_merge_when_a_note_has_both():
    filament = note("dream")
    filament.tags.add(legacy_tag("dreams"))

    services.merge_tags("dreams", "dream")
    assert tag_names(filament) == ["dream"]


def test_merge_moves_soft_deleted_notes_without_counting_them():
    note("dream")
    legacy = legacy_tag("dreams")
    gone = note("ocean", title="Gone")
    gone.tags.add(legacy)
    gone.soft_delete()

    assert services.merge_tags("dreams", "dream") == 0
    assert tag_names(Filament.all_objects.get(pk=gone.pk)) == ["dream", "ocean"]


@pytest.mark.parametrize(
    ("source", "target", "message"),
    [
        ("dreamz", "dream", "There's no tag dreamz"),
        ("dream", "dreamz", "There's no tag dreamz"),
        ("dream", "dream", "Those are the same tag"),
    ],
)
def test_merge_errors(source, target, message):
    note("dream")
    with pytest.raises(services.TagMergeError) as exc:
        services.merge_tags(source, target)
    assert str(exc.value) == message


def test_api_merge(client):
    note("dream")
    note("ocean", title="B").tags.add(legacy_tag("dreams"))

    response = send(client, "post", "/api/tags/merge", {"from_tag": "Dreams", "into_tag": "dream"})

    assert response.status_code == 200
    assert response.json() == {"from_tag": "dreams", "into_tag": "dream", "changed": 1}


@pytest.mark.parametrize(
    ("payload", "status", "detail"),
    [
        ({"from_tag": "dreamz", "into_tag": "dream"}, 404, "There's no tag dreamz"),
        ({"from_tag": "dream", "into_tag": "dream"}, 422, "Those are the same tag"),
    ],
)
def test_api_merge_errors(client, payload, status, detail):
    note("dream")
    response = send(client, "post", "/api/tags/merge", payload)

    assert response.status_code == status
    assert response.json() == {"detail": detail}


def test_api_merge_needs_the_token(anon_client):
    response = send(anon_client, "post", "/api/tags/merge", {"from_tag": "a", "into_tag": "b"})
    assert response.status_code == 401


# --- Cleanup command -------------------------------------------------------------


def run(*args) -> str:
    out = StringIO()
    call_command("merge_close_tags", *args, stdout=out)
    return out.getvalue()


def test_dry_run_lists_and_changes_nothing():
    note("dream", title="A")
    note("ocean", title="B").tags.add(legacy_tag("dreams"))

    output = run()

    assert "dreams → dream (1 note)" in output
    assert "Nothing changed" in output
    assert Tag.objects.filter(name="dreams").exists()


def test_apply_merges():
    note("dream", title="A")
    note("ocean", title="B").tags.add(legacy_tag("dreams"))

    run("--apply")
    assert not Tag.objects.filter(name="dreams").exists()


def test_group_of_three_collapses_onto_the_most_used():
    keep = note("friendship", title="A")
    note("friendship", title="B")
    keep.tags.add(legacy_tag("friendships"), legacy_tag("frendship"))

    output = run("--apply")

    assert "friendships → friendship" in output and "frendship → friendship" in output
    assert set(Tag.objects.values_list("name", flat=True)) == {"friendship"}


def test_a_chain_is_never_merged_past_its_head():
    note("journal", title="A")
    note("journal", title="B")
    note("ocean", title="C").tags.add(legacy_tag("journals"), legacy_tag("journalss"))

    output = run("--apply")

    # journalss is close to journals, but not to journal: it's left alone.
    assert "journals → journal" in output and "journalss" not in output
    assert Tag.objects.filter(name="journalss").exists()


def test_no_close_tags():
    note("dream")
    assert "No close tags." in run()


# --- Guide rule ------------------------------------------------------------------


def test_default_guide_has_the_rule_where_the_migration_puts_it():
    assert guide_rule.with_rule(DEFAULT_GUIDE) == DEFAULT_GUIDE  # already there
    without = DEFAULT_GUIDE.replace(guide_rule.RULE + "\n", "")
    assert without != DEFAULT_GUIDE
    assert guide_rule.with_rule(without) == DEFAULT_GUIDE


def test_live_guide_has_the_rule():
    assert guide_rule.RULE in services.get_guide().text


def test_rule_added_once_in_a_new_section_when_the_heading_is_gone():
    text = guide_rule.with_rule("# My guide\n\n- Keep my words.\n")

    assert text.endswith("## Tags\n" + guide_rule.RULE + "\n")
    assert guide_rule.with_rule(text) == text


def test_rule_skipped_when_the_guide_would_be_too_long():
    long = "a" * 3990
    assert guide_rule.with_rule(long) == long
