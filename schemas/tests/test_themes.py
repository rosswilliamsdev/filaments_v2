"""Theme shapes (tag-themes-graph, step 20)."""

import datetime as dt

import pytest
from pydantic import ValidationError

from schemas import FilamentOut, TagWithCount, ThemeAssign, ThemeRename


def messages(exc: pytest.ExceptionInfo[ValidationError]) -> list[str]:
    return [error["msg"] for error in exc.value.errors()]


def test_tags_are_normalized_and_deduped():
    data = ThemeAssign(tags=[" Ocean ", "ocean", "Deep Sea"], theme="Night")

    assert data.tags == ["ocean", "deep-sea"]
    assert data.theme == "Night"
    assert data.loose is False


def test_theme_name_is_trimmed_and_inner_spaces_collapsed():
    assert ThemeAssign(tags=["ocean"], theme="  The   Deep ").theme == "The Deep"


def test_loose():
    data = ThemeAssign(tags=["journal"], loose=True)

    assert (data.theme, data.loose) == (None, True)


@pytest.mark.parametrize("fields", [{}, {"theme": "Night", "loose": True}])
def test_exactly_one_of_theme_and_loose(fields):
    with pytest.raises(ValidationError) as exc:
        ThemeAssign(tags=["ocean"], **fields)

    assert messages(exc) == ["Give a theme, or mark the tags loose"]


def test_at_most_twenty_tags():
    with pytest.raises(ValidationError) as exc:
        ThemeAssign(tags=[f"tag-{n}" for n in range(21)], theme="Night")

    assert messages(exc) == ["Set at most 20 tags at once; got 21"]


def test_at_least_one_tag():
    with pytest.raises(ValidationError) as exc:
        ThemeAssign(tags=[], theme="Night")

    assert messages(exc) == ["Name at least one tag"]


def test_bad_tag_is_refused_with_the_tag_rule():
    with pytest.raises(ValidationError) as exc:
        ThemeAssign(tags=["!!!"], theme="Night")

    assert messages(exc) == ["Tag '!!!' is empty after removing punctuation"]


def test_long_theme_name_refused():
    with pytest.raises(ValidationError) as exc:
        ThemeAssign(tags=["ocean"], theme="x" * 41)

    assert messages(exc) == ["Theme names are at most 40 characters"]
    assert exc.value.errors()[0]["loc"] == ("theme",)


def test_forty_characters_is_fine():
    assert ThemeAssign(tags=["ocean"], theme="x" * 40).theme == "x" * 40


def test_blank_theme_name_refused():
    with pytest.raises(ValidationError) as exc:
        ThemeRename(theme="Night", new_name="   ")

    assert messages(exc) == ["Theme names can't be empty"]


def test_rename():
    data = ThemeRename(theme=" night ", new_name="The Deep")

    assert (data.theme, data.new_name) == ("night", "The Deep")


def test_tag_with_count_defaults():
    assert TagWithCount(name="ocean", count=1).model_dump() == {
        "name": "ocean",
        "count": 1,
        "theme": None,
        "loose": False,
    }


def test_filament_out_unthemed_tags_sorted():
    now = dt.datetime(2026, 12, 13, tzinfo=dt.UTC)
    out = FilamentOut(
        id="1784d374-fa73-4878-8a5f-4a624b6302a9",
        title="T",
        body="B",
        tags=["ocean", "fear"],
        source="claude",
        unthemed_tags=["ocean", "fear"],
        created_at=now,
        updated_at=now,
    )

    assert out.unthemed_tags == ["fear", "ocean"]
