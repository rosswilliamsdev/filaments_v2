"""Dictations and the writing guide in storage, services and queries (add-voice-guide)."""

import datetime as dt
from unittest import mock

import pytest
from django.db import IntegrityError

from filaments import queries, services
from filaments.default_guide import DEFAULT_GUIDE
from filaments.models import Dictation, Filament, WritingGuide
from schemas import MAX_GUIDE_LENGTH, DictationListParams, FilamentCreate, FilamentListParams

pytestmark = pytest.mark.django_db

CLAUDE = Filament.Source.CLAUDE


def capture(**overrides) -> Filament:
    data = {"title": "Feed speed", "body": "The feed feels slow.", "tags": ["ui"]} | overrides
    return services.create_filament(FilamentCreate(**data), source=CLAUDE)


# --- Dictations ------------------------------------------------------------------


def test_create_with_dictation_stores_it_exactly():
    raw = "  so um the feed kind of feels slow\n"
    filament = capture(dictation=raw)

    [dictation] = filament.dictations.all()
    assert dictation.text == raw
    assert dictation.created_at is not None


def test_create_without_dictation_stores_none():
    assert capture().dictations.count() == 0


def test_addition_keeps_earlier_dictation():
    filament = capture(dictation="the feed kind of feels slow")
    services.update_filament(
        filament, {"body": "The feed feels slow.\n\nAlso on wifi."}, dictation="also on wifi"
    )

    texts = list(filament.dictations.values_list("text", flat=True))
    assert texts == ["the feed kind of feels slow", "also on wifi"]  # oldest first


def test_failed_tag_write_keeps_no_dictation():
    with (
        mock.patch.object(services, "_tags_for", side_effect=RuntimeError("boom")),
        pytest.raises(RuntimeError),
    ):
        capture(dictation="words")
    assert Dictation.objects.count() == 0
    assert Filament.all_objects.count() == 0


def test_web_edit_adds_no_dictation():
    filament = capture(dictation="words")
    services.save_web_edit(
        filament.pk, {"body": "Edited on the web."}, expected_updated_at=filament.updated_at
    )
    assert filament.dictations.count() == 1


def test_dictations_go_with_a_hard_deleted_filament():
    filament = capture(dictation="words")
    filament.soft_delete()
    services.purge_deleted_filaments(now=filament.deleted_at + dt.timedelta(days=31))

    assert Dictation.objects.count() == 0


def test_blank_dictation_refused_by_the_database():
    filament = capture()
    with pytest.raises(IntegrityError):
        Dictation.objects.create(filament=filament, text="   ")


def test_search_never_matches_dictation_text():
    capture(title="Feed speed", body="The feed feels slow.", dictation="also on wifi")

    page, total = queries.search_filaments(FilamentListParams(q="wifi"))
    assert total == 0


def test_recent_dictations_newest_first_and_skip_deleted():
    older = capture(title="Older", dictation="first words")
    newer = capture(title="Newer", dictation="second words")
    gone = capture(title="Gone", dictation="deleted words")
    gone.soft_delete()

    page, total = queries.recent_dictations(DictationListParams())
    assert total == 2
    assert [d.filament.title for d in page] == ["Newer", "Older"]
    assert page[0].filament_id == newer.pk and older.pk != newer.pk


def test_recent_dictations_paging():
    for i in range(3):
        capture(title=f"Note {i}", dictation=f"words {i}")

    page, total = queries.recent_dictations(DictationListParams(limit=1, offset=1))
    assert total == 3
    assert [d.text for d in page] == ["words 1"]


# --- Writing guide ---------------------------------------------------------------


def test_guide_is_seeded_with_the_default_rules():
    text = services.get_guide().text
    assert text == DEFAULT_GUIDE
    assert len(text) <= MAX_GUIDE_LENGTH
    for rule in (
        '"kind of"',  # hedges are kept
        "Never reword, smooth out or summarise",
        "One dictation is one note",
        "append my new words at the end",
        "Never mention Claude",
        "## Voice examples",
        "`dictation`",
    ):
        assert rule in text


def test_guide_recreated_if_the_row_is_missing():
    WritingGuide.objects.all().delete()
    assert services.get_guide().text == DEFAULT_GUIDE


def test_only_one_guide_row():
    with pytest.raises(IntegrityError):
        WritingGuide.objects.create(id=2, text="Another")


def test_save_guide_with_current_version():
    guide = services.get_guide()
    saved = services.save_guide("# New rules\n", expected_version=services.guide_version(guide))

    assert saved.text == "# New rules\n"
    assert services.guide_version(saved) != services.guide_version(guide)


def test_save_guide_with_stale_version_writes_nothing():
    guide = services.get_guide()
    stale = services.guide_version(guide)
    services.save_guide("# From the web\n", expected_version=stale)

    with pytest.raises(services.GuideConflict):
        services.save_guide("# From Claude\n", expected_version=stale)
    assert services.get_guide().text == "# From the web\n"


def test_save_identical_guide_is_a_no_op():
    guide = services.get_guide()
    version = services.guide_version(guide)

    saved = services.save_guide(guide.text, expected_version="old")
    assert services.guide_version(saved) == version
