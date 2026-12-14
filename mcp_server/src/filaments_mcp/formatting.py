"""Turn API data and errors into short text Claude can read aloud.

Every reply leads with a speakable sentence. Ids only appear in trailing brackets so
Claude can make follow-up calls without reading them out.
"""

import datetime as dt
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

EXCERPT_LENGTH = 200
# Location segments that name the request part rather than the field.
_CONTAINER_LOCS = {"body", "query", "path", "data", "params"}


def spoken_datetime(value: str) -> str:
    """'2026-11-24T23:30:00-06:00' -> 'Tue Nov 24, 11:30 PM' (keeps the API's local offset)."""
    moment = dt.datetime.fromisoformat(value)
    hour = moment.hour % 12 or 12
    return f"{moment:%a %b} {moment.day}, {hour}:{moment:%M %p}"


def excerpt(body: str, length: int = EXCERPT_LENGTH) -> str:
    """The body on one line, cut at a word boundary near `length` characters."""
    text = " ".join(body.split())
    if len(text) <= length:
        return text
    cut = text[:length]
    if " " in cut:
        cut = cut[: cut.rfind(" ")]
    return cut.rstrip(" ,;:.-") + "…"


def join_words(words: Sequence[str]) -> str:
    """['a'] -> 'a'; ['a', 'b'] -> 'a and b'; ['a', 'b', 'c'] -> 'a, b and c'."""
    if len(words) <= 1:
        return "".join(words)
    return f"{', '.join(words[:-1])} and {words[-1]}"


def _with_tags(tags: Sequence[str]) -> str:
    return f"with tags {join_words(tags)}" if tags else "with no tags"


def _id(filament: Mapping[str, Any]) -> str:
    return f"[id {filament['id']}]"


def _unthemed(filament: Mapping[str, Any]) -> str:
    """'No theme yet: ocean. ' when the note has tags with no theme (step 20), else ''."""
    tags = filament.get("unthemed_tags") or []
    return f"No theme yet: {join_words(tags)}. " if tags else ""


def saved(filament: Mapping[str, Any]) -> str:
    return (
        f'Saved "{filament["title"]}" {_with_tags(filament["tags"])}. '
        f"{_unthemed(filament)}{_id(filament)}"
    )


def updated(filament: Mapping[str, Any], changed: Iterable[str]) -> str:
    changed = set(changed)
    parts = []
    text_fields = [field for field in ("title", "body") if field in changed]
    if text_fields:
        parts.append(f"{join_words(text_fields)} changed")
    if "tags" in changed:
        tags = filament["tags"]
        parts.append(f"tags are now {join_words(tags)}" if tags else "tags cleared")
    return (
        f'Updated "{filament["title"]}": {"; ".join(parts)}. {_unthemed(filament)}{_id(filament)}'
    )


def deleted(filament: Mapping[str, Any]) -> str:
    return f'Deleted "{filament["title"]}".'


def _summary_line(filament: Mapping[str, Any]) -> str:
    line = f'"{filament["title"]}" — {spoken_datetime(filament["created_at"])}'
    if filament["tags"]:
        line += f" — {', '.join(filament['tags'])}"
    return line


def search_results(page: Mapping[str, Any], *, has_query: bool) -> str:
    items, total = page["items"], page["total"]
    if not items:
        return "No notes matched." if total == 0 else f"No more notes; there are {total} in all."
    noun = "note" if total == 1 else "notes"
    header = f"Found {total} {noun}" + (":" if has_query else ", newest first:")
    lines = [header]
    for number, filament in enumerate(items, start=page["offset"] + 1):
        lines.append(f"{number}. {_summary_line(filament)}")
        lines.append(f"   {excerpt(filament['body'])} {_id(filament)}")
    first, last = page["offset"] + 1, page["offset"] + len(items)
    if first > 1 or last < total:
        lines.append(f"Showing {first}–{last} of {total}.")
    return "\n".join(lines)


def full_filament(filament: Mapping[str, Any]) -> str:
    lines = [f"{_summary_line(filament)} {_id(filament)}"]
    if filament.get("original_filename"):  # an upload: say which file it came from
        lines.append(f"Uploaded from {filament['original_filename']}.")
    return "\n".join([*lines, "", filament["body"]])


def guide(data: Mapping[str, Any]) -> str:
    """The whole guide, then its version in brackets for update_writing_guide."""
    return f"{data['text'].rstrip()}\n\n[version {data['version']}]"


def guide_updated() -> str:
    return "Updated the writing guide."


def dictations(page: Mapping[str, Any]) -> str:
    """Each dictation beside the note as it reads now, for Claude to compare."""
    items, total = page["items"], page["total"]
    if not items:
        return "No dictations saved yet." if total == 0 else f"No more; there are {total} in all."
    blocks = []
    for number, item in enumerate(items, start=page["offset"] + 1):
        blocks.append(
            "\n".join(
                [
                    f'{number}. "{item["title"]}" — {spoken_datetime(item["received_at"])}',
                    "What you said:",
                    item["text"].strip(),
                    "The note:",
                    item["body"].strip(),
                    f"[id {item['filament_id']}]",
                ]
            )
        )
    first, last = page["offset"] + 1, page["offset"] + len(items)
    if first > 1 or last < total:
        blocks.append(f"Showing {first}–{last} of {total}.")
    return "\n\n".join(blocks)


def merged(result: Mapping[str, Any]) -> str:
    noun = "note" if result["changed"] == 1 else "notes"
    return (
        f'Merged "{result["from_tag"]}" into "{result["into_tag"]}": '
        f"{result['changed']} {noun} changed."
    )


def _counted(tags: Iterable[Mapping[str, Any]]) -> str:
    return ", ".join(f"{tag['name']} ({tag['count']})" for tag in tags)


def tag_counts(tags: Sequence[Mapping[str, Any]]) -> str:
    """One line per theme ("Night: dreams (5), ocean (1)"), themes in the order of their
    most-used tag; then the tags with no theme, then the loose ones. `tags` comes most used
    first, so each line keeps that order."""
    if not tags:
        return "No tags yet."
    themes: dict[str, list[Mapping[str, Any]]] = {}
    unthemed, loose = [], []
    for tag in tags:
        if tag.get("theme"):
            themes.setdefault(tag["theme"], []).append(tag)
        elif tag.get("loose"):
            loose.append(tag)
        else:
            unthemed.append(tag)
    lines = [f"{name}: {_counted(members)}" for name, members in themes.items()]
    if unthemed:
        lines.append(f"No theme yet: {_counted(unthemed)}")
    if loose:
        lines.append(f"Loose: {_counted(loose)}")
    return "\n".join(lines)


def theme_set(result: Mapping[str, Any]) -> str:
    tags = join_words(result["tags"])
    if result["theme"] is None:
        return f"Marked {tags} as loose."
    return f"Put {tags} in {result['theme']}."


def theme_renamed(result: Mapping[str, Any]) -> str:
    return f"Renamed {result['old_name']} to {result['new_name']}."


def validation_message(errors: Iterable[Mapping[str, Any]]) -> str:
    """Pydantic errors or an API 422 `detail` list -> 'tags: Tag limit is 8; got 9'.

    Both use the same {loc, msg} shape. Errors without a field (model-level rules)
    are just the message.
    """
    messages = []
    for error in errors:
        message = str(error.get("msg", "Invalid input")).removeprefix("Value error, ")
        fields = [
            str(part)
            for part in error.get("loc", ())
            if not isinstance(part, int) and part not in _CONTAINER_LOCS
        ]
        messages.append(f"{fields[-1]}: {message}" if fields else message)
    return "; ".join(messages) or "Invalid input"
