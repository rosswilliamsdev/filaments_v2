"""The web UI feed at `/`: listing, search, tag filters, paging, URL state, edge states."""

import datetime as dt
import re

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from filaments import services
from filaments.models import Filament
from schemas import FilamentCreate

pytestmark = pytest.mark.django_db

HX = {"HX-Request": "true"}
BASE = dt.datetime(2026, 11, 10, 15, 0, tzinfo=dt.UTC)  # 09:00 in Chicago (CST)


@pytest.fixture
def web():
    client = Client()
    client.force_login(get_user_model().objects.create_user("ross", password="pw"))
    return client


def make(title="Note", body="Some text", tags=(), minutes=0) -> Filament:
    filament = services.create_filament(
        FilamentCreate(title=title, body=body, tags=list(tags)), source=Filament.Source.CLAUDE
    )
    Filament.objects.filter(pk=filament.pk).update(created_at=BASE + dt.timedelta(minutes=minutes))
    return filament


def card_titles(html: str) -> list[str]:
    return re.findall(r"<h2[^>]*>\s*<a [^>]*>([^<]+)</a>", html)


def get(client, query="", htmx=False, **headers):
    url = "/" + (f"?{query}" if query else "")
    return client.get(url, headers={**(HX if htmx else {}), **headers})


# --- Response kinds (task 2.1) -----------------------------------------------------------


def test_normal_load_is_the_whole_page(web):
    response = get(web)

    assert response.status_code == 200
    assert "<html" in response.text and 'id="feed-pane"' in response.text
    assert "HX-Request" in response["Vary"]


def test_htmx_search_gets_only_the_results(web):
    make("Shelf brackets")

    response = get(web, "q=shelf", htmx=True)

    assert "<html" not in response.text and 'id="feed-pane"' not in response.text
    assert card_titles(response.text) == ["Shelf brackets"]
    assert 'hx-swap-oob="true"' in response.text  # the form's hidden tag inputs
    assert "HX-Request" in response["Vary"]


def test_every_response_varies_on_history_restore(web):
    for response in (get(web), get(web, "q=x", htmx=True), get(web, "offset=20", htmx=True)):
        assert "HX-History-Restore-Request" in response["Vary"]


def test_results_push_the_canonical_url(web):
    assert get(web, "q=&tag=music&tag=art", htmx=True)["HX-Push-Url"] == "/?tag=art&tag=music"
    assert get(web, "q=", htmx=True)["HX-Push-Url"] == "/"


def test_error_results_push_the_url_as_sent(web):
    assert "HX-Push-Url" not in get(web, "offset=-5", htmx=True)


def test_link_click_resets_the_search_box(web):
    # A tag link or "Clear search" has no id, so HX-Trigger is absent.
    html = get(web, "tag=music", htmx=True).text

    assert re.search(r'<input id="feed-search"[^>]*value=""[^>]*hx-swap-oob="true"', html)


@pytest.mark.parametrize("trigger", ["feed-search", "feed-search-form"])
def test_typing_does_not_replace_the_search_box(web, trigger):
    html = get(web, "q=alb", htmx=True, **{"HX-Trigger": trigger}).text

    assert 'id="feed-search"' not in html


def test_feed_links_share_the_search_sync_queue(web):
    make("Album", tags=["music"])

    html = get(web, "tag=music").text

    links = re.findall(r"<a [^>]*hx-target=\"#feed-results\"[^>]*>", html)
    assert links and all('hx-sync="#feed-search-form:queue all"' in link for link in links)


def test_htmx_history_cache_is_off(web):
    assert '"historyCacheSize": 0' in get(web).text


def test_htmx_next_page_gets_only_cards(web):
    for i in range(25):
        make(f"Note {i}", minutes=i)

    response = get(web, "offset=20", htmx=True)

    assert "<ol" not in response.text and 'role="status"' not in response.text
    assert len(card_titles(response.text)) == 5
    assert "HX-Request" in response["Vary"]


def test_history_restore_gets_the_whole_page(web):
    response = get(web, "q=x", htmx=True, **{"HX-History-Restore-Request": "true"})

    assert "<html" in response.text


def test_signed_out_htmx_request_reloads_at_login(db):
    response = Client().get(
        "/?q=album",
        headers={**HX, "HX-Current-URL": "https://myfilaments.dev/?q=album&tag=music"},
    )

    assert response.status_code == 204
    assert response["HX-Redirect"] == "/accounts/login/?next=/%3Fq%3Dalbum%26tag%3Dmusic"


def test_signed_out_normal_request_still_redirects(db):
    response = Client().get("/?q=album")

    assert response.status_code == 302
    assert response["Location"] == "/accounts/login/?next=/%3Fq%3Dalbum"


# --- Cards (task 2.2) --------------------------------------------------------------------


def test_card_shows_title_excerpt_date_and_tags(web, settings):
    settings.TIME_ZONE = "America/Chicago"
    make("Shelf brackets", "# Plan\n\n**2 kilos** of PLA", ["printing", "shopping"])

    html = get(web).text

    assert "Shelf brackets" in html
    assert "Plan 2 kilos of PLA" in html
    assert 'datetime="2026-11-10T09:00:00-06:00"' in html and "Nov 10, 2026" in html
    assert 'href="/?tag=printing"' in html and 'href="/?tag=shopping"' in html


