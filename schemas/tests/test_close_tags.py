"""Close tags and the merge shapes (add-tag-dedup): see the tag-deduplication spec."""

from itertools import combinations

import pytest
from pydantic import ValidationError

from schemas import TagMerge, close_tag_message, is_close, tag_key


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("dreams", "dream"),
        ("to-do", "todo"),
        ("stories", "story"),
        ("boxes", "box"),
        ("classes", "class"),
        ("sizes", "size"),  # "-s" after a word ending in e
        ("menus", "menu"),
        ("taxis", "taxi"),
        ("heroes", "hero"),
        ("frendship", "friendship"),  # one letter missing (7+ characters)
        ("freindship", "friendship"),  # two letters swapped
        ("gratitude-journals", "gratitude-journal"),
    ],
)
def test_close(a, b):
    assert is_close(a, b) and is_close(b, a)


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("art", "arc"),  # a changed letter is never a slip
        ("peace", "place"),
        ("night", "light"),
        ("house", "horse"),
        ("parent", "patent"),
        ("plane", "planet"),  # an extra letter, but under 7 characters
        ("notes", "not"),  # "-es" only after x, ch, sh, ss, z, o
        ("hates", "hat"),
        ("gratitude-journal", "gratitude"),  # one inside another
        ("inner-work", "work"),
        ("songwriting", "writing"),
        ("dream", "dream"),  # the same tag isn't "close"
    ],
)
def test_not_close(a, b):
    assert not is_close(a, b)


def test_keys():
    assert tag_key("to-do-lists") == "todolist"
    assert tag_key("ponies") == "pony"


# Today's tags (2026-12-02): only dream/dreams should be close.
TODAYS_TAGS = (
    "journal spirituality winnie friendship inner-work practice psychedelics self-reflection "
    "adventure breath community co-parenting core-values creation delight dharma diet dream "
    "dreams equanimity fashion fear goddess gratitude gratitude-journal health home ideas "
    "insight intentions letting-go lyrics morning-routine mushrooms ocean productivity "
    "relationships second-test songwriting surrender test the-unknown todo vows work writing"
).split()


def test_todays_tags_have_one_close_pair():
    pairs = [(a, b) for a, b in combinations(TODAYS_TAGS, 2) if is_close(a, b)]
    assert pairs == [("dream", "dreams")]


def test_message_names_the_tag_to_use():
    assert close_tag_message("dreams", "dream") == (
        "dreams is close to your existing tag dream; use dream"
    )
    assert close_tag_message("idea", "ideas", in_request=True) == (
        "ideas and idea are the same tag; use ideas"
    )


def test_merge_names_are_normalized():
    merge = TagMerge(from_tag=" Dreams ", into_tag="Dream")
    assert (merge.from_tag, merge.into_tag) == ("dreams", "dream")


def test_merge_rejects_an_empty_name():
    with pytest.raises(ValidationError) as exc:
        TagMerge(from_tag="!!", into_tag="dream")
    [error] = exc.value.errors()
    assert error["loc"] == ("from_tag",)
    assert "empty" in error["msg"]
