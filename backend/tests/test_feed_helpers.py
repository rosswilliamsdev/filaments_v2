"""The feed's query parsing, URL building and excerpts (no database)."""

from django.http import QueryDict
from ui.feed import excerpt, feed_url, parse_params


def parse(query: str):
    return parse_params(QueryDict(query))


# --- Parsing ---------------------------------------------------------------------------


def test_defaults():
    feed = parse("")

    assert feed.error is None
    assert (feed.q, feed.tags, feed.offset) == ("", [], 0)
    assert feed.params.limit == 20
    assert not feed.is_filtered


def test_tags_are_normalized_like_written_tags():
    feed = parse("tag=Shopping%20List&tag=shopping-list&tag=Printing")

    assert sorted(feed.tags) == ["printing", "shopping-list"]
    assert feed.is_filtered


def test_limit_cannot_be_set_from_the_url():
    assert parse("limit=100").params.limit == 20


def test_too_long_tag_gives_the_schema_message():
    feed = parse("tag=" + "a" * 60)

    assert feed.params is None
    assert "longer than 50 characters" in feed.error


def test_negative_offset_gives_a_message():
    feed = parse("offset=-5")

    assert feed.params is None
    assert feed.error.startswith("Can't use that page:")


def test_non_numeric_offset_gives_a_message():
    assert parse("offset=abc").error.startswith("Can't use that page:")


def test_valid_tags_survive_an_error():
    feed = parse("tag=Music&tag=" + "a" * 60 + "&tag=%23&offset=-1&tag=music")

    assert feed.params is None
    assert feed.tags == ["music"]


def test_search_text_survives_an_error():
    # So the box still shows what was typed.
    assert parse("q=album&offset=-1").q == "album"


# --- URLs ------------------------------------------------------------------------------


def test_feed_url_empty_is_root():
    assert feed_url() == "/"


def test_feed_url_sorts_and_dedupes_tags():
    assert feed_url("album", ["music", "art", "music"]) == "/?q=album&tag=art&tag=music"


def test_feed_url_add_and_remove_tag():
    assert feed_url("", ["music"], add_tag="art") == "/?tag=art&tag=music"
    assert feed_url("x", ["music", "art"], remove_tag="art") == "/?q=x&tag=music"


def test_feed_url_offset_and_escaping():
    assert feed_url("a b&c", [], offset=20) == "/?q=a+b%26c&offset=20"


# --- Excerpts --------------------------------------------------------------------------


def test_excerpt_strips_headings_and_emphasis():
    assert excerpt("# Shelf brackets\n\n**2 kilos** of PLA") == "Shelf brackets 2 kilos of PLA"


def test_excerpt_keeps_link_and_image_text():
    assert excerpt("See [the docs](https://x.y) and ![a cat](c.png)") == "See the docs and a cat"


def test_excerpt_strips_inline_code_lists_quotes_and_fences():
    body = "- one\n* two\n1. three\n> quoted `code`\n```python\nprint(1)\n```"

    assert excerpt(body) == "one two three quoted code print(1)"


def test_excerpt_keeps_snake_case():
    assert excerpt("rename file_name _now_") == "rename file_name now"


def test_excerpt_cuts_at_a_word_boundary():
    text = excerpt("word " * 60, length=22)

    assert text == "word word word word…"
    assert len(text) <= 23


def test_excerpt_drops_horizontal_rules():
    assert excerpt("Intro\n\n---\n\n* * *\n\nNext") == "Intro Next"


def test_excerpt_keeps_a_lone_asterisk():
    assert excerpt("Ratio 2*3 and *really* ~~not~~ so") == "Ratio 2*3 and really not so"
