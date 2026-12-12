"""Turning an uploaded file into the parts of a filament (roadmap step 19).

Pure functions on bytes: no ORM, no request. `read_upload` decides the kind by content
(never by the name or the browser's type), extracts the body, and suggests a title and
tags. Anything unusable raises `UploadRefused` with a message for the form.
"""

import datetime as dt
import io
import logging
import os
import re
import unicodedata
from dataclasses import dataclass, field

import yaml
from pypdf import PdfReader

from schemas.tags import normalize_tag

MAX_FILE_BYTES = 5 * 1024 * 1024
# Keeps the generated search_vector far below Postgres's 1 MB tsvector limit.
MAX_BODY_CHARS = 200_000
MAX_PDF_PAGES = 10
MAX_FILENAME_LENGTH = 255
MAX_TITLE_LENGTH = 200

logger = logging.getLogger(__name__)

MARKDOWN = "markdown"
PDF = "pdf"


class UploadRefused(Exception):
    """The file can't become a filament; `str(exc)` is the message shown by the file field."""


@dataclass(frozen=True)
class Document:
    kind: str  # MARKDOWN or PDF
    filename: str
    data: bytes
    body: str
    title_hint: str
    tag_hints: list[str] = field(default_factory=list)


def clean_filename(name: str) -> str:
    """The last path part, without control characters, at most 255 characters."""
    base = re.split(r"[\\/]", name or "")[-1]
    base = "".join(ch for ch in base if unicodedata.category(ch)[0] != "C").strip()
    return base[:MAX_FILENAME_LENGTH] or "upload"


def _title_from_filename(filename: str) -> str:
    stem, _ext = os.path.splitext(filename)
    return stem.strip() or filename


def _cut_title(title: str) -> str:
    return " ".join(title.split())[:MAX_TITLE_LENGTH].strip()


def read_upload(name: str, raw: bytes) -> Document:
    """Read an uploaded file, or raise `UploadRefused`."""
    if len(raw) > MAX_FILE_BYTES:
        raise UploadRefused("Files can be at most 5 MB.")
    filename = clean_filename(name)
    if raw.startswith(b"%PDF-"):
        body, title_hint, tag_hints = _read_pdf(raw), "", []
        kind = PDF
    else:
        body, title_hint, tag_hints = _read_markdown(raw)
        kind = MARKDOWN
    if len(body) > MAX_BODY_CHARS:
        raise UploadRefused(
            f"This document is too long: at most {MAX_BODY_CHARS:,} characters of text."
        )
    # Postgres text can't hold NUL: pypdf emits it for unmapped glyphs, and YAML can
    # spell it ("\0"). Dropped here so it's never a database error.
    body, title_hint = _no_nul(body), _no_nul(title_hint)
    return Document(
        kind=kind,
        filename=filename,
        data=raw,
        body=body,
        title_hint=_cut_title(title_hint) or _cut_title(_title_from_filename(filename)),
        tag_hints=[hint for hint in (_no_nul(h) for h in tag_hints) if hint],
    )


def _no_nul(text: str) -> str:
    return text.replace("\x00", "")


# --- Markdown ---------------------------------------------------------------------

_HEADING = re.compile(r"^#[ \t]+(?P<text>.+?)(?:[ \t]+#+)?[ \t]*$")


def _decode_text(raw: bytes) -> str:
    # A NUL byte means binary (images, archives, Office files); anything else that
    # isn't UTF-8 is text in another encoding, which gets its own message.
    if b"\x00" in raw:
        raise UploadRefused("Upload a Markdown or PDF file.")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise UploadRefused("This file isn't UTF-8 text.") from None


def _split_front_matter(text: str) -> tuple[dict | None, str]:
    """(front matter mapping, rest) when the file opens with a YAML mapping block;
    (None, text) otherwise, so a block that isn't a mapping stays in the body."""
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        return None, text
    end = next((i for i in range(1, len(lines)) if lines[i].strip() in ("---", "...")), None)
    if end is None:
        return None, text
    try:
        meta = yaml.safe_load("".join(lines[1:end]))
    except yaml.YAMLError:
        return None, text
    if meta is None:  # an empty block: nothing to prefill, still not body text
        meta = {}
    if not isinstance(meta, dict):
        return None, text
    return meta, "".join(lines[end + 1 :])


def _hint_text(value) -> str:
    # YAML reads an unquoted 2026-12-12 as a date; it's still the title the file gives.
    if isinstance(value, (str, int, float, dt.date)) and not isinstance(value, bool):
        return str(value).strip()
    return ""


def _tag_hints(value) -> list[str]:
    """Tags from front matter: a YAML list or one comma-separated string. Each is
    normalized when it can be; one that can't is kept as written, so the form's normal
    message explains it on submit."""
    if isinstance(value, str):
        raw = value.split(",")
    elif isinstance(value, list):
        raw = [_hint_text(item) for item in value]
    else:
        return []
    hints = []
    for item in (r.strip() for r in raw):
        if not item:
            continue
        try:
            hints.append(normalize_tag(item))
        except ValueError:
            hints.append(item)
    return list(dict.fromkeys(hints))


