"""Storage for uploads (step 19): the `upload` source and the `Original` file row."""

from datetime import timedelta

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from filaments import services
from filaments.models import Filament, Original

pytestmark = pytest.mark.django_db


def upload_filament(**overrides) -> Filament:
    fields = {"title": "Lease", "body": "Deposit is $1,200.", "source": "upload"}
    fields.update(overrides)
    return Filament.objects.create(**fields)


def attach(filament: Filament, **overrides) -> Original:
    fields = {"filename": "lease.pdf", "kind": "pdf", "size": 4, "data": b"%PDF"}
    fields.update(overrides)
    return Original.objects.create(filament=filament, **fields)


def test_upload_source_accepted():
    assert upload_filament().source == "upload"


def test_unknown_source_still_rejected():
    with pytest.raises(IntegrityError), transaction.atomic():
        upload_filament(source="email")


def test_uploaded_filament_keeps_its_file():
    filament = upload_filament()
    attach(filament, data=b"%PDF-1.7 bytes")

    original = Filament.objects.get(pk=filament.pk).original
    assert original.filename == "lease.pdf"
    assert original.kind == "pdf"
    assert bytes(original.data) == b"%PDF-1.7 bytes"


def test_second_original_refused():
    filament = upload_filament()
    attach(filament)

    with pytest.raises(IntegrityError), transaction.atomic():
        Original.objects.create(
            filament=filament, filename="b.md", kind="markdown", size=1, data=b"x"
        )


def test_unknown_kind_refused():
    with pytest.raises(IntegrityError), transaction.atomic():
        attach(upload_filament(), kind="png")


def test_blank_filename_refused():
    with pytest.raises(IntegrityError), transaction.atomic():
        attach(upload_filament(), filename="  ")


def test_original_filename_property():
    with_file = upload_filament()
    attach(with_file)
    without = upload_filament(source="claude")

    assert Filament.objects.get(pk=with_file.pk).original_filename == "lease.pdf"
    assert Filament.objects.get(pk=without.pk).original_filename is None


def test_original_purged_with_its_filament():
    now = timezone.now()
    filament = upload_filament()
    attach(filament)
    Filament.all_objects.filter(pk=filament.pk).update(deleted_at=now - timedelta(days=31))

    assert services.purge_deleted_filaments(now=now) == 1
    assert not Original.objects.filter(pk=filament.pk).exists()


def test_recent_deletion_keeps_original():
    now = timezone.now()
    filament = upload_filament()
    attach(filament)
    Filament.all_objects.filter(pk=filament.pk).update(deleted_at=now - timedelta(days=29))

    services.purge_deleted_filaments(now=now)
    assert Original.objects.filter(pk=filament.pk).exists()
