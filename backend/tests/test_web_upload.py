"""The upload page (step 19, openspec document-upload): form, prefill, refusals."""

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client

from filaments.models import Filament, Original, Tag

pytestmark = pytest.mark.django_db

LEASE = b"---\ntitle: Lease notes\ntags: [Housing, rental_docs]\n---\nDeposit is $1,200.\n"
SHELF = b"# Shelf plans\n\nTwo brackets, 30 cm apart.\n"
PNG = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR"


@pytest.fixture
def web():
    client = Client()
    client.force_login(get_user_model().objects.create_user("ross", password="x" * 12))
    return client


def md(name="shelf.md", raw=SHELF):
    return SimpleUploadedFile(name, raw, content_type="text/markdown")


def submit(web, *, file=None, title="", tags="woodwork, home", **extra):
    data = {"title": title, "tags": tags, **extra}
    if file is not None:
        data["file"] = file
    return web.post("/upload", data)


def read(web, *, file=None, title="", tags=""):
    return submit(web, file=file, title=title, tags=tags, step="read", HTTP_HX_REQUEST="true")


def tagged(*names):
    filament = Filament.objects.create(title="Old", body="Old", source="claude")
    filament.tags.set([Tag.objects.get_or_create(name=n)[0] for n in names])


# --- Page and access -----------------------------------------------------------------


def test_signed_out_redirected_to_login():
    response = Client().get("/upload")

    assert response.status_code == 302
    assert response["Location"] == "/accounts/login/?next=/upload"


def test_signed_out_post_saves_nothing():
    response = Client().post("/upload", {"file": md(), "tags": "home"})

    assert response.status_code == 302
    assert not Filament.objects.exists()


def test_form_shows_fields(web):
    html = web.get("/upload").text

    assert 'enctype="multipart/form-data"' in html
    assert 'name="file"' in html and 'name="title"' in html and 'name="tags"' in html
    assert 'hx-vals=\'{"step": "read"}\'' in html
    assert 'aria-current="page">Upload</a>' in html


def test_header_links_to_upload(web):
    html = web.get("/").text

    assert (
        '<a href="/upload" class="btn btn-ghost min-h-11 px-2 text-sm md:px-4">Upload</a>' in html
    )


def test_csrf_required():
    client = Client(enforce_csrf_checks=True)
    client.force_login(get_user_model().objects.create_user("ross", password="x" * 12))

    response = client.post("/upload", {"file": md(), "tags": "home"})

    assert response.status_code == 403
    assert not Filament.objects.exists()


# --- Success -------------------------------------------------------------------------


def test_upload_markdown_opens_the_new_filament(web):
    response = submit(web, file=md(), title="Shelf plans", tags="woodwork, home")

    filament = Filament.objects.get()
    assert response.status_code == 303
    assert response["Location"] == f"/filaments/{filament.pk}"
    assert filament.source == "upload"
    assert filament.title == "Shelf plans"
    assert sorted(t.name for t in filament.tags.all()) == ["home", "woodwork"]
    assert filament.body == "Two brackets, 30 cm apart."
    assert bytes(filament.original.data) == SHELF


def test_empty_title_uses_the_file_hint(web):
    submit(web, file=md(), title="  ")

    assert Filament.objects.get().title == "Shelf plans"


def test_typed_title_wins_over_the_hint(web):
    submit(web, file=md(), title="Brackets")

    assert Filament.objects.get().title == "Brackets"


def test_plain_text_file_accepted(web):
    submit(web, file=md("todo.txt", b"buy oil"))

    assert Filament.objects.get().title == "todo"


# --- Refusals ------------------------------------------------------------------------


def assert_refused(response, field, message):
    assert response.status_code == 422
    html = response.content.decode()
    assert f'id="error-{field}" class="field-error" role="alert">{message}</p>' in html
    assert not Filament.objects.exists()
    assert not Original.objects.exists()


def test_no_tags(web):
    response = submit(web, file=md(), title="Shelf", tags=" , ")

    assert_refused(response, "tags", "Add at least one tag.")
    assert 'value="Shelf"' in response.text
    assert "Choose the file again." in response.text


def test_nine_tags(web):
    response = submit(web, file=md(), tags=", ".join(f"t{i}" for i in range(9)))

    assert_refused(response, "tags", "Tag limit is 8; got 9")


def test_near_duplicate_tag(web):
    tagged("dream")

    response = submit(web, file=md(), tags="dreams")

    assert response.status_code == 422
    assert "close to your existing tag dream" in response.text
    assert not Filament.objects.filter(source="upload").exists()
    assert not Tag.objects.filter(name="dreams").exists()


def test_no_file(web):
    response = submit(web, title="Shelf")

    assert_refused(response, "file", "Choose a file.")
    assert "Choose the file again." not in response.text


def test_too_large(web, monkeypatch):
    monkeypatch.setattr("ui.views.MAX_FILE_BYTES", 10)

    response = submit(web, file=md(raw=b"x" * 11))

    assert_refused(response, "file", "Files can be at most 5 MB.")


def test_wrong_type(web):
    response = submit(web, file=md("notes.md", PNG))

    assert_refused(response, "file", "Upload a Markdown or PDF file.")


def test_not_utf8(web):
    response = submit(web, file=md("menu.md", "café".encode("latin-1")))

    assert_refused(response, "file", "This file isn&#x27;t UTF-8 text.")


def test_file_and_tag_problems_shown_together(web):
    response = submit(web, file=md("notes.md", PNG), tags="")

    assert_refused(response, "file", "Upload a Markdown or PDF file.")
    assert "Add at least one tag." in response.text


def test_title_too_long(web):
    response = submit(web, file=md(), title="a" * 201)

    assert_refused(response, "title", "Title is too long (200 characters max)")


# --- Prefill -------------------------------------------------------------------------


def test_read_fills_title_and_tags_and_saves_nothing(web):
    response = read(web, file=md("lease.md", LEASE))

    assert response.status_code == 200
    assert response.text.lstrip().startswith('<div id="upload-fields">')
    assert 'value="Lease notes"' in response.text
    assert 'value="housing, rental-docs"' in response.text
    assert "<html" not in response.text
    assert not Filament.objects.exists()


def test_read_heading_title_and_no_tags(web):
    response = read(web, file=md())

    assert 'value="Shelf plans"' in response.text
    assert 'id="upload-tags" name="tags" type="text" value=""' in response.text


def test_read_swaps_close_tag_for_existing(web):
    tagged("dream")

    response = read(web, file=md("d.md", b"---\ntags: [dreams]\n---\nText"))

    assert 'value="dream"' in response.text


def test_read_keeps_typed_values(web):
    response = read(web, file=md("lease.md", LEASE), title="Mine", tags="home")

    assert 'value="Mine"' in response.text
    assert 'value="home"' in response.text


def test_read_reports_file_problem(web):
    response = read(web, file=md("notes.md", PNG))

    assert response.status_code == 422
    assert "Upload a Markdown or PDF file." in response.text
    assert not Filament.objects.exists()


def test_signed_out_file_read_sends_to_login():
    response = Client().post("/upload", {"file": md(), "step": "read"}, HTTP_HX_REQUEST="true")

    assert response.status_code == 204
    assert response["HX-Redirect"] == "/accounts/login/?next=/upload"
    assert not Filament.objects.exists()