def _read_markdown(raw: bytes) -> tuple[str, str, list[str]]:
    text = _decode_text(raw)
    meta, rest = _split_front_matter(text)
    meta = meta or {}
    title_hint = _hint_text(meta.get("title"))
    if not title_hint:
        # A leading "# Heading" becomes the title and leaves the body, so it isn't shown twice.
        lines = rest.lstrip("\r\n").splitlines(keepends=True)
        match = _HEADING.match(lines[0].rstrip("\r\n")) if lines else None
        if match:
            title_hint = match.group("text").strip()
            rest = "".join(lines[1:])
    body = rest.strip("\r\n").rstrip()
    if not body.strip():
        raise UploadRefused("This file has no text.")
    return body, title_hint, _tag_hints(meta.get("tags"))


# --- PDF ------------------------------------------------------------------------


def _read_pdf(raw: bytes) -> str:
    """The text of a short PDF as Markdown paragraphs, pages separated by a blank line."""
    try:
        reader = PdfReader(io.BytesIO(raw))
        # Many PDFs are "encrypted" only to limit printing, with an empty open password:
        # those read fine. Only a PDF that needs a password to open is refused.
        if reader.is_encrypted and not reader.decrypt(""):
            raise UploadRefused("This PDF is password-protected.")
        if len(reader.pages) > MAX_PDF_PAGES:
            raise UploadRefused(f"PDFs can have at most {MAX_PDF_PAGES} pages.")
        pages = [page.extract_text() or "" for page in reader.pages]
    except UploadRefused:
        raise
    except Exception:  # pypdf raises many types for malformed files; none may reach the user
        logger.warning("Unreadable PDF upload", exc_info=True)
        raise UploadRefused("This PDF can't be read.") from None
    body = "\n\n".join(text for text in (_page_markdown(page) for page in pages) if text)
    if not body.strip():
        raise UploadRefused("This PDF has no text to search.")
    return body


def _page_markdown(text: str) -> str:
    """One page's extracted text as Markdown paragraphs, safe from accidental formatting."""
    if not text.strip():  # a scanned page, or a blank one
        return ""
    lines = [line.strip() for line in text.splitlines()]
    return "\n\n".join(escape_line_start(p) for p in _paragraphs(lines) if p.strip())


# Line starts Markdown reads as structure: headings, quotes, list bullets, numbered
# items ("1." or "1)"), code fences (backticks or tildes), setext/thematic-break
# underlines, and link reference definitions ("[1]: http://…" would vanish).
_MARKDOWN_LINE_START = re.compile(
    r"^(#|>|[-*+](?=\s|$)|\d{1,9}[.)](?=\s|$)|`|~{3,}|=+\s*$|_{3,}|\[[^\]]*\]:)"
)


def escape_line_start(paragraph: str) -> str:
    """Backslash-escape a paragraph's first character when Markdown would treat it as syntax.

    `1. The tenant pays` → `1\\. The tenant pays` (shown as written, not as a list).
    """
    match = _MARKDOWN_LINE_START.match(paragraph)
    if not match:
        return paragraph
    token = match.group(0)
    if token[0].isdigit():  # escape the "." or ")" after the number
        return f"{token[:-1]}\\{token[-1]}{paragraph[len(token) :]}"
    return f"\\{paragraph}"


# A line that ends a sentence (or introduces something, like "Deposit:").
_SENTENCE_END = re.compile(r"[.!?:;)\"”’]$")
# A line that starts something new: a capital, a digit or a bullet.
_FRESH_START = re.compile(r"^[A-Z0-9\"“‘(•·\-*–]")
# A form field, "Deposit: $1,200": a short capitalised label, a colon, then a value.
_FIELD = re.compile(r"^[A-Z][^:.]{0,30}:\s+\S")
# A line under this share of the page's longest line stopped short: a heading, a list
# item or a paragraph's last line.
_SHORT_LINE = 0.6


def _paragraphs(lines: list[str]) -> list[str]:
    """Join a page's extracted lines into paragraphs.

    `lines` are already stripped; an empty string is a blank line in the extraction.
    Each returned string is one paragraph with its line breaks replaced by spaces.

    A paragraph ends at a blank line; where a line that ends a sentence or stops short is
    followed by one that starts fresh; and between two form fields. So wrapped prose joins
    up, while headings, form fields ("Deposit: $1,200") and list items keep their own
    paragraphs. A word hyphenated
    across lines ("refund-" + "able") is rejoined; one whose next line starts with a
    capital or digit keeps its hyphen ("COVID-" + "19").
    """
    widest = max((len(line) for line in lines), default=0)
    paragraphs: list[str] = []
    current = ""
    for i, line in enumerate(lines):
        if not line:
            if current:
                paragraphs.append(current)
                current = ""
            continue
        if not current:
            current = line
        elif current.endswith("-") and current[-2:-1].isalpha() and line[0].islower():
            current = current[:-1] + line
        else:
            current = f"{current} {line}"
        following = lines[i + 1] if i + 1 < len(lines) else ""
        ends_here = _SENTENCE_END.search(line) or len(line) < _SHORT_LINE * widest
        fields = _FIELD.match(line) and _FIELD.match(following)
        if following and (fields or (ends_here and _FRESH_START.match(following))):
            paragraphs.append(current)
            current = ""
    if current:
        paragraphs.append(current)
    return paragraphs
