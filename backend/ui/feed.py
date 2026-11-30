"""The feed's query string: parsing it with the shared schema, building feed URLs, excerpts.

The feed reads through `filaments.queries.search_filaments`, the same code the API uses;
this module only turns a request into `FilamentListParams` and back into URLs.
"""

import re
from dataclasses import dataclass
from urllib.parse import urlencode

from pydantic import ValidationError

from schemas import FilamentListParams
from schemas.tags import normalize_tag

PAGE_SIZE = 20

FIELD_NAMES = {"q": "search", "tags": "tag", "offset": "page"}


@dataclass(frozen=True)
class FeedQuery:
    """The parsed feed request: valid params, or a message to show instead of results."""

    params: FilamentListParams | None
    error: str | None = None
    raw_q: str = ""
    # On an error, the tags that are valid on their own, so one bad tag or a bad offset
    # doesn't drop the other filters.
    fallback_tags: tuple[str, ...] = ()

    @property
    def q(self) -> str:
        if self.params is None:
            return self.raw_q
        return self.params.q or ""

    @property
    def tags(self) -> list[str]:
        return list(self.params.tags) if self.params else list(self.fallback_tags)

    @property
    def offset(self) -> int:
        return self.params.offset if self.params else 0

    @property
    def is_filtered(self) -> bool:
        return bool(self.q or self.tags)


def parse_params(query) -> FeedQuery:
    """Build list params from a QueryDict (`q`, repeated `tag`, `offset`); limit is fixed."""
    raw_q = query.get("q", "")
    raw_tags = query.getlist("tag")
    try:
        params = FilamentListParams(
            q=raw_q,
            tags=raw_tags,
            offset=query.get("offset", 0),
            limit=PAGE_SIZE,
        )
    except ValidationError as exc:
        return FeedQuery(
            params=None, error=_message(exc), raw_q=raw_q, fallback_tags=_valid_tags(raw_tags)
        )
    return FeedQuery(params=params, raw_q=raw_q)


def _valid_tags(raw_tags: list[str]) -> tuple[str, ...]:
    valid = {}
    for raw in raw_tags:
        try:
            valid[normalize_tag(raw)] = None
        except ValueError:
            continue
    return tuple(valid)


def _message(exc: ValidationError) -> str:
    error = exc.errors()[0]
    field = str(error["loc"][0]) if error["loc"] else ""
    if field == "tags":  # the tag rules already say which tag and why
        return error["msg"]
    return f"Can't use that {FIELD_NAMES.get(field, field)}: {error['msg']}"


def feed_url(
    q: str = "",
    tags: list[str] | tuple[str, ...] = (),
    *,
    add_tag: str | None = None,
    remove_tag: str | None = None,
    offset: int = 0,
    path: str = "/",
) -> str:
    """`/?q=…&tag=…` (or `path?…`), tags sorted and de-duplicated, empty parts left out."""
    names = set(tags)
    if add_tag:
        names.add(add_tag)
    if remove_tag:
        names.discard(remove_tag)
    pairs: list[tuple[str, str | int]] = []
    if q:
        pairs.append(("q", q))
    pairs.extend(("tag", name) for name in sorted(names))
    if offset:
        pairs.append(("offset", offset))
    return f"{path}?{urlencode(pairs)}" if pairs else path


def filament_path(filament_id) -> str:
    return f"/filaments/{filament_id}"


# --- Excerpts ---------------------------------------------------------------------------

_FENCE = re.compile(r"^\s*(```|~~~).*$", re.MULTILINE)
_RULE = re.compile(r"^\s{0,3}([-*_])(\s*\1){2,}\s*$", re.MULTILINE)
_IMAGE = re.compile(r"!\[([^\]]*)\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_LINE_MARKERS = re.compile(r"^\s{0,3}(#{1,6}\s+|>\s?|[-*+]\s+|\d+[.)]\s+)", re.MULTILINE)
# `*` and `~~` only in pairs around text, so "2*3" survives; `_` only at a word edge, so
# snake_case survives.
_STARS = re.compile(r"(?<!\w)(\*\*|\*|~~)(?=\S)(.+?)(?<=\S)\1(?!\w)")
_EMPHASIS = re.compile(r"`|(?<!\w)__?|__?(?!\w)")
_SPACE = re.compile(r"\s+")


def excerpt(body: str, length: int = 160) -> str:
    """A short plain-text preview of a Markdown body, cut at a word boundary."""
    text = _FENCE.sub(" ", body)
    text = _RULE.sub(" ", text)
    text = _IMAGE.sub(r"\1", text)
    text = _LINK.sub(r"\1", text)
    text = _LINE_MARKERS.sub("", text)
    text = _STARS.sub(r"\2", text)
    text = _EMPHASIS.sub("", text)
    text = _SPACE.sub(" ", text).strip()
    if len(text) <= length:
        return text
    cut = text[:length].rsplit(" ", 1)[0] or text[:length]
    return cut.rstrip(" ,.;:-") + "…"
