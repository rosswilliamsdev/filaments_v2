"""The web UI detail pane at `/filaments/<id>`: open, URL state, highlight, not found."""

import datetime as dt
import re
import uuid

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from filaments import services
from filaments.models import Filament
from schemas import FilamentCreate

pytestmark = pytest.mark.django_db

HX = {"HX-Request": "true"}
DETAIL = {**HX, "HX-Target": "detail-pane"}
BASE = dt.datetime(2026, 11, 10, 15, 0, tzinfo=dt.UTC)  # 09:00 in Chicago (CST)
ORIGIN = "https://myfilaments.dev"


@pytest.fixture
def web():
    client = Client()
    client.force_login(get_user_model().objects.create_user("ross", password="pw"))
    return client


def make(title="Note", body="Some text", tags=(), minutes=0, edited_after=None) -> Filament:
    filament = services.create_filament(
        FilamentCreate(title=title, body=body, tags=list(tags)), source=Filament.Source.CLAUDE
    )
    created = BASE + dt.timedelta(minutes=minutes)
    updated = created + (edited_after or dt.timedelta(seconds=1))
    Filament.objects.filter(pk=filament.pk).update(created_at=created, updated_at=updated)
    return Filament.objects.get(pk=filament.pk)


def path(filament) -> str:
    return f"/filaments/{filament.pk}"


def current(url: str) -> dict:
    return {"HX-Current-URL": ORIGIN + url}


def selected_ids(html: str) -> list[str]:
    return re.findall(
        r'<li id="card-([0-9a-f-]+)"[^>]*>\s*<article[^>]*>\s*<h2[^>]*>\s*'
        r'<a [^>]*aria-current="true"',
        html,
    )


# --- Response kinds (task 2.1) -----------------------------------------------------------


def test_full_page_shows_the_filament_and_the_feed(web):
    other = make("Other", minutes=1)
    shelf = make("Shelf brackets", "# Plan\n\n**2 kilos**", minutes=0)

    response = web.get(path(shelf))

    assert response.status_code == 200
    html = response.text
    assert "<html" in html and 'id="feed-pane"' in html
    assert '<h1 id="detail-title" tabindex="-1" class="font-serif text-3xl' in html
    assert ">Shelf brackets</h1>" in html
    assert "<strong>2 kilos</strong>" in html
    assert f'id="card-{other.pk}"' in html  # the feed is there too
    assert "HX-History-Restore-Request" in response["Vary"]


def test_htmx_detail_request_gets_only_the_pane(web):
    shelf = make("Shelf brackets")

    response = web.get(path(shelf), headers=DETAIL)

    html = response.text
    assert "<html" not in html and 'id="feed-pane"' not in html and 'id="detail-pane"' not in html
    assert ">Shelf brackets</h1>" in html
    assert response["HX-Push-Url"] == path(shelf)
    assert "HX-Request" in response["Vary"] and "HX-History-Restore-Request" in response["Vary"]


def test_htmx_feed_request_on_a_detail_url_gets_the_feed(web):
    shelf = make("Shelf brackets")

    html = web.get(path(shelf) + "?q=shelf", headers=HX).text

    assert ">Shelf brackets</a>" in html and "<h1" not in html


def test_history_restore_of_a_detail_url_is_the_whole_page(web):
    shelf = make("Shelf brackets")

    html = web.get(path(shelf), headers={**DETAIL, "HX-History-Restore-Request": "true"}).text

    assert "<html" in html and ">Shelf brackets</h1>" in html


def test_signed_out_requests_go_to_login(db):
    shelf_path = f"/filaments/{uuid.uuid4()}"

    normal = Client().get(shelf_path + "?q=x")
    assert normal.status_code == 302
    assert normal["Location"] == f"/accounts/login/?next={shelf_path}%3Fq%3Dx"

    htmx = Client().get(shelf_path, headers={**DETAIL, **current("/?q=x")})
    assert htmx.status_code == 204
    assert htmx["HX-Redirect"] == "/accounts/login/?next=/%3Fq%3Dx"


# --- The open filament in the URL (task 2.2) ---------------------------------------------


def test_detail_push_url_keeps_the_feed_query(web):
    shelf = make("Shelf brackets", tags=["printing"])

    response = web.get(path(shelf) + "?tag=printing&q=shelf", headers=DETAIL)

    assert response["HX-Push-Url"] == path(shelf) + "?q=shelf&tag=printing"


