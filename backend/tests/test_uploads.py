"""Reading uploaded files (`filaments/uploads.py`): pure functions, no database."""

import pytest

from filaments.uploads import (
    MAX_BODY_CHARS,
    MAX_FILE_BYTES,
    UploadRefused,
    clean_filename,
    read_upload,
)

PNG = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01"


def refused(name: str, raw: bytes) -> str:
    with pytest.raises(UploadRefused) as exc:
        read_upload(name, raw)
    return str(exc.value)


# --- Kind and limits ----------------------------------------------------------------


def test_image_renamed_to_md_refused():
    assert refused("notes.md", PNG) == "Upload a Markdown or PDF file."


def test_latin1_text_refused():
    assert refused("menu.md", "café".encode("latin-1")) == "This file isn't UTF-8 text."


def test_file_too_large():
    assert refused("big.md", b"a" * (MAX_FILE_BYTES + 1)) == "Files can be at most 5 MB."


def test_plain_text_file_is_markdown():
    doc = read_upload("todo.txt", b"buy oil\nfix shelf\n")

    assert doc.kind == "markdown"
    assert doc.body == "buy oil\nfix shelf"
    assert doc.title_hint == "todo"


def test_bom_removed():
    doc = read_upload("a.md", "\ufeffHello".encode())

    assert doc.body == "Hello"


def test_data_kept_byte_for_byte():
    raw = "\ufeff# Title\n\nBody\n".encode()

    assert read_upload("a.md", raw).data == raw


@pytest.mark.parametrize(
    ("name", "expected"),
    [
        ("../../etc/notes.md", "notes.md"),
        ("C:\\Users\\me\\lease.md", "lease.md"),
        ("bad\x07name\x00.md", "badname.md"),
        ("", "upload"),
        ("x" * 300 + ".md", "x" * 255),
    ],
)
def test_clean_filename(name, expected):
    assert clean_filename(name) == expected


# --- Front matter and titles ---------------------------------------------------------


def test_front_matter_title_and_tags():
    raw = b"---\ntitle: Lease notes\ntags: [Housing, rental_docs]\n---\nDeposit is $1,200.\n"
    doc = read_upload("x.md", raw)

    assert doc.title_hint == "Lease notes"
    assert doc.tag_hints == ["housing", "rental-docs"]
    assert doc.body == "Deposit is $1,200."


def test_front_matter_tags_as_comma_string():
    doc = read_upload("x.md", b"---\ntags: home, Wood Work\n---\nText")

    assert doc.tag_hints == ["home", "wood-work"]


def test_invalid_tag_hint_kept_as_written():
    doc = read_upload("x.md", b"---\ntags: ['!!!', home]\n---\nText")

    assert doc.tag_hints == ["!!!", "home"]


def test_duplicate_tag_hints_merged():
    doc = read_upload("x.md", b"---\ntags: [Home, home]\n---\nText")

    assert doc.tag_hints == ["home"]


def test_front_matter_closed_with_dots():
    doc = read_upload("x.md", b"---\ntitle: T\n...\nText")

    assert (doc.title_hint, doc.body) == ("T", "Text")


def test_broken_front_matter_kept_in_body():
    raw = b"---\ntitle: [unclosed\n---\nText"
    doc = read_upload("lease.md", raw)

    assert doc.body == raw.decode()
    assert doc.title_hint == "lease"
    assert doc.tag_hints == []


def test_front_matter_that_is_not_a_mapping_kept():
    raw = b"---\n- a\n- b\n---\nText"

    assert read_upload("x.md", raw).body == raw.decode()


def test_unclosed_front_matter_kept():
    raw = b"---\ntitle: T\nText"

    assert read_upload("x.md", raw).body == raw.decode()


def test_empty_front_matter_removed():
    assert read_upload("x.md", b"---\n---\nText").body == "Text"


def test_heading_as_title_removed_from_body():
    doc = read_upload("x.md", b"# Shelf plans\n\nTwo brackets.\n")

    assert doc.title_hint == "Shelf plans"
    assert doc.body == "Two brackets."
    assert doc.tag_hints == []


def test_heading_after_front_matter():
    doc = read_upload("x.md", b"---\ntags: [home]\n---\n\n# Shelf plans\nText")

    assert (doc.title_hint, doc.body) == ("Shelf plans", "Text")


def test_heading_kept_when_front_matter_has_title():
    doc = read_upload("x.md", b"---\ntitle: Lease\n---\n# Terms\nText")

    assert doc.title_hint == "Lease"
    assert doc.body == "# Terms\nText"


def test_second_level_heading_is_not_a_title():
    doc = read_upload("garden-layout.md", b"## Beds\nText")

    assert doc.title_hint == "garden-layout"
    assert doc.body == "## Beds\nText"


def test_filename_as_title():
    assert read_upload("garden-layout.md", b"Text").title_hint == "garden-layout"


def test_title_hint_cut_to_200():
    doc = read_upload("x.md", ("# " + "a" * 250 + "\nText").encode())

    assert len(doc.title_hint) == 200


def test_crlf_front_matter():
    doc = read_upload("x.md", b"---\r\ntitle: T\r\n---\r\nText\r\n")

    assert (doc.title_hint, doc.body) == ("T", "Text")


def test_everything_else_kept_exactly():
    body = "See [[Other note]] and ![pic](a.png).\n\n<b>raw</b>\n\n    code"
    assert read_upload("x.md", body.encode()).body == body


# --- Empty and too long ----------------------------------------------------------


def test_only_front_matter_refused():
    assert refused("x.md", b"---\ntitle: T\n---\n\n") == "This file has no text."


def test_only_a_heading_refused():
    assert refused("x.md", b"# Title\n") == "This file has no text."


def test_empty_file_refused():
    assert refused("x.md", b"") == "This file has no text."


def test_body_at_the_cap_accepted():
    assert len(read_upload("x.md", b"a" * MAX_BODY_CHARS).body) == MAX_BODY_CHARS


def test_body_over_the_cap_refused():
    message = refused("x.md", b"a" * (MAX_BODY_CHARS + 1))

    assert message == "This document is too long: at most 200,000 characters of text."


@pytest.mark.django_db
def test_body_at_the_cap_builds_a_search_vector():
    """The worst case for tsvector size: 200,000 characters of all-different words."""
    import random
    import string

    from filaments.models import Filament

    rng = random.Random(19)
    words, length = [], 0
    while length < MAX_BODY_CHARS - 10:
        word = "".join(rng.choices(string.ascii_lowercase, k=8))
        words.append(word)
        length += 9
    body = " ".join(words)[:MAX_BODY_CHARS]

    filament = Filament.objects.create(title="Long", body=body, source="upload")

    assert Filament.objects.filter(pk=filament.pk, search_vector=words[100]).exists()


# --- Code review fixes --------------------------------------------------------------------


def test_nul_in_front_matter_dropped():
    doc = read_upload("x.md", b'---\ntitle: "a\\0b"\ntags: ["c\\0d"]\n---\nText')

    assert doc.title_hint == "ab"
    assert "\x00" not in "".join(doc.tag_hints)


def test_date_title_from_front_matter():
    assert read_upload("file.md", b"---\ntitle: 2026-12-12\n---\nText").title_hint == "2026-12-12"
