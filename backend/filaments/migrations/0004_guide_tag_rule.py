"""Add the close-tag rule to the stored writing guide, once (add-tag-dedup, step 18).

The guide is the user's: this only appends one line, under "## Tags and dates" when that
heading is there (else in a new "## Tags" section), and skips if the line is already
present or the guide would pass 4,000 characters. A frozen copy of the line, so this
migration always adds the same text.
"""

import logging

from django.db import migrations

logger = logging.getLogger(__name__)

RULE = (
    "- Before making a new tag, check list_tags for plurals, synonyms and overlapping tags "
    "(dream / dreams, inner-work / self-reflection). Use the existing tag."
)
HEADING = "## Tags and dates"
MAX_LENGTH = 4_000


def with_rule(text: str) -> str:
    """The guide text with the rule added, or unchanged if it can't or needn't be."""
    if RULE in text:
        return text
    lines = text.splitlines()
    if HEADING in lines:
        # After the heading's last bullet: before the next blank line or heading.
        at = lines.index(HEADING) + 1
        while at < len(lines) and lines[at].strip() and not lines[at].startswith("#"):
            at += 1
        new = "\n".join([*lines[:at], RULE, *lines[at:]])
    else:
        new = "\n".join([*lines, "", "## Tags", RULE])
    new += "\n"
    if len(new) > MAX_LENGTH:
        logger.warning("Writing guide too long to add the tag rule; skipped")
        return text
    return new


def add_rule(apps, schema_editor):
    WritingGuide = apps.get_model("filaments", "WritingGuide")
    guide = WritingGuide.objects.filter(pk=1).first()
    if guide is None:
        return
    text = with_rule(guide.text)
    if text != guide.text:
        guide.text = text
        guide.save(update_fields=["text", "updated_at"])


def remove_rule(apps, schema_editor):
    WritingGuide = apps.get_model("filaments", "WritingGuide")
    guide = WritingGuide.objects.filter(pk=1).first()
    if guide is None or RULE not in guide.text:
        return
    lines = [line for line in guide.text.splitlines() if line != RULE]
    guide.text = "\n".join(lines) + "\n"
    guide.save(update_fields=["text", "updated_at"])


class Migration(migrations.Migration):
    dependencies = [("filaments", "0003_seed_writing_guide")]

    operations = [migrations.RunPython(add_rule, remove_rule)]
