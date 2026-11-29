"""The 30-day soft-delete purge: see the openspec filament-storage spec."""

from datetime import timedelta
from io import StringIO

import pytest
from django.core.management import call_command
from django.utils import timezone

from filaments import services
from filaments.models import Filament, Tag

pytestmark = pytest.mark.django_db

NOW = timezone.now()


def deleted(days_ago: float, *, tags: tuple[str, ...] = ()) -> Filament:
    """A filament soft-deleted `days_ago` days before NOW."""
    filament = Filament.objects.create(title="Old idea", body="Gone soon", source="claude")
    filament.tags.set([Tag.objects.get_or_create(name=t)[0] for t in tags])
    Filament.all_objects.filter(pk=filament.pk).update(deleted_at=NOW - timedelta(days=days_ago))
    return filament


def exists(filament: Filament) -> bool:
    return Filament.all_objects.filter(pk=filament.pk).exists()


def run(*args: str) -> str:
    out = StringIO()
    call_command("purge_deleted_filaments", *args, stdout=out)
    return out.getvalue().strip()


def test_old_deletion_purged_with_tag_link_and_tag_kept():
    old = deleted(31, tags=("music",))
    link_model = Filament.tags.through

    assert services.purge_deleted_filaments(now=NOW) == 1

    assert not exists(old)
    assert not link_model.objects.filter(filament_id=old.pk).exists()
    assert Tag.objects.filter(name="music").exists()


def test_recent_deletion_kept():
    recent = deleted(29)

    assert services.purge_deleted_filaments(now=NOW) == 0
    assert exists(recent)


def test_exactly_thirty_days_is_kept():
    boundary = deleted(30)

    assert services.purge_deleted_filaments(now=NOW) == 0
    assert exists(boundary)


def test_just_over_thirty_days_is_purged():
    over = deleted(30 + 1 / 86400)  # one second past the window

    assert services.purge_deleted_filaments(now=NOW) == 1
    assert not exists(over)


def test_active_filaments_untouched():
    active = Filament.objects.create(title="Keep me", body="Still here", source="claude")
    Filament.all_objects.filter(pk=active.pk).update(created_at=NOW - timedelta(days=900))

    assert services.purge_deleted_filaments(now=NOW) == 0
    assert exists(active)


def test_dry_run_changes_nothing():
    a, b = deleted(40), deleted(40)

    assert services.purge_deleted_filaments(now=NOW, dry_run=True) == 2
    assert exists(a) and exists(b)


def test_running_twice_is_safe():
    deleted(31)

    assert services.purge_deleted_filaments(now=NOW) == 1
    assert services.purge_deleted_filaments(now=NOW) == 0


def test_command_output():
    deleted(40)
    deleted(40)

    assert run("--dry-run") == "Would purge 2 filaments"
    assert Filament.all_objects.count() == 2
    assert run() == "Purged 2 filaments"
    assert run() == "Purged 0 filaments"


def test_command_singular():
    deleted(31)

    assert run() == "Purged 1 filament"
