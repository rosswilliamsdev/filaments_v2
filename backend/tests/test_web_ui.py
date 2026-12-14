"""The web UI shell: login required, the split-pane layout, sign-out, and its assets."""

import re
from pathlib import Path
from urllib.parse import urlsplit

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.test import Client

from tests.conftest import TEST_TOKEN

PASSWORD = "correct horse battery staple"


@pytest.fixture
def user(db):
    return get_user_model().objects.create_user("ross", password=PASSWORD)


@pytest.fixture
def signed_in(user):
    client = Client()
    client.force_login(user)
    return client


# --- Login required ------------------------------------------------------------------


def test_signed_out_visitor_is_sent_to_sign_in(anon_client, db):
    response = anon_client.get("/")

    assert response.status_code == 302
    assert response["Location"] == "/accounts/login/?next=/"


def test_sign_in_returns_to_the_shell(anon_client, user):
    response = anon_client.post(
        "/accounts/login/", {"username": "ross", "password": PASSWORD, "next": "/"}
    )

    assert response["Location"] == "/"
    assert "Select a filament to read it." in anon_client.get("/").text


def test_service_token_is_not_a_session(db):
    client = Client(headers={"Authorization": f"Bearer {TEST_TOKEN}"})

    response = client.get("/")

    assert response.status_code == 302
    assert response["Location"].startswith("/accounts/login/")


# --- The shell -----------------------------------------------------------------------


def test_shell_has_header_feed_and_detail(signed_in):
    response = signed_in.get("/")

    assert response.status_code == 200
    html = response.text
    assert ">Filaments</a>" in html
    assert 'action="/accounts/logout/"' in html and "Sign out" in html
    # Step 20: the Graph link comes first, before Upload and the writing guide.
    links = [html.index(f'href="/{page}"') for page in ("graph", "upload", "guide")]
    assert links == sorted(links)
    assert re.search(r'href="/graph" class="[^"]*min-h-11', html)  # 44px on phones
    assert 'id="feed-pane"' in html and 'type="search"' in html
    assert "Dictate one to Claude" in html
    assert 'id="detail-pane"' in html and "Select a filament to read it." in html


def test_feed_comes_before_detail_in_the_page(signed_in):
    # On a phone the panes stack in source order, so the feed must come first.
    html = signed_in.get("/").text

    assert html.index('id="feed-pane"') < html.index('id="detail-pane"')


# --- Sign out --------------------------------------------------------------------------


def test_sign_out_returns_to_login_and_ends_the_session(signed_in):
    response = signed_in.post("/accounts/logout/")

    assert response.status_code == 302
    assert response["Location"] == "/accounts/login/"
    assert signed_in.get("/").status_code == 302


def test_sign_out_by_get_is_refused(signed_in):
    response = signed_in.get("/accounts/logout/")

    assert response.status_code == 405
    assert signed_in.get("/").status_code == 200


# --- Assets ----------------------------------------------------------------------------

ASSET_URL = re.compile(r'<(?:script|link)\b[^>]*?\b(?:src|href)="([^"]+)"')


def page_assets(html: str) -> list[str]:
    return ASSET_URL.findall(html)


def assert_local_static(url: str) -> None:
    parts = urlsplit(url)
    assert not parts.scheme and not parts.netloc, f"{url} is on another origin"
    assert parts.path.startswith(settings.STATIC_URL), f"{url} is not a static file"
    path = parts.path.removeprefix(settings.STATIC_URL)
    if path == settings.TAILWIND_CLI_DIST_CSS:
        # Built by `tailwind build` (gitignored), so it may not exist in a fresh clone. The
        # image build creates it before collectstatic; the source is checked below.
        return
    assert finders.find(path), f"{url} doesn't resolve to a static file"


def test_shell_loads_css_and_htmx_from_static(signed_in):
    assets = page_assets(signed_in.get("/").text)

    assert "/static/css/tailwind.css" in assets
    assert "/static/vendor/htmx.min.js" in assets
    for url in assets:
        assert_local_static(url)


def test_login_page_loads_only_local_assets(anon_client, db):
    assets = page_assets(anon_client.get("/accounts/login/").text)

    assert "/static/css/tailwind.css" in assets
    for url in assets:
        assert_local_static(url)


def test_fonts_in_the_token_source_are_local():
    # The URLs are relative to the built CSS, which is served at css/tailwind.css.
    css = (Path(__file__).resolve().parents[1] / "ui" / "tailwind" / "source.css").read_text()
    font_urls = re.findall(r'url\("([^"]+)"\)', css)

    assert len(font_urls) == 4
    for url in font_urls:
        assert url.startswith("../fonts/"), url
        assert finders.find(url.removeprefix("../")), f"{url} doesn't resolve to a static file"


# --- Missing manifest (outside DEBUG, before collectstatic) ---------------------------


def test_login_page_works_without_a_staticfiles_manifest(anon_client, settings, tmp_path):
    # The login page is also Claude's OAuth sign-in: it must never 500 over static files.
    settings.STATIC_ROOT = tmp_path  # empty: no staticfiles.json
    settings.STORAGES = {
        **settings.STORAGES,
        "staticfiles": {"BACKEND": "ui.storage.StaticStorage"},
    }

    response = anon_client.get("/accounts/login/")

    assert response.status_code == 200
    assert "/static/css/tailwind.css" in page_assets(response.text)