def test_tag_link_keeps_the_search_and_adds_to_filters(web):
    make("Shelf brackets", tags=["printing", "shopping"])

    html = get(web, "q=shelf&tag=printing").text

    assert 'href="/?q=shelf&amp;tag=printing&amp;tag=shopping"' in html


# --- Search and filters (task 2.3) -------------------------------------------------------


def test_newest_first_without_a_search(web):
    make("Old", minutes=0)
    make("New", minutes=10)
    make("Middle", minutes=5)

    assert card_titles(get(web).text) == ["New", "Middle", "Old"]


def test_search_matches_title_body_and_tag_names_ranked(web):
    make("Body only", "notes about brackets", minutes=3)
    make("Brackets in title", "nothing else", minutes=1)
    make("Tag only", "unrelated", ["brackets"], minutes=2)
    make("No match", "something", minutes=4)

    titles = card_titles(get(web, "q=brackets", htmx=True).text)

    assert set(titles) == {"Body only", "Brackets in title", "Tag only"}
    assert titles.index("Brackets in title") < titles.index("Body only")


def test_one_tag(web):
    make("A", tags=["music"])
    make("B", tags=["art"])

    assert card_titles(get(web, "tag=music").text) == ["A"]


def test_two_tags_must_both_match(web):
    make("Both", tags=["music", "art"], minutes=1)
    make("Music only", tags=["music"], minutes=2)

    assert card_titles(get(web, "tag=music&tag=art").text) == ["Both"]


def test_search_and_tag_combine(web):
    make("Album cover", tags=["music"], minutes=1)
    make("Album budget", tags=["money"], minutes=2)
    make("Playlist", tags=["music"], minutes=3)

    assert card_titles(get(web, "q=album&tag=music").text) == ["Album cover"]


def test_soft_deleted_filaments_are_hidden(web):
    make("Kept")
    services.soft_delete_filament(make("Gone"))

    assert card_titles(get(web).text) == ["Kept"]


def test_refresh_restores_the_search_box_and_chip(web):
    make("Album cover", tags=["music"])

    html = get(web, "q=album&tag=music").text

    assert re.search(r'<input id="feed-search"[^>]*value="album"', html)
    assert 'aria-label="Remove tag filter music"' in html
    assert 'href="/?q=album"' in html  # removing the chip keeps the search
    assert '<input type="hidden" name="tag" value="music">' in html
    assert card_titles(html) == ["Album cover"]


def test_url_tag_is_normalized(web):
    make("List", tags=["shopping-list"])

    html = get(web, "tag=Shopping%20List").text

    assert card_titles(html) == ["List"]
    assert "Remove tag filter shopping-list" in html


# --- Paging (task 2.4) -------------------------------------------------------------------


def test_paging_through_45(web):
    for i in range(45):
        make(f"Note {i:02}", minutes=i)

    first = get(web).text
    assert len(card_titles(first)) == 20
    assert card_titles(first)[0] == "Note 44"
    assert 'hx-get="/?offset=20"' in first and "45 filaments" in first

    second = get(web, "offset=20", htmx=True).text
    assert card_titles(second)[0] == "Note 24" and len(card_titles(second)) == 20
    assert 'hx-get="/?offset=40"' in second

    last = get(web, "offset=40", htmx=True).text
    assert card_titles(last) == [f"Note {i:02}" for i in range(4, -1, -1)]
    assert 'hx-get="/?offset' not in last and 'hx-trigger="intersect once"' not in last


def test_paging_a_search_keeps_filters_and_order(web):
    for i in range(30):
        make(f"Album {i:02}", tags=["music"], minutes=i)
    make("Other", tags=["music"], minutes=99)

    first = get(web, "q=album&tag=music").text
    assert 'hx-get="/?q=album&amp;tag=music&amp;offset=20"' in first
    first_titles = card_titles(first)

    rest = card_titles(get(web, "q=album&tag=music&offset=20", htmx=True).text)
    assert len(first_titles) == 20 and len(rest) == 10
    assert not set(first_titles) & set(rest)
    assert "Other" not in first_titles + rest


# --- Edge states (task 2.5) --------------------------------------------------------------


def test_empty_store_prompts_to_dictate(web):
    html = get(web).text

    assert "Dictate one to Claude" in html
    assert "No filaments match" not in html


def test_no_match_offers_to_clear(web):
    make("Something")

    html = get(web, "q=zebra", htmx=True).text

    assert "No filaments match" in html
    assert 'href="/"' in html and "Clear search" in html
    assert "Dictate one to Claude" not in html


def test_past_the_last_page_is_not_the_empty_store(web):
    for i in range(5):
        make(f"Note {i}", minutes=i)

    html = get(web, "offset=40").text

    assert "No more filaments" in html
    assert "Dictate one to Claude" not in html


def test_unusable_input_keeps_the_valid_tag_filters(web):
    html = get(web, "q=album&tag=music&tag=" + "a" * 60, htmx=True).text

    assert "longer than 50 characters" in html
    assert 'aria-label="Remove tag filter music"' in html
    assert '<input type="hidden" name="tag" value="music">' in html


@pytest.mark.parametrize(
    ("query", "message"),
    [("tag=" + "a" * 60, "longer than 50 characters"), ("offset=-5", "use that page")],
)
def test_unusable_input_gives_a_message(web, query, message):
    for htmx in (False, True):
        response = get(web, query, htmx=htmx)

        assert response.status_code == 200
        assert message in response.text
        assert card_titles(response.text) == []
