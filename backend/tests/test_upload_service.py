"""`services.create_upload` and `prefer_existing_tags` (step 19)."""

import pytest
from pydantic import ValidationError

from filaments import services
from filaments.models import Filament, Original, Tag
from filaments.uploads import read_upload

pytestmark = pytest.mark.django_db

RAW = b"---\ntitle: Lease notes\n---\nDeposit is $1,200.\n"


def tagged(*names: str) -> Filament:
    filament = Filament.objects.create(title="Old", body="Old", source="claude")
    filament.tags.set([Tag.objects.get_or_create(name=n)[0] for n in names])
    return filament


def upload(**overrides) -> Filament:
    fields = {"title": "Lease notes", "tags": ["housing"], "document": read_upload("l.md", RAW)}
    fields.update(overrides)
    return services.create_upload(**fields)


def test_markdown_upload_stored_with_its_original():
    filament = upload()

    filament = Filament.objects.get(pk=filament.pk)
    assert filament.source == "upload"
    assert filament.body == "Deposit is $1,200."
    assert [t.name for t in filament.tags.all()] == ["housing"]
    assert filament.original.filename == "l.md"
    assert filament.original.kind == "markdown"
    assert filament.original.size == len(RAW)
    assert bytes(filament.original.data) == RAW


def test_upload_is_searchable():
    upload()

    assert Filament.objects.filter(search_vector="deposit").count() == 1


def test_close_tag_leaves_nothing():
    tagged("dream")

    with pytest.raises(services.CloseTag):
        upload(tags=["dreams"])

    assert not Filament.objects.filter(source="upload").exists()
    assert not Original.objects.exists()
    assert not Tag.objects.filter(name="dreams").exists()


def test_too_many_tags_refused_by_the_shared_schema():
    with pytest.raises(ValidationError):
        upload(tags=[f"t{i}" for i in range(9)])

    assert not Original.objects.exists()


def test_update_keeps_source_and_original():
    filament = upload()

    services.update_filament(filament, {"body": "Edited", "tags": ["home"]})

    filament = Filament.objects.get(pk=filament.pk)
    assert filament.source == "upload"
    assert filament.body == "Edited"
    assert bytes(filament.original.data) == RAW


def test_web_edit_keeps_original():
    filament = upload()

    services.save_web_edit(filament.pk, {"body": "Edited"}, expected_updated_at=filament.updated_at)

    assert bytes(Filament.objects.get(pk=filament.pk).original.data) == RAW


def test_prefer_existing_tags_swaps_close_variants():
    tagged("dream", "home")

    assert services.prefer_existing_tags(["dreams", "home", "garden"]) == [
        "dream",
        "home",
        "garden",
    ]


def test_prefer_existing_tags_merges_duplicates_after_swap():
    tagged("dream")

    assert services.prefer_existing_tags(["dreams", "dream"]) == ["dream"]
