"""Tag normalization and the tag-with-count shape.

The functions here are plain Python so Django views or management commands can
normalize tags without building a Pydantic model. Error messages are short and
plain enough to be read aloud by Claude.
"""

import unicodedata
from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field
from pydantic_core import PydanticCustomError

MAX_TAGS = 8
MAX_TAG_LENGTH = 50
_PREVIEW_LENGTH = 20


def _strip_accents(text: str) -> str:
    """Drop accent marks from Latin letters only.

    Marks on other scripts are part of the letter (Japanese voicing marks,
    Devanagari vowel signs), so they are kept and the text is recomposed.
    """
    kept = []
    base_is_latin = False
    for ch in unicodedata.normalize("NFKD", text):
        if unicodedata.combining(ch):
            if base_is_latin:
                continue
        else:
            base_is_latin = ch.isascii()
        kept.append(ch)
    return unicodedata.normalize("NFC", "".join(kept))


def _is_tag_char(ch: str) -> bool:
    # Marks count as part of a word; `_` and everything else is a separator.
    return ch.isalnum() or unicodedata.category(ch).startswith("M")


def _hyphenate(text: str) -> str:
    """Replace each run of non-letters/digits with one "-" and trim "-" from the ends."""
    out: list[str] = []
    for ch in text:
        if _is_tag_char(ch):
            out.append(ch)
        elif out and out[-1] != "-":
            out.append("-")
    return "".join(out).strip("-")


def _preview(text: str) -> str:
    return text if len(text) <= _PREVIEW_LENGTH else text[:_PREVIEW_LENGTH] + "…"


def normalize_tag(raw: str) -> str:
    """Return the canonical form of one tag, or raise ValueError.

    trim -> strip accents -> lowercase -> runs of non-letters/digits become "-"
    -> trim "-". Lowercasing comes after decomposition because NFKD can produce
    capitals ("™" -> "TM"). Empty or over-long results are rejected, never dropped or cut.
    """
    tag = _hyphenate(_strip_accents(raw.strip()).lower())
    if not tag:
        raise ValueError(f"Tag '{_preview(raw)}' is empty after removing punctuation")
    if len(tag) > MAX_TAG_LENGTH:
        raise ValueError(f"Tag '{_preview(tag)}' is longer than {MAX_TAG_LENGTH} characters")
    return tag


def normalize_tags(raw_tags: list[str]) -> list[str]:
    """Normalize each tag and drop duplicates, keeping first-seen order.

    Does not check the tag count: write schemas apply MAX_TAGS, filters don't.
    """
    return list(dict.fromkeys(normalize_tag(raw) for raw in raw_tags))


class TagWithCount(BaseModel):
    name: str
    count: int


# --- Close tags (roadmap step 18) -------------------------------------------------
# "Close" is deliberately narrow: the same word apart from hyphens, singular/plural of the
# end, or a slip of one missing, extra or swapped letter in a longer tag. One tag inside
# another is never close, and neither is a changed letter: peace/place, night/light and
# house/horse are different words, and the existing tag would silently win.

TYPO_MIN_LENGTH = 7
_ES_STEMS = ("xes", "ches", "shes", "sses", "zes", "oes")


def _forms(word: str) -> set[str]:
    """The word and every singular it could be the plural of (sizes -> size, siz)."""
    forms = {word}
    if word.endswith("s") and len(word) > 1:
        forms.add(word[:-1])  # dreams, sizes, menus, taxis
    # "-es" only after the endings that take it, so notes/not and hates/hat stay apart.
    if word.endswith(_ES_STEMS) and len(word) > 3:
        forms.add(word[:-2])  # boxes, churches, wishes, classes, buzzes, heroes
    if word.endswith("ies") and len(word) > 4:
        forms.add(word[:-3] + "y")  # stories
    return forms


def tag_key(tag: str) -> str:
    """A tag's main comparison key: no hyphens, a final plural "s" dropped."""
    return min(_forms(tag.replace("-", "")), key=len)


def _slip_apart(a: str, b: str) -> bool:
    """True if one missing, extra or swapped (adjacent) letter turns a into b."""
    if len(a) == len(b):
        diffs = [i for i, (x, y) in enumerate(zip(a, b, strict=True)) if x != y]
        return (
            len(diffs) == 2
            and diffs[1] == diffs[0] + 1
            and a[diffs[0]] == b[diffs[1]]
            and (a[diffs[1]] == b[diffs[0]])
        )
    if abs(len(a) - len(b)) != 1:
        return False
    short, long = (a, b) if len(a) < len(b) else (b, a)
    return any(long[:i] + long[i + 1 :] == short for i in range(len(long)))


def is_close(a: str, b: str) -> bool:
    """Whether two different normalized tags are spelling variants of one another."""
    if a == b:
        return False
    plain_a, plain_b = a.replace("-", ""), b.replace("-", "")
    if plain_a == plain_b or _forms(plain_a) & _forms(plain_b):
        return True
    if min(len(plain_a), len(plain_b)) < TYPO_MIN_LENGTH:
        return False
    return _slip_apart(plain_a, plain_b)


def close_tag_message(new: str, existing: str, *, in_request: bool = False) -> str:
    """The refusal Claude (and the web editor) shows; it names the tag to use instead."""
    if in_request:
        return f"{existing} and {new} are the same tag; use {existing}"
    return f"{new} is close to your existing tag {existing}; use {existing}"


def _normalized_name(raw: str) -> str:
    try:
        return normalize_tag(raw)
    except ValueError as exc:
        raise PydanticCustomError("invalid_tag", str(exc)) from None


TagName = Annotated[str, AfterValidator(_normalized_name)]


class TagMerge(BaseModel):
    """Move every note from one tag to another and remove the first."""

    from_tag: Annotated[TagName, Field(description="The tag to remove, e.g. 'dreams'.")]
    into_tag: Annotated[TagName, Field(description="The tag to keep, e.g. 'dream'.")]


class TagMergeOut(BaseModel):
    from_tag: str
    into_tag: str
    changed: int  # live notes that had from_tag
