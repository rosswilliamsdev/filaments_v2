"""Web editor input: one field per save, validated by the shared `FilamentUpdate`.

Each save carries exactly one of `title`, `body` or `tags` (plus the version it edited),
so a refused field never blocks the others and its message belongs to that field.
"""

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from pydantic import ValidationError

from schemas import FilamentUpdate

EDITABLE = ("title", "body", "tags")
_TAG_SEPARATORS = re.compile(r"[,\n]")


@dataclass(frozen=True)
class FieldEdit:
    field: str
    changes: dict[str, Any] | None = None  # the validated change, or None if refused
    error: str | None = None


def split_tags(raw: str) -> list[str]:
    """`"printing, shelf brackets"` → `["printing", "shelf brackets"]` (blanks dropped)."""
    return [part.strip() for part in _TAG_SEPARATORS.split(raw) if part.strip()]


def tags_text(names) -> str:
    return ", ".join(sorted(names))


def parse_field(post) -> FieldEdit | None:
    """The one editable field in a POST, validated; None if there isn't exactly one."""
    sent = [name for name in EDITABLE if name in post]
    if len(sent) != 1:
        return None
    field = sent[0]
    raw = post[field]
    if field == "tags":
        value: Any = split_tags(raw)
    elif field == "body":
        value = raw.replace("\r\n", "\n")  # browsers send textarea newlines as CRLF
    else:
        value = raw
    try:
        update = FilamentUpdate(**{field: value})
    except ValidationError as exc:
        return FieldEdit(field, error=_message(field, exc))
    return FieldEdit(field, changes=update.changes())


def parse_version(raw: str | None) -> datetime | None:
    try:
        version = datetime.fromisoformat(raw or "")
    except ValueError:
        return None
    return version if version.tzinfo else None


def _message(field: str, exc: ValidationError) -> str:
    return error_message(field, exc.errors()[0])


def error_message(field: str, error: dict) -> str:
    """One pydantic error on `field`, in the words the web UI shows beside it."""
    if field == "title":
        if error["type"] == "string_too_short":
            return "Title can't be empty"
        if error["type"] == "string_too_long":
            return "Title is too long (200 characters max)"
    # Tag and body rules already speak plainly ("Tag limit is 8; got 9", "Body can't be
    # empty").
    return error["msg"]
