"""The web UI's "What I said" section and the /guide page (add-voice-guide)."""

from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from filaments import services
from filaments.models import Dictation
from tests.test_web_detail import ORIGIN, make, path

pytestmark = pytest.mark.django_db


@pytest.fixture
def web():
    client = Client()
    client.force_login(get_user_model().objects.create_user("ross", password="pw"))
    return client


def pane(filament) -> dict:
    return {
        "HX-Request": "true",
        "HX-Target": "detail-pane",
        "HX-Current-URL": ORIGIN + path(filament),
    }


# --- "What I said" ---------------------------------------------------------------


def test_what_i_said_lists_dictations_oldest_first(web):
    shelf = make("Shelf brackets")
    Dictation.objects.create(filament=shelf, text="so um the shelf, like, wobbles")
    Dictation.objects.create(filament=shelf, text="also\nthe left one")

    html = web.get(path(shelf)).text

    assert '<details class="dictations' in html and "<details open" not in html  # closed
    assert '<summary class="disclosure">What I said</summary>' in html
    assert html.index("the shelf, like, wobbles") < html.index("also\nthe left one")
    assert html.count('class="dictation-text') == 2


def test_dictation_is_plain_text_not_markdown(web):
    shelf = make("Shelf brackets")
    Dictation.objects.create(filament=shelf, text="<b>bold</b> and **stars**")

    html = web.get(path(shelf)).text

    assert "&lt;b&gt;bold&lt;/b&gt; and **stars**" in html
    assert "<strong>stars</strong>" not in html


def test_no_section_without_dictations(web):
    shelf = make("Shelf brackets")

    assert "What I said" not in web.get(path(shelf)).text


def test_editor_shows_dictations_read_only(web):
    shelf = make("Shelf brackets")
    Dictation.objects.create(filament=shelf, text="the shelf wobbles")

    html = web.get(f"{path(shelf)}/edit", headers=pane(shelf)).text

    assert "What I said" in html and "the shelf wobbles" in html
    assert 'name="dictation' not in html  # no field for it


def test_web_save_adds_no_dictation(web):
    shelf = make("Shelf brackets")
    version = shelf.updated_at.isoformat()
    web.post(
        f"{path(shelf)}/edit",
        {"body": "Edited", "version": version},
        headers={"HX-Request": "true", "HX-Current-URL": ORIGIN + path(shelf)},
    )

    assert shelf.dictations.count() == 0


# --- /guide ----------------------------------------------------------------------


def test_header_links_to_the_guide(web):
    html = web.get("/").text

    assert (
        '<a href="/guide" class="btn btn-ghost min-h-11 px-2 text-sm md:px-4">Writing guide</a>'
        in html
    )


def test_guide_needs_a_session():
    response = Client().get("/guide")

    assert response.status_code == 302
    assert response["Location"] == "/accounts/login/?next=/guide"


def test_guide_page_renders_the_guide(web):
    response = web.get("/guide")

    html = response.text
    assert response.status_code == 200
    assert "<title>Writing guide · Filaments</title>" in html
    assert "<h2>Cleanup</h2>" in html  # rendered from Markdown
    assert 'href="/guide?edit"' in html
    assert 'aria-current="page"' in html
    assert 'href="#guide"' in html and "Skip to the guide" in html
    assert "no-cache" in response["Cache-Control"] or "max-age=0" in response["Cache-Control"]


def test_guide_markdown_is_safe(web):
    guide = services.get_guide()
    services.save_guide(
        "<script>alert(1)</script>\n", expected_version=services.guide_version(guide)
    )

    assert "<script>alert(1)</script>" not in web.get("/guide").text


def test_edit_form_holds_text_and_version(web):
    guide = services.get_guide()

    html = web.get("/guide?edit").text

    assert f'name="version" value="{services.guide_version(guide)}"' in html
    assert "# Writing guide" in html
    assert 'maxlength="4000"' in html
    assert "js/guide.js" in html


def test_save_guide(web):
    version = services.guide_version(services.get_guide())

    response = web.post("/guide", {"text": "# Rules\r\n\r\nKeep my words.\r\n", "version": version})

    assert response.status_code == 303 and response["Location"] == "/guide"
    assert services.get_guide().text == "# Rules\n\nKeep my words.\n"  # CRLF stored as LF


def test_stale_save_keeps_the_text(web):
    version = services.guide_version(services.get_guide())
    services.save_guide("# From Claude\n", expected_version=version)

    response = web.post("/guide", {"text": "# Mine\n", "version": version})

    html = response.text
    assert response.status_code == 409
    assert "The guide was changed elsewhere. Copy your text, then press Cancel to see it." in html
    assert "# Mine" in html and 'aria-invalid="true"' in html
    assert "data-guide-form data-unsaved" in html  # leaving still asks (js/guide.js)
    assert services.get_guide().text == "# From Claude\n"


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("a" * 4001, "The guide is too long (4,000 characters max)"),
        ("  ", "The guide can&#x27;t be empty"),
    ],
)
def test_invalid_guide_refused(web, text, message):
    before = services.get_guide().text
    version = services.guide_version(services.get_guide())

    response = web.post("/guide", {"text": text, "version": version})

    assert response.status_code == 422
    assert message in response.text
    assert services.get_guide().text == before


def test_signed_out_save_keeps_the_text():
    before = services.get_guide().text

    response = Client().post("/guide", {"text": "# My long rule\r\n", "version": "v"})

    assert response.status_code == 401
    html = response.text
    assert "You&#x27;re signed out, so this wasn&#x27;t saved." in html
    assert "# My long rule" in html and "data-unsaved" in html
    assert services.get_guide().text == before


def test_guide_page_without_error_is_not_marked_unsaved(web):
    assert "data-unsaved" not in web.get("/guide?edit").text


def test_seed_migration_has_its_own_copy():
    from importlib import import_module

    from filaments.default_guide import DEFAULT_GUIDE

    seed = import_module("filaments.migrations.0003_seed_writing_guide")
    tag_rule = import_module("filaments.migrations.0004_guide_tag_rule")
    # The seed plus later migrations give today's default; 0003 never imports it.
    assert tag_rule.with_rule(seed.DEFAULT_GUIDE) == DEFAULT_GUIDE
    assert "default_guide" not in Path(seed.__file__).read_text(encoding="utf-8").split('"""')[2]
