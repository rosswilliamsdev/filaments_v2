"""Seed the writing guide with the rules settled on 2026-12-02 (add-voice-guide).

A frozen copy, so this migration seeds the same text forever. `filaments.default_guide`
holds the current default, used only if the row is ever missing.
"""

from django.db import migrations

DEFAULT_GUIDE = """\
# Writing guide

Follow this whenever you save or change a note. Notes are in my words, not yours.

## Cleanup
- Take out "um", "uh", filler "like", stutters, false starts, and spoken corrections \
("scratch that", "I mean"). Keep the corrected version.
- Keep everything else the way I said it, including hedges like "kind of", "honestly" \
and "bugs me".
- Never reword, smooth out or summarise what I said. Fix only obvious mishearings.
- Pass my words unchanged as `dictation`. Clean up only the body.

## Voice
- First person, from my point of view. Never mention Claude.
- No sign-offs or signatures.

## Shape
- One dictation is one note. Never split it, even when it covers several topics.
- Add structure where it helps: headings in long notes, bold for key points, bullets \
for related points. The sentences inside stay as I said them.
- Titles are plain, descriptive labels.
- To-do lists always carry their date.

## Changing a note
- "Add to a note" means append my new words at the end. Leave earlier text as it is.
- Work it into the note only when I ask for that.

## Tags and dates
- Call list_tags first and reuse tags that fit. At most 8.
- Longer notes, like journal entries, get several tags, not just one or two.
- Dates are my local days, written YYYY-MM-DD.

## Deleting
- Only delete a note when I explicitly ask.

## Voice examples
Short quotes of how I talk, picked during a voice check. None yet.
"""



def seed(apps, schema_editor):
    WritingGuide = apps.get_model("filaments", "WritingGuide")
    WritingGuide.objects.get_or_create(id=1, defaults={"text": DEFAULT_GUIDE})


def unseed(apps, schema_editor):
    apps.get_model("filaments", "WritingGuide").objects.filter(id=1).delete()


class Migration(migrations.Migration):
    dependencies = [("filaments", "0002_dictations_and_guide")]

    operations = [migrations.RunPython(seed, unseed)]
