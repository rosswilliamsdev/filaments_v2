"""The writing guide: the one short document Claude follows when it writes notes."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, Field
from pydantic_core import PydanticCustomError

MAX_GUIDE_LENGTH = 4_000


def _guide_text(text: str) -> str:
    # Checked by hand (not max_length) so both messages are the plain ones Claude speaks.
    if not text.strip():
        raise PydanticCustomError("blank", "The guide can't be empty")
    if len(text) > MAX_GUIDE_LENGTH:
        raise PydanticCustomError("guide_too_long", "The guide is too long (4,000 characters max)")
    return text


GuideText = Annotated[
    str,
    AfterValidator(_guide_text),
    Field(description="The whole guide as Markdown, up to 4,000 characters."),
]
GuideVersion = Annotated[
    str,
    Field(
        min_length=1,
        description="The version from get_writing_guide, so a newer change isn't overwritten.",
    ),
]


class GuideOut(BaseModel):
    text: str
    version: str


class GuideUpdate(BaseModel):
    """Replaces the whole guide, based on the version the caller read."""

    text: GuideText
    version: GuideVersion
