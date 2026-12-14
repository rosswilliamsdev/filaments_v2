"""Write logic for filaments, shared by the API (step 4) and the Phase 2 web views.

Input is already validated and normalized by the `schemas` package. Each write runs
in one transaction so a filament is never stored without the tags it was sent with.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from django.db import connection, transaction
from django.db.models import Count, Q
from django.utils import timezone

from filaments.default_guide import DEFAULT_GUIDE
from filaments.models import Dictation, Filament, Original, Tag, Theme, WritingGuide
from filaments.uploads import Document
from schemas import MAX_THEMES, FilamentCreate, close_tag_message, is_close


class CloseTag(Exception):
    """A new tag is a spelling variant of an existing one (roadmap step 18).

    Nothing is written: the existing tag always wins, and the message names it.
    """

    def __init__(self, new: str, existing: str, *, in_request: bool = False):
        super().__init__(close_tag_message(new, existing, in_request=in_request))
        self.new = new
        self.existing = existing


def _live_tag_names() -> list[str]:
    """Tags on live filaments (the ones `list_tags` shows), most used first, then by name."""
    return list(
        Tag.objects.annotate(live=Count("filaments", filter=Q(filaments__deleted_at__isnull=True)))
        .filter(live__gt=0)
        .order_by("-live", "name")
        .values_list("name", flat=True)
    )


def _check_new_tags(new: list[str]) -> None:
    """Refuse a new tag close to an existing tag, or to an earlier new tag in the request.

    The existing tag named is the one on the most live filaments, then the first by name.
    Only tags on live filaments count: the ones `list_tags` shows. A tag left only on
    deleted notes can't block a name the user has no way to see.
    """
    existing = _live_tag_names()
    for i, name in enumerate(new):
        match = next((tag for tag in existing if is_close(name, tag)), None)
        if match is not None:
            raise CloseTag(name, match)
        # A later new tag in the same request must not be close to this one either.
        earlier = next((tag for tag in new[:i] if is_close(name, tag)), None)
        if earlier is not None:
            raise CloseTag(name, earlier, in_request=True)


def _tags_for(names: list[str], *, keep: frozenset[str] = frozenset()) -> list[Tag]:
    """The Tag rows for `names`, creating the new ones; raises `CloseTag` first if a new
    one is close to an existing tag. `keep` (the filament's current tags) is never refused.
    """
    known = set(Tag.objects.filter(name__in=names).values_list("name", flat=True)) | keep
    _check_new_tags([name for name in names if name not in known])
    # get_or_create retries the lookup if a parallel request created the tag first.
    return [Tag.objects.get_or_create(name=name)[0] for name in names]


@transaction.atomic
def create_filament(data: FilamentCreate, *, source: Filament.Source) -> Filament:
    """Store a filament with its tags and, when sent, the user's dictation, all or nothing."""
    tags = _tags_for(data.tags)  # may raise CloseTag before anything is written
    filament = Filament.objects.create(title=data.title, body=data.body, source=source)
    filament.tags.set(tags)
    if data.dictation is not None:
        Dictation.objects.create(filament=filament, text=data.dictation)
    return filament


def prefer_existing_tags(names: list[str]) -> list[str]:
    """Suggested tags with each spelling variant swapped for the existing tag it's close
    to (the one `_check_new_tags` would name), so a prefilled form isn't refused. Used for
    the upload form's prefill only; typed tags get the normal refusal instead."""
    existing = _live_tag_names()
    known = set(existing)
    preferred = []
    for name in names:
        if name not in known:
            name = next((tag for tag in existing if is_close(name, tag)), name)
        preferred.append(name)
    return list(dict.fromkeys(preferred))


@transaction.atomic
def create_upload(*, title: str, tags: list[str], document: Document) -> Filament:
    """Store an uploaded document as a filament with its original file, all or nothing.

    Title and tags go through `FilamentCreate` like Claude's writes (so the same 422
    messages apply); a close tag raises `CloseTag` before anything is written. The
    one-tag minimum is the upload form's rule, checked by the view.
    """
    data = FilamentCreate(title=title, body=document.body, tags=tags)
    filament = create_filament(data, source=Filament.Source.UPLOAD)
    Original.objects.create(
        filament=filament,
        filename=document.filename,
        kind=document.kind,
        size=len(document.data),
        data=document.data,
    )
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
    Tags are resolved first: a `CloseTag` refusal leaves nothing written.
    """
    tags = None
    if "tags" in changes:
        current = frozenset(filament.tags.values_list("name", flat=True))
        tags = _tags_for(changes["tags"], keep=current)
    if dictation is not None:
        Dictation.objects.create(filament=filament, text=dictation)
    for field in ("title", "body"):
        if field in changes:
            setattr(filament, field, changes[field])
    # Always save: a tags-only change touches only the join table, and updated_at
    # (auto_now) should still move.
    filament.save(update_fields=[f for f in ("title", "body") if f in changes] + ["updated_at"])
    if tags is not None:
        filament.tags.set(tags)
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


class TagMergeError(Exception):
    """A merge that can't happen; the message is speakable."""


class TagNotFound(TagMergeError):
    """One of the two tags doesn't exist (the API answers 404)."""


@transaction.atomic
def merge_tags(from_name: str, into_name: str) -> int:
    """Move every filament (live or soft-deleted) from one tag to another, then delete the
    first. A filament with both keeps one link. `updated_at` isn't touched: retagging isn't
    an edit of the note. Returns how many live filaments had `from_name`.
    """
    if from_name == into_name:
        raise TagMergeError("Those are the same tag")
    _lock_themes()  # the merge may move a tag into a theme, or empty one
    # Locked, so a parallel merge of the same tags waits instead of colliding.
    names = [from_name, into_name]
    tags = {tag.name: tag for tag in Tag.objects.select_for_update().filter(name__in=names)}
    for name in names:
        if name not in tags:
            raise TagNotFound(f"There's no tag {name}")
    source, target = tags[from_name], tags[into_name]
    # Step 20: the kept tag keeps its theme (or loose mark); with neither, it takes the
    # merged tag's, so a merge never drops a tag out of its theme.
    if target.theme_id is None and not target.loose:
        target.theme_id, target.loose = source.theme_id, source.loose
        target.save(update_fields=["theme", "loose"])
    link = Filament.tags.through
    moved = link.objects.filter(tag=source)
    changed = moved.filter(filament__deleted_at__isnull=True).count()
    already = set(link.objects.filter(tag=target).values_list("filament_id", flat=True))
    link.objects.bulk_create(
        [
            link(filament_id=filament_id, tag=target)
            for filament_id in moved.values_list("filament_id", flat=True)
            if filament_id not in already
        ],
        ignore_conflicts=True,  # a link added since `already` was read is fine
    )
    source.delete()  # its remaining links cascade
    _delete_empty_themes({source.theme_id})
    return changed


# --- Themes (roadmap step 20) ---------------------------------------------------------


class ThemeError(Exception):
    """A theme change that can't happen; the message is speakable."""


class ThemeNotFound(ThemeError):
    """No theme has that name (the API answers 404)."""


class ThemeNameTaken(ThemeError):
    """Another theme already has the new name."""


class ThemeLimit(ThemeError):
    """There are already MAX_THEMES themes."""


# Any number; it only has to be the same in every theme write. A row lock can't do this
# job: with no theme rows yet there's nothing to lock, and parallel set_tag_theme calls
# (Claude makes them) would all take slot 0.
_THEME_LOCK_KEY = 2020_12_13


def _lock_themes() -> None:
    """Serialize every write that creates, renames, fills or empties a theme, until the
    transaction ends (a Postgres advisory lock)."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(%s)", [_THEME_LOCK_KEY])


def _delete_empty_themes(theme_ids: set[int | None]) -> None:
    Theme.objects.filter(pk__in=theme_ids - {None}, tags__isnull=True).delete()


def _delete_hidden_themes() -> None:
    """Delete themes with no tag on a live filament. A tag keeps its row (and theme) when
    its last note is edited away, deleted or purged; such a theme shows nowhere (not in
    list_tags or /graph), so it mustn't take one of the 12 places or block a name."""
    live = Q(tags__filaments__deleted_at__isnull=True) & Q(tags__filaments__isnull=False)
    Theme.objects.exclude(pk__in=Theme.objects.filter(live).values("pk")).delete()


def _theme_named(name: str) -> Theme:
    """The theme called `name` (ignoring case), made with the lowest free colour slot if
    there's none. Call with the theme lock held."""
    theme = Theme.objects.filter(name__iexact=name).first()
    if theme is not None:
        return theme
    taken = set(Theme.objects.values_list("slot", flat=True))
    if len(taken) >= MAX_THEMES:
        raise ThemeLimit(f"There are already {MAX_THEMES} themes; use one of them")
    slot = min(set(range(Theme.SLOTS)) - taken)
    return Theme.objects.create(name=name, slot=slot)


@transaction.atomic
def assign_theme(names: list[str], theme_name: str | None, *, loose: bool = False) -> Theme | None:
    """Put the tags in `theme_name` (made if new), or with no theme name clear their theme
    and set `loose`. Every tag must exist. Themes left empty are deleted. Returns the theme.

    `names` and `theme_name` are already validated (`schemas.ThemeAssign`). The API only
    ever sends a theme or loose; the web form can also clear both ("No theme").
    """
    _lock_themes()
    _delete_hidden_themes()
    tags = {tag.name: tag for tag in Tag.objects.select_for_update().filter(name__in=names)}
    for name in names:
        if name not in tags:
            raise TagNotFound(f"There's no tag {name}")
    theme = _theme_named(theme_name) if theme_name is not None else None
    before = {tag.theme_id for tag in tags.values()}
    Tag.objects.filter(pk__in=[tag.pk for tag in tags.values()]).update(
        theme=theme, loose=theme is None and loose
    )
    _delete_empty_themes(before - {theme.pk if theme else None})
    return theme


@transaction.atomic
def rename_theme(old_name: str, new_name: str) -> tuple[str, str]:
    """Rename a theme (found ignoring case); its tags and colour stay. A change of case
    alone is allowed. Returns (the name it had, the name it has now)."""
    _lock_themes()
    _delete_hidden_themes()
    theme = Theme.objects.filter(name__iexact=old_name).first()
    if theme is None:
        raise ThemeNotFound(f"There's no theme {old_name}")
    other = Theme.objects.filter(name__iexact=new_name).exclude(pk=theme.pk).first()
    if other is not None:
        raise ThemeNameTaken(f"There's already a theme {other.name}; move the tags instead")
    had = theme.name
    theme.name = new_name
    theme.save(update_fields=["name"])
    return had, new_name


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
