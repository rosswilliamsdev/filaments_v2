"""Write logic in filaments.services: see the openspec filament-api spec."""

import pytest

from filaments import services
from filaments.models import Filament, Tag
from schemas import FilamentCreate, FilamentUpdate

pytestmark = pytest.mark.django_db


def create(**overrides) -> Filament:
    fields = {"title": "Album cover ideas", "body": "Matte sleeve", "tags": ["music"]}
    return services.create_filament(
        FilamentCreate(**{**fields, **overrides}), source=Filament.Source.CLAUDE
    )


def tag_names(filament: Filament) -> list[str]:
    return sorted(filament.tags.values_list("name", flat=True))


def test_create_reuses_existing_tags_and_creates_new_ones():
    existing = Tag.objects.create(name="music")

    filament = create(tags=["Music", "Album Art"])

    assert tag_names(filament) == ["album-art", "music"]
    assert filament.tags.get(name="music") == existing
    assert Tag.objects.count() == 2
    assert filament.source == "claude"


def test_update_changes_only_sent_fields():
    filament = create()

    services.update_filament(filament, FilamentUpdate(title="Album cover, v2").changes())

    filament.refresh_from_db()
    assert (filament.title, filament.body, tag_names(filament)) == (
        "Album cover, v2",
        "Matte sleeve",
        ["music"],
    )


def test_update_replaces_and_clears_tags():
    filament = create(tags=["music", "design"])

    services.update_filament(filament, {"tags": ["art"]})
    assert tag_names(filament) == ["art"]

    services.update_filament(filament, {"tags": []})
    assert tag_names(filament) == []


def test_tags_only_update_moves_updated_at():
    filament = create()
    before = filament.updated_at

    services.update_filament(filament, {"tags": ["design"]})

    filament.refresh_from_db()
    assert filament.updated_at > before


def test_failed_tag_write_rolls_back_filament(monkeypatch):
    def boom(names):
        raise RuntimeError("tag write failed")

    monkeypatch.setattr(services, "_tags_for", boom)

    with pytest.raises(RuntimeError):
        create()

    assert Filament.all_objects.count() == 0


def test_soft_delete_returns_filament():
    filament = create()

    deleted = services.soft_delete_filament(filament)

    assert deleted.deleted_at is not None
    assert not Filament.objects.filter(pk=filament.pk).exists()


# --- Web editor saves (step 15) ----------------------------------------------------------


def edit(filament, changes, version):
    return services.save_web_edit(filament.pk, changes, expected_updated_at=version)


def test_web_edit_with_the_current_version_saves():
    filament = create()

    result = edit(filament, {"title": "New"}, filament.updated_at)

    assert result.written and result.filament.title == "New"
    assert Filament.objects.get(pk=filament.pk).title == "New"


def test_web_edit_with_a_stale_version_is_a_conflict_and_writes_nothing():
    filament = create()
    stale = filament.updated_at
    services.update_filament(filament, {"body": "Claude's addition"})

    with pytest.raises(services.FilamentConflict) as caught:
        edit(filament, {"title": "Mine"}, stale)

    current = Filament.objects.get(pk=filament.pk)
    assert (current.title, current.body) == ("Album cover ideas", "Claude's addition")
    assert caught.value.current.body == "Claude's addition"


def test_web_edit_of_unchanged_values_writes_nothing():
    filament = create(tags=["music", "art"])
    before = filament.updated_at

    for changes in (
        {"title": "Album cover ideas"},
        {"body": "Matte sleeve"},
        {"tags": ["music", "art"]},
    ):
        assert not edit(filament, changes, before).written

    assert Filament.objects.get(pk=filament.pk).updated_at == before


def test_unchanged_web_edit_with_a_stale_version_is_not_written_or_refused():
    filament = create()
    stale = filament.updated_at
    services.update_filament(filament, {"title": "New"})

    result = edit(filament, {"title": "New"}, stale)

    assert not result.written


def test_web_edit_of_a_deleted_filament_raises_not_found():
    filament = create()
    services.soft_delete_filament(filament)

    with pytest.raises(Filament.DoesNotExist):
        edit(filament, {"title": "x"}, filament.updated_at)


def test_api_update_of_unchanged_values_still_moves_updated_at():
    filament = create()
    before = filament.updated_at

    services.update_filament(filament, {"title": "Album cover ideas"})

    assert Filament.objects.get(pk=filament.pk).updated_at > before


def test_update_writes_only_the_sent_columns():
    # Review finding: a stale instance must not put back a field changed meanwhile.
    filament = create()
    stale_copy = Filament.objects.get(pk=filament.pk)
    services.update_filament(filament, {"body": "Web edit"})

    services.update_filament(stale_copy, {"title": "Claude's title"})

    current = Filament.objects.get(pk=filament.pk)
    assert (current.title, current.body) == ("Claude's title", "Web edit")
