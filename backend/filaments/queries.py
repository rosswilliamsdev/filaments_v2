"""Read logic for filaments: list/search and tag counts.

Shared by the API (step 5) and the Phase 2 feed, mirroring `services.py` for writes.
"""

import datetime as dt
import math
from dataclasses import dataclass

from django.contrib.postgres.aggregates import StringAgg
from django.contrib.postgres.search import (
    SearchQuery,
    SearchRank,
    SearchVector,
    SearchVectorField,
)
from django.db.models import (
    Count,
    Exists,
    F,
    Func,
    OuterRef,
    Q,
    QuerySet,
    Subquery,
    TextField,
    Value,
)
from django.db.models.functions import Coalesce, Concat
from django.utils import timezone

from filaments.models import Dictation, Filament, Tag
from schemas import DictationListParams, FilamentListParams

FilamentTag = Filament.tags.through

# `||` starts the right vector's positions right after the left's last word, so without a
# gap a quoted phrase could match across the body/tag join or between two tags. Stop words
# are dropped from the vector but still take up positions, so they make that gap. Eight
# covers phrases that themselves contain stop words (`"hand of the drawn"` is `<3>`).
_GAP = " " + "the " * 8


class _ConcatVectors(Func):
    """`a || b` for tsvectors, so the stored title/body vector is reused as-is."""

    arg_joiner = " || "
    template = "(%(expressions)s)"
    output_field = SearchVectorField()


def _tag_vector() -> SearchVector:
    # A generated column can only read its own row, so tag names are added at query time.
    names = (
        FilamentTag.objects.filter(filament=OuterRef("pk"))
        .values("filament")
        .annotate(names=StringAgg("tag__name", delimiter=_GAP, order_by="tag__name"))
        .values("names")
    )
    text = Concat(
        Value(_GAP),
        Coalesce(Subquery(names), Value(""), output_field=TextField()),
        output_field=TextField(),
    )
    return SearchVector(text, config="english", weight="A")


def _start_of_day(day: dt.date) -> dt.datetime:
    """Midnight at the start of `day` in the home timezone (DST-aware)."""
    return timezone.make_aware(dt.datetime.combine(day, dt.time.min))


def with_original(qs: QuerySet[Filament]) -> QuerySet[Filament]:
    """Join each filament's uploaded file for `original_filename`, never loading its bytes."""
    return qs.select_related("original").defer("original__data")


def search_filaments(params: FilamentListParams) -> tuple[QuerySet[Filament], int]:
    """Return (the requested page, total matches). All filters combine with AND."""
    qs = Filament.objects.all()

    for name in params.tags:
        qs = qs.filter(Exists(FilamentTag.objects.filter(filament=OuterRef("pk"), tag__name=name)))

    if params.date_from:
        qs = qs.filter(created_at__gte=_start_of_day(params.date_from))
    if params.date_to and params.date_to < dt.date.max:  # the last date has no next day
        qs = qs.filter(created_at__lt=_start_of_day(params.date_to + dt.timedelta(days=1)))

    if params.q:
        query = SearchQuery(params.q, search_type="websearch", config="english")
        qs = (
            qs.annotate(document=_ConcatVectors(F("search_vector"), _tag_vector()))
            .filter(document=query)
            .annotate(rank=SearchRank(F("document"), query))
            .order_by("-rank", "-created_at", "-id")
        )
    else:
        qs = qs.order_by("-created_at", "-id")

    total = qs.count()
    page = with_original(qs).prefetch_related("tags")[params.offset : params.offset + params.limit]
    return page, total


def _live_tags() -> QuerySet[Tag]:
    """Tags on at least one live filament, with `count` (live filaments), most used first."""
    # The soft-delete default manager doesn't apply to joins, so filter deleted rows here.
    return (
        Tag.objects.annotate(count=Count("filaments", filter=Q(filaments__deleted_at__isnull=True)))
        .filter(count__gt=0)
        .order_by("-count", "name")
    )


def tag_counts() -> list[dict]:
    """Tags used by at least one live filament, most used first, as
    {name, count, theme, loose} dicts (`theme` is the theme's name or None)."""
    rows = _live_tags().values("name", "count", "loose", theme_name=F("theme__name"))
    return [
        {"name": r["name"], "count": r["count"], "theme": r["theme_name"], "loose": r["loose"]}
        for r in rows
    ]


@dataclass(frozen=True)
class GraphNode:
    name: str
    count: int  # live filaments with this tag
    theme: str | None
    slot: int | None  # the theme's colour slot
    loose: bool


@dataclass(frozen=True)
class GraphEdge:
    a: str  # a < b
    b: str
    shared: int  # live filaments with both tags
    weight: float  # shared / sqrt(count_a * count_b), in (0, 1]


def tag_graph() -> tuple[list[GraphNode], list[GraphEdge]]:
    """The tag graph for `/graph` (step 20): every tag on a live filament, and an edge for
    each pair of tags sharing at least one live filament.

    The weight (Ochiai) divides by both tags' sizes, so a tag on many notes (journal)
    doesn't outweigh a rarer pair that nearly always appear together.
    """
    nodes = [
        GraphNode(
            t.name, t.count, t.theme.name if t.theme else None, t.theme and t.theme.slot, t.loose
        )
        for t in _live_tags().select_related("theme")
    ]
    counts = {node.name: node.count for node in nodes}
    pairs = (
        FilamentTag.objects.filter(filament__deleted_at__isnull=True)
        .annotate(other=F("filament__tags__name"))
        # `<` also drops the NULL a note with one tag gives; a separate isnull filter
        # would add another join of the tags table.
        .filter(tag__name__lt=F("other"))
        .values("tag__name", "other")
        .annotate(shared=Count("filament", distinct=True))
        .order_by("tag__name", "other")
    )
    edges = [
        GraphEdge(
            p["tag__name"],
            p["other"],
            p["shared"],
            p["shared"] / math.sqrt(counts[p["tag__name"]] * counts[p["other"]]),
        )
        for p in pairs
    ]
    return nodes, edges


def recent_dictations(params: DictationListParams) -> tuple[QuerySet[Dictation], int]:
    """The most recent dictations of live filaments, newest first, with their filament.

    For a voice check: each comes with the note as it reads now. Never used by search.
    """
    # The soft-delete default manager doesn't apply to joins, so filter deleted rows here.
    qs = Dictation.objects.filter(filament__deleted_at__isnull=True).order_by("-created_at", "-id")
    total = qs.count()
    page = qs.select_related("filament")[params.offset : params.offset + params.limit]
    return page, total
