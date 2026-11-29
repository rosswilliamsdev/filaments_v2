"""Write logic for filaments, shared by the API (step 4) and the Phase 2 web views.

Input is already validated and normalized by the `schemas` package. Each write runs
in one transaction so a filament is never stored without the tags it was sent with.
"""

from datetime import datetime, timedelta  # noqa: F401 - timedelta is for the purge cutoff
from typing import Any

from django.db import transaction
from django.utils import timezone

from filaments.models import Filament, Tag
from schemas import FilamentCreate


def _tags_for(names: list[str]) -> list[Tag]:
    # get_or_create retries the lookup if a parallel request created the tag first.
    return [Tag.objects.get_or_create(name=name)[0] for name in names]


@transaction.atomic
def create_filament(data: FilamentCreate, *, source: Filament.Source) -> Filament:
    filament = Filament.objects.create(title=data.title, body=data.body, source=source)
    filament.tags.set(_tags_for(data.tags))
    return filament


@transaction.atomic
def update_filament(filament: Filament, changes: dict[str, Any]) -> Filament:
    """Apply only the fields that were sent (see `FilamentUpdate.changes()`)."""
    for field in ("title", "body"):
        if field in changes:
            setattr(filament, field, changes[field])
    # Always save: a tags-only change touches only the join table, and updated_at
    # (auto_now) should still move.
    filament.save()
    if "tags" in changes:
        filament.tags.set(_tags_for(changes["tags"]))
    return filament


def soft_delete_filament(filament: Filament) -> Filament:
    filament.soft_delete()
    return filament


PURGE_AFTER_DAYS = 30


@transaction.atomic
def purge_deleted_filaments(
    *, now: datetime | None = None, days: int = PURGE_AFTER_DAYS, dry_run: bool = False
) -> int:
    """Permanently delete filaments soft-deleted more than `days` days before `now`.

    Returns how many filaments were (or, with `dry_run`, would be) deleted. Their tag
    links go with them (the M2M rows cascade); Tag rows are never touched, so unused
    tags stay in the table, hidden by the tag list. `now` is injectable for tests.
    Run nightly by ops/filaments.cron, after a successful backup.
    """
    now = now or timezone.now()
    # TODO(you): select the expired rows and delete them (or just count them on a dry run).
    # - Which manager? The default `Filament.objects` hides soft-deleted rows.
    # - "More than 30 days ago": is a row deleted exactly 30 days ago purged or kept?
    #   The spec's boundary test expects it to be kept.
    # - `QuerySet.delete()` returns (total, {"filaments.Filament": n, ...}); the total also
    #   counts the cascaded tag-link rows, so return only the filament count.
    raise NotImplementedError
