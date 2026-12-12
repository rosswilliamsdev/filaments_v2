"""PDF uploads (step 19, openspec document-upload "PDF text is extracted")."""

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from ui.markdown import render

from filaments.models import Filament
from filaments.uploads import UploadRefused, _paragraphs, escape_line_start, read_upload
from tests.pdf_fixtures import LEASE_PDF_LINES, make_pdf


def refused(raw: bytes) -> str:
    with pytest.raises(UploadRefused) as exc:
        read_upload("doc.pdf", raw)
    return str(exc.value)


# --- Refusals (no paragraph joining involved) -----------------------------------------


def test_scanned_pdf_refused():
    assert refused(make_pdf([[]])) == "This PDF has no text to search."


def test_too_many_pages_refused():
    assert refused(make_pdf([["x"]] * 11)) == "PDFs can have at most 10 pages."


def test_password_protected_refused():
    assert refused(make_pdf([["secret"]], password="pw")) == "This PDF is password-protected."


def test_corrupt_pdf_refused():
    assert refused(b"%PDF-1.7\nthis is not a pdf") == "This PDF can't be read."


# --- Escaping ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("line", "escaped"),
    [
        ("1. The tenant pays rent monthly", "1\\. The tenant pays rent monthly"),
        ("12) Notice period", "12\\) Notice period"),
        ("# 4 bedrooms", "\\# 4 bedrooms"),
        ("> see above", "\\> see above"),
        ("- deposit", "\\- deposit"),
        ("* deposit", "\\* deposit"),
        ("`x`", "\\`x`"),
        ("-5 degrees", "-5 degrees"),
        ("*bold* text", "*bold* text"),
        ("Plain text", "Plain text"),
    ],
)
def test_escape_line_start(line, escaped):
    assert escape_line_start(line) == escaped


def test_numbered_line_renders_as_text():
    html = str(render(escape_line_start("1. The tenant pays rent monthly")))

    assert "<ol" not in html
    assert "1. The tenant pays rent monthly" in html


# --- Text extraction (needs `_paragraphs`, task 8.1) ----------------------------------


def test_one_page_pdf():
    doc = read_upload("lease.pdf", make_pdf([LEASE_PDF_LINES]))

    assert doc.kind == "pdf"
    assert doc.title_hint == "lease"
    assert doc.tag_hints == []
    assert "Lease terms" in doc.body
    assert "Deposit: $1,200" in doc.body


def test_pages_separated_by_a_blank_line():
    doc = read_upload("x.pdf", make_pdf([["Page one."], ["Page two."]]))

    assert doc.body == "Page one.\n\nPage two."


def test_blank_page_between_text_pages_skipped():
    doc = read_upload("x.pdf", make_pdf([["Page one."], [], ["Page three."]]))

    assert doc.body == "Page one.\n\nPage three."


def test_wrapped_lines_joined_into_one_paragraph():
    assert _paragraphs(["The tenant pays rent", "monthly and on time."]) == [
        "The tenant pays rent monthly and on time."
    ]


def test_blank_line_starts_a_new_paragraph():
    assert _paragraphs(["First paragraph.", "", "Second paragraph."]) == [
        "First paragraph.",
        "Second paragraph.",
    ]


def test_hyphenated_word_rejoined():
    assert _paragraphs(["The deposit is refund-", "able on request."]) == [
        "The deposit is refundable on request."
    ]


def test_no_lines_no_paragraphs():
    assert _paragraphs([]) == []
    assert _paragraphs(["", ""]) == []


def test_numbered_pdf_line_stays_text():
    doc = read_upload("x.pdf", make_pdf([["1. The tenant pays rent monthly"]]))

    assert doc.body.startswith("1\\. The tenant")


# --- Through the page and search -------------------------------------------------------


@pytest.mark.django_db
def test_pdf_upload_is_searchable_in_feed_and_api(client):
    web = Client()
    web.force_login(get_user_model().objects.create_user("ross", password="x" * 12))
    pdf = SimpleUploadedFile("lease.pdf", make_pdf([LEASE_PDF_LINES]), "application/pdf")

    response = web.post("/upload", {"file": pdf, "title": "", "tags": "housing"})

    filament = Filament.objects.get()
    assert response.status_code == 303
    assert filament.title == "lease"
    assert filament.original.kind == "pdf"
    assert "lease" in web.get("/", {"q": "deposit"}).text.lower()
    items = client.get("/api/filaments", {"q": "deposit"}).json()["items"]
    assert [item["original_filename"] for item in items] == ["lease.pdf"]


# --- Paragraph rules beyond the basics -------------------------------------------------

PROSE = "The tenant shall pay the rent on the first day of each month"


def test_wrapped_line_with_a_capital_mid_sentence_joins():
    # A long line that doesn't end a sentence continues, even before a capitalised word.
    assert _paragraphs([PROSE + " to", "Mr Smith at the address above."]) == [
        PROSE + " to Mr Smith at the address above."
    ]


def test_heading_is_its_own_paragraph():
    assert _paragraphs(["Lease terms", PROSE + " in full,", "without deduction."]) == [
        "Lease terms",
        PROSE + " in full, without deduction.",
    ]


def test_form_fields_stay_apart():
    assert _paragraphs(["Deposit: $1,200", "Rent: $900", "Term: 12 months"]) == [
        "Deposit: $1,200",
        "Rent: $900",
        "Term: 12 months",
    ]


def test_sentence_end_then_new_sentence_breaks():
    assert _paragraphs([PROSE + ".", "Late payments incur a fee of five percent."]) == [
        PROSE + ".",
        "Late payments incur a fee of five percent.",
    ]


def test_hyphen_kept_before_a_capital_or_digit():
    assert _paragraphs([PROSE + " under COVID-", "19 rules and more text."]) == [
        PROSE + " under COVID- 19 rules and more text."
    ]


def test_dash_alone_is_not_a_hyphenated_word():
    assert _paragraphs([PROSE + " -", "and then more of the same text."]) == [
        PROSE + " - and then more of the same text."
    ]


def test_permissions_only_encryption_reads_fine():
    raw = make_pdf([["Statement balance: $40"]], password="", owner_password="owner")

    assert read_upload("statement.pdf", raw).body == "Statement balance: $40"


# --- Code review fixes --------------------------------------------------------------------


def test_nul_from_pdf_dropped():
    raw = make_pdf([["ab"]]).replace(b"(ab) Tj", b"(a\\000b) Tj")

    assert read_upload("x.pdf", raw).body == "ab"


@pytest.mark.django_db
def test_nul_from_pdf_saves():
    from filaments import services

    raw = make_pdf([["Deposit ab"]]).replace(b"(Deposit ab) Tj", b"(Deposit a\\000b) Tj")
    doc = read_upload("x.pdf", raw)

    filament = services.create_upload(title=doc.title_hint, tags=["home"], document=doc)
    assert filament.body == "Deposit ab"


@pytest.mark.parametrize(
    ("line", "escaped"),
    [
        ("~~~ fenced", "\\~~~ fenced"),
        ("[1]: http://example.com", "\\[1]: http://example.com"),
        ("~ approx", "~ approx"),
        ("[note] plain", "[note] plain"),
    ],
)
def test_escape_fences_and_link_references(line, escaped):
    assert escape_line_start(line) == escaped


def test_link_reference_line_stays_visible():
    html = str(render(escape_line_start("[1]: http://example.com") + "\n\nNext."))

    assert "[1]: http://example.com" in html