def test_feed_requests_keep_the_open_filament_in_the_url(web):
    shelf = make("Shelf brackets", tags=["printing"])
    open_page = current(path(shelf) + "?q=shelf")

    search = web.get("/?q=budget", headers={**HX, **open_page})
    tag = web.get("/?q=shelf&tag=printing", headers={**HX, **open_page})
    chip = web.get("/?q=shelf", headers={**HX, **current(path(shelf) + "?q=shelf&tag=printing")})

    assert search["HX-Push-Url"] == path(shelf) + "?q=budget"
    assert tag["HX-Push-Url"] == path(shelf) + "?q=shelf&tag=printing"
    assert chip["HX-Push-Url"] == path(shelf) + "?q=shelf"


@pytest.mark.parametrize(
    "current_url", [None, "/?q=x", "/filaments/not-a-uuid", "/elsewhere/filaments/" + "a" * 32]
)
def test_feed_requests_without_an_open_filament_push_the_feed_url(web, current_url):
    headers = {**HX, **(current(current_url) if current_url else {})}

    assert web.get("/?q=budget", headers=headers)["HX-Push-Url"] == "/?q=budget"


def test_paging_with_a_filament_open_pushes_nothing(web):
    for i in range(25):
        make(f"Note {i}", minutes=i)
    shelf = Filament.objects.first()

    response = web.get("/?offset=20", headers={**HX, **current(path(shelf))})

    assert "HX-Push-Url" not in response


def test_close_link_returns_to_the_feed(web):
    shelf = make("Shelf brackets", tags=["printing"])

    html = web.get(path(shelf) + "?q=shelf&tag=printing").text
    response = web.get("/?q=shelf&tag=printing", headers={**DETAIL, **current(path(shelf))})

    assert (
        'href="/?q=shelf&amp;tag=printing" hx-get="/?q=shelf&amp;tag=printing" '
        'hx-target="#detail-pane"' in html
    )
    assert "Back to feed" in html and "Close" in html
    assert 'id="home-graph"' in response.text  # the tag graph (step 21)
    assert response["HX-Push-Url"] == "/?q=shelf&tag=printing"


# --- Not found (task 2.3) ----------------------------------------------------------------


def missing_paths(db):
    gone = make("Gone")
    services.soft_delete_filament(gone)
    return [f"/filaments/{uuid.uuid4()}", "/filaments/not-a-uuid", path(gone)]


def test_not_found_full_page(web):
    make("Kept")

    for url in missing_paths(None):
        response = web.get(url)

        assert response.status_code == 404, url
        assert "exist or was deleted" in response.text
        assert ">Kept</a>" in response.text  # the feed still works


def test_not_found_htmx(web):
    for url in missing_paths(None):
        response = web.get(url, headers=DETAIL)

        assert response.status_code == 404, url
        assert "exist or was deleted" in response.text
        assert "<html" not in response.text


def test_htmx_swaps_404_responses(web):
    html = web.get("/").text

    assert '{"code": "404", "swap": true, "error": false}' in html


# --- Cards (task 3.1) --------------------------------------------------------------------


def test_card_is_one_link_to_its_filament_with_the_feed_query(web):
    shelf = make("Shelf brackets", tags=["printing"])

    html = web.get("/?q=shelf&tag=printing").text

    url = path(shelf) + "?q=shelf&amp;tag=printing"
    assert f'<a href="{url}" hx-get="{url}" hx-target="#detail-pane" hx-push-url="true"' in html
    assert "after:absolute after:inset-0" in html


def test_only_the_open_card_is_highlighted(web):
    shelf = make("Shelf brackets", minutes=1)
    make("Album cover", minutes=2)

    assert selected_ids(web.get("/").text) == []
    assert selected_ids(web.get(path(shelf)).text) == [str(shelf.pk)]
    feed = web.get("/?q=shelf", headers={**HX, **current(path(shelf))}).text
    assert selected_ids(feed) == [str(shelf.pk)]


# --- Detail content (task 3.2) -----------------------------------------------------------


def test_dates_in_the_home_timezone(web, settings):
    settings.TIME_ZONE = "America/Chicago"
    fresh = make("Fresh")
    edited = make("Edited", edited_after=dt.timedelta(days=2))

    fresh_html = web.get(path(fresh), headers=DETAIL).text
    edited_html = web.get(path(edited), headers=DETAIL).text

    assert "Nov 10, 2026, 9:00 AM" in fresh_html and "Updated" not in fresh_html
    assert "Nov 10, 2026, 9:00 AM" in edited_html and "Nov 12, 2026, 9:00 AM" in edited_html
    assert 'datetime="2026-11-12T09:00:00-06:00"' in edited_html


def test_detail_tags_filter_the_feed(web):
    shelf = make("Shelf brackets", tags=["printing", "shopping"])

    html = web.get(path(shelf) + "?q=shelf", headers=DETAIL).text

    assert (
        '<a href="/?q=shelf&amp;tag=printing" hx-get="/?q=shelf&amp;tag=printing" '
        'hx-target="#feed-results"' in html
    )


