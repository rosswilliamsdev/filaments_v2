"""Dictation and writing-guide shapes (add-voice-guide): see the shared-schemas spec."""

import pytest
from pydantic import ValidationError

from schemas import (
    MAX_DICTATION_LENGTH,
    DictationListParams,
    FilamentCreate,
    FilamentUpdate,
    GuideUpdate,
)

VALID = {"title": "Album cover ideas", "body": "Matte sleeve, hand-drawn type"}


def error_for(exc: pytest.ExceptionInfo[ValidationError]) -> tuple[tuple, str]:
    [error] = exc.value.errors()
    return error["loc"], error["msg"]


# --- Dictation on create -----------------------------------------------------------


def test_dictation_is_optional():
    assert FilamentCreate(**VALID).dictation is None


def test_dictation_kept_exactly_as_sent():
    raw = "  um so, like, matte sleeve\n"
    assert FilamentCreate(**VALID, dictation=raw).dictation == raw


def test_blank_dictation_rejected():
    with pytest.raises(ValidationError) as exc:
        FilamentCreate(**VALID, dictation=" \n ")
    assert error_for(exc) == (("dictation",), "Dictation can't be empty")


def test_dictation_length_limit():
    FilamentCreate(**VALID, dictation="a" * MAX_DICTATION_LENGTH)
    with pytest.raises(ValidationError) as exc:
        FilamentCreate(**VALID, dictation="a" * (MAX_DICTATION_LENGTH + 1))
    assert error_for(exc) == (
        ("dictation",),
        "Dictation is too long (20,000 characters max); save the note without it",
    )


def test_null_dictation_rejected_and_not_offered():
    with pytest.raises(ValidationError):
        FilamentCreate(**VALID, dictation=None)
    prop = FilamentCreate.model_json_schema()["properties"]["dictation"]
    assert "default" not in prop
    assert "exactly as received" in prop["description"]


# --- Dictation on update -----------------------------------------------------------


def test_update_with_body_and_dictation():
    update = FilamentUpdate(body="New body", dictation="also on wifi")
    assert update.model_fields_set == {"body", "dictation"}
    assert update.changes() == {"body": "New body"}  # stored apart
    assert update.dictation == "also on wifi"


def test_update_with_dictation_alone_rejected():
    with pytest.raises(ValidationError) as exc:
        FilamentUpdate(dictation="also on wifi")
    assert error_for(exc)[1] == "Send the new body with the dictation"


def test_update_with_title_and_dictation_but_no_body_rejected():
    with pytest.raises(ValidationError) as exc:
        FilamentUpdate(title="New", dictation="also on wifi")
    assert error_for(exc)[1] == "Send the new body with the dictation"


def test_update_rejects_null_dictation():
    with pytest.raises(ValidationError):
        FilamentUpdate(body="New body", dictation=None)


def test_empty_update_message_unchanged():
    with pytest.raises(ValidationError) as exc:
        FilamentUpdate()
    assert error_for(exc)[1] == "Send at least one of title, body or tags"


# --- Dictation list ---------------------------------------------------------------


def test_dictation_list_defaults():
    params = DictationListParams()
    assert (params.limit, params.offset) == (5, 0)


@pytest.mark.parametrize(
    ("overrides", "field"),
    [({"limit": 21}, "limit"), ({"limit": 0}, "limit"), ({"offset": -1}, "offset")],
)
def test_dictation_list_bounds(overrides, field):
    with pytest.raises(ValidationError) as exc:
        DictationListParams(**overrides)
    assert error_for(exc)[0] == (field,)


# --- Guide ------------------------------------------------------------------------


def test_guide_update_valid():
    update = GuideUpdate(text="# Rules\n", version="v1")
    assert update.text == "# Rules\n"


def test_guide_too_long():
    GuideUpdate(text="a" * 4000, version="v1")
    with pytest.raises(ValidationError) as exc:
        GuideUpdate(text="a" * 4001, version="v1")
    assert error_for(exc) == (("text",), "The guide is too long (4,000 characters max)")


def test_guide_empty():
    with pytest.raises(ValidationError) as exc:
        GuideUpdate(text="  \n", version="v1")
    assert error_for(exc) == (("text",), "The guide can't be empty")


def test_guide_needs_version():
    with pytest.raises(ValidationError) as exc:
        GuideUpdate(text="Rules")
    assert error_for(exc)[0] == ("version",)
