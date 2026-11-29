"""Write logic for filaments, shared by the API (step 4) and the Phase 2 web views.

Input is already validated and normalized by the `schemas` package. Each write runs
in one transaction so a filament is never stored without the tags it was sent with.
"""

from datetime import datetime, timedelta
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
    cutoff = now - timedelta(days=days)
    # all_objects: the default manager hides exactly the rows we're after.
    # Strict `lt`: a row deleted exactly `days` days ago is kept.
    expired = Filament.all_objects.filter(deleted_at__lt=cutoff)
    if dry_run:
        return expired.count()
    # delete()'s total also counts the cascaded tag-link rows; return filaments only.
    _, per_model = expired.delete()
    return per_model.get(Filament._meta.label, 0)