def test_detail_body_is_safe(web):
    shelf = make("Shelf", "<script>alert(1)</script> [x](javascript:alert(1))")

    html = web.get(path(shelf), headers=DETAIL).text

    assert "<script>alert" not in html and "&lt;script&gt;" in html
    assert 'href="javascript:' not in html


def test_opening_moves_the_highlight(web):
    shelf = make("Shelf brackets", minutes=1)
    album = make("Album cover", minutes=2)

    html = web.get(path(album), headers={**DETAIL, **current(path(shelf))}).text

    cards = re.findall(r'<li id="card-([0-9a-f-]+)" hx-swap-oob="true">', html)
    assert cards == [str(album.pk), str(shelf.pk)]
    assert selected_ids(html) == [str(album.pk)]


def test_reopening_the_same_card_swaps_it_once(web):
    shelf = make("Shelf brackets")

    html = web.get(path(shelf), headers={**DETAIL, **current(path(shelf))}).text

    assert re.findall(r'<li id="card-([0-9a-f-]+)" hx-swap-oob="true">', html) == [str(shelf.pk)]


def test_closing_unhighlights_the_card(web):
    shelf = make("Shelf brackets")

    html = web.get("/", headers={**DETAIL, **current(path(shelf))}).text

    assert re.findall(r'<li id="card-([0-9a-f-]+)" hx-swap-oob="true">', html) == [str(shelf.pk)]
    assert selected_ids(html) == []


def test_phone_overlay_and_placeholder(web):
    shelf = make("Shelf brackets")

    empty = web.get("/").text
    open_ = web.get(path(shelf)).text

    # The empty pane (the tag graph since step 21) is hidden below md.
    assert '<div id="home-graph" class="hidden min-h-full flex-col justify-center' in empty
    assert "fixed inset-x-0 top-14 bottom-0 z-20" in open_ and "Back to feed" in open_


# --- Code-review fixes -------------------------------------------------------------------


def test_search_with_a_filament_open_refreshes_its_links(web):
    shelf = make("Shelf brackets", tags=["printing"])

    html = web.get("/?q=budget", headers={**HX, **current(path(shelf) + "?q=shelf")}).text

    assert re.search(r'<div id="detail-nav"[^>]*hx-swap-oob="true"', html)
    assert 'hx-get="/?q=budget" hx-target="#detail-pane"' in html
    assert 'id="detail-tags"' in html and 'href="/?q=budget&amp;tag=printing"' in html


def test_search_without_a_filament_open_has_no_pane_links(web):
    make("Shelf brackets")

    assert 'id="detail-nav"' not in web.get("/?q=budget", headers=HX).text


def test_every_feed_and_pane_request_shares_one_queue(web):
    shelf = make("Shelf brackets", tags=["printing"])

    html = web.get(path(shelf) + "?tag=printing").text

    syncs = re.findall(r'hx-sync="([^"]+)"', html)
    assert syncs and set(syncs) <= {
        "#feed-search-form:queue all",
        "this:queue all",
        "closest form:queue all",
    }
    card_link = re.search(r'<a href="/filaments/[^"]+"[^>]*hx-target="#detail-pane"[^>]*>', html)
    assert 'hx-sync="#feed-search-form:queue all"' in card_link.group(0)


def test_responses_are_never_cached_and_vary_on_target(web):
    shelf = make("Shelf brackets")

    for response in (web.get("/"), web.get(path(shelf), headers=DETAIL), web.get("/", headers=HX)):
        assert "no-store" in response["Cache-Control"] and "private" in response["Cache-Control"]
        assert "HX-Target" in response["Vary"] and "HX-Current-URL" in response["Vary"]


def test_missing_filament_pushes_its_canonical_url(web):
    missing = uuid.uuid4()

    response = web.get(f"/filaments/{missing}?tag=b&tag=a", headers=DETAIL)

    assert response.status_code == 404
    assert response["HX-Push-Url"] == f"/filaments/{missing}?tag=a&tag=b"


def test_pane_tags_close_and_filter_on_a_phone(web):
    # Step 14 showed labels on a phone; step 16 makes them close the filament and filter.
    shelf = make("Shelf brackets", tags=["printing"])

    html = web.get(path(shelf), headers=DETAIL).text

    phone = re.search(
        r'<a [^>]*class="tag tag-hit hover:bg-brand-200 md:hidden">printing</a>', html
    )
    assert phone and 'hx-target="#detail-pane"' in phone.group(0)
    assert 'href="/?tag=printing"' in phone.group(0)
    assert 'class="tag tag-hit hidden hover:bg-brand-200 md:inline-flex">printing</a>' in html
