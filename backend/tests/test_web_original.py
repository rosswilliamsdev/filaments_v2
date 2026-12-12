"""The original file of an upload: the pane link and the download (step 19)."""

import uuid

import pytest
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import Client
from django.test.utils import CaptureQueriesContext
from ui.views import human_size

from filaments import services
from filaments.models import Filament
from filaments.uploads import read_upload

pytestmark = pytest.mark.django_db

RAW = b"# Lease\n\nDeposit is $1,200.\n"


@pytest.fixture
def web():
    client = Client()
    client.force_login(get_user_model().objects.create_user("ross", password="x" * 12))
    return client


def uploaded(name="lease.md", raw=RAW) -> Filament:
    return services.create_upload(title="Lease", tags=["housing"], document=read_upload(name, raw))


# --- Download ------------------------------------------------------------------------


def test_download_is_the_file_byte_for_byte(web):
    filament = uploaded()

    response = web.get(f"/filaments/{filament.pk}/original")

    assert response.status_code == 200
    assert response.content == RAW
    assert response["Content-Type"] == "text/markdown; charset=utf-8"
    assert response["Content-Disposition"] == 'attachment; filename="lease.md"'
    assert response["X-Content-Type-Options"] == "nosniff"
    assert response["Cache-Control"] == "private, no-store"


def test_unicode_filename_uses_filename_star(web):
    filament = uploaded(name="café notes.md")

    disposition = web.get(f"/filaments/{filament.pk}/original")["Content-Disposition"]

    assert disposition == "attachment; filename*=utf-8''caf%C3%A9%20notes.md"


def test_original_unchanged_after_body_edit(web):
    filament = uploaded()
    services.save_web_edit(filament.pk, {"body": "Edited"}, expected_updated_at=filament.updated_at)

    assert web.get(f"/filaments/{filament.pk}/original").content == RAW


def test_note_without_original_is_404(web):
    filament = Filament.objects.create(title="T", body="B", source="claude")

    assert web.get(f"/filaments/{filament.pk}/original").status_code == 404


def test_deleted_note_is_404(web):
    filament = uploaded()
    services.soft_delete_filament(filament)

    assert web.get(f"/filaments/{filament.pk}/original").status_code == 404


@pytest.mark.parametrize("pk", [str(uuid.uuid4()), "not-a-uuid"])
def test_unknown_id_is_404(web, pk):
    assert web.get(f"/filaments/{pk}/original").status_code == 404


def test_signed_out_gets_no_file():
    filament = uploaded()

    response = Client().get(f"/filaments/{filament.pk}/original")

    assert response.status_code == 302
    assert response["Location"].startswith("/accounts/login/?next=")
    assert RAW not in response.content


# --- Pane link -----------------------------------------------------------------------


def test_pane_links_the_original(web):
    filament = uploaded()

    html = web.get(f"/filaments/{filament.pk}").text

    assert f'href="/filaments/{filament.pk}/original" download' in html
    assert "lease.md (28 bytes)" in html


def test_pane_has_no_link_for_a_claude_note(web):
    filament = Filament.objects.create(title="T", body="B", source="claude")

    assert "Original file" not in web.get(f"/filaments/{filament.pk}").text


@pytest.mark.parametrize(
    ("size", "text"),
    [(1, "1 byte"), (512, "512 bytes"), (120 * 1024, "120 KB"), (int(1.4 * 1024 * 1024), "1.4 MB")],
)
def test_human_size(size, text):
    assert human_size(size) == text


# --- The feed never loads file bytes ---------------------------------------------------


def test_feed_does_not_load_file_bytes(web):
    uploaded()

    with CaptureQueriesContext(connection) as queries:
        web.get("/")

    feed_sql = [q["sql"] for q in queries.captured_queries if "filaments_original" in q["sql"]]
    assert feed_sql, "the feed should join the original for its filename"
    assert not any('"filaments_original"."data"' in sql for sql in feed_sql)


@pytest.mark.parametrize(
    ("size", "text"), [(1_047_000, "1022 KB"), (1_048_500, "1.0 MB"), (1024 * 1024, "1.0 MB")]
)
def test_human_size_near_a_megabyte(size, text):
    assert human_size(size) == text
