"""Write logic for filaments, shared by the API (step 4) and the Phase 2 web views.

Input is already validated and normalized by the `schemas` package. Each write runs
in one transaction so a filament is never stored without the tags it was sent with.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from django.db import transaction
from django.utils import timezone

from filaments.default_guide import DEFAULT_GUIDE
from filaments.models import Dictation, Filament, Tag, WritingGuide
from schemas import FilamentCreate


def _tags_for(names: list[str]) -> list[Tag]:
    # get_or_create retries the lookup if a parallel request created the tag first.
    return [Tag.objects.get_or_create(name=name)[0] for name in names]


@transaction.atomic
def create_filament(data: FilamentCreate, *, source: Filament.Source) -> Filament:
    """Store a filament with its tags and, when sent, the user's dictation, all or nothing."""
    filament = Filament.objects.create(title=data.title, body=data.body, source=source)
    filament.tags.set(_tags_for(data.tags))
    if data.dictation is not None:
        Dictation.objects.create(filament=filament, text=data.dictation)
    return filament


class FilamentConflict(Exception):
    """The filament changed since the version the web editor edited."""

    def __init__(self, current: Filament):
        super().__init__("Filament changed since this version")
        self.current = current


def _differs(filament: Filament, changes: dict[str, Any]) -> bool:
    for field in ("title", "body"):
        if field in changes and changes[field] != getattr(filament, field):
            return True
    if "tags" in changes:
        stored = sorted(filament.tags.values_list("name", flat=True))
        return sorted(changes["tags"]) != stored
    return False


@transaction.atomic
def update_filament(
    filament: Filament, changes: dict[str, Any], *, dictation: str | None = None
) -> Filament:
    """Apply only the fields that were sent (see `FilamentUpdate.changes()`).

    Writes only those columns (and `updated_at`), so a concurrent write to another field,
    for example a web edit landing while the API handles Claude's PATCH, isn't put back.
    A `dictation` (only from the API) is added as the filament's newest; earlier ones stay.
    """
    if dictation is not None:
        Dictation.objects.create(filament=filament, text=dictation)
    for field in ("title", "body"):
        if field in changes:
            setattr(filament, field, changes[field])
    # Always save: a tags-only change touches only the join table, and updated_at
    # (auto_now) should still move.
    filament.save(update_fields=[f for f in ("title", "body") if f in changes] + ["updated_at"])
    if "tags" in changes:
        filament.tags.set(_tags_for(changes["tags"]))
    return filament


@dataclass(frozen=True)
class WebEdit:
    filament: Filament
    written: bool  # False: every sent value already matched, nothing was written


@transaction.atomic
def save_web_edit(
    filament_id: uuid.UUID, changes: dict[str, Any], *, expected_updated_at: datetime
) -> WebEdit:
    """One web editor save (roadmap step 15), checked against the version it edited.

    The row is locked. If every sent value equals the stored one, nothing is written,
    whatever the version (so a repeated or retried save is harmless); the caller must not
    then hand out the current version, which the editor may not have seen. Otherwise a
    stale `expected_updated_at` raises `FilamentConflict` and nothing is written. A
    filament deleted meanwhile raises `Filament.DoesNotExist`.
    """
    filament = Filament.objects.select_for_update().filter(pk=filament_id).first()
    if filament is None:
        raise Filament.DoesNotExist(f"Filament {filament_id} not found")
    if not _differs(filament, changes):
        return WebEdit(filament, written=False)
    if filament.updated_at != expected_updated_at:
        raise FilamentConflict(filament)
    return WebEdit(update_filament(filament, changes), written=True)


class GuideConflict(Exception):
    """The guide changed since the version the caller read."""

    def __init__(self, current: WritingGuide):
        super().__init__("Writing guide changed since this version")
        self.current = current


def guide_version(guide: WritingGuide) -> str:
    """The version handed out with the guide: its `updated_at`, as ISO 8601 in UTC."""
    return guide.updated_at.astimezone(UTC).isoformat()


def _guide_row() -> WritingGuide:
    # Seeded by migration 0003; recreated from the default if the row is ever missing.
    guide, _ = WritingGuide.objects.get_or_create(
        pk=WritingGuide.SINGLETON_ID, defaults={"text": DEFAULT_GUIDE}
    )
    return guide


def get_guide() -> WritingGuide:
    """The writing guide Claude follows."""
    return _guide_row()


@transaction.atomic
def save_guide(text: str, *, expected_version: str) -> WritingGuide:
    """Replace the guide's text if `expected_version` is still current.

    The row is locked. Text identical to what's stored is a no-op that keeps the version
    (a repeated save is harmless). Otherwise a stale version raises `GuideConflict` and
    nothing is written. `text` is already validated (`schemas.GuideUpdate`).
    """
    _guide_row()
    guide = WritingGuide.objects.select_for_update().get(pk=WritingGuide.SINGLETON_ID)
    if text == guide.text:
        return guide
    if guide_version(guide) != expected_version:
        raise GuideConflict(guide)
    guide.text = text
    guide.save(update_fields=["text", "updated_at"])
    return guide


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
