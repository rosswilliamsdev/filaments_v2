"""Editing and deleting in the web UI detail pane (roadmap step 15).

The server side of every path in openspec web-ui "Auto-save", "Refused edits stay on
screen", "Edits made elsewhere are not overwritten" and "Delete a filament". The editor
script's retries and leave guard are checked by hand (docs/roadmap.md).
"""

import re

import pytest
from django.contrib.auth import get_user_model
from django.test import Client
from ui.editing import parse_field, split_tags

from filaments import services
from filaments.models import Filament
from tests.test_web_detail import ORIGIN, make, path

pytestmark = pytest.mark.django_db

HX = {"HX-Request": "true"}


@pytest.fixture
def web():
    client = Client()
    client.force_login(get_user_model().objects.create_user("ross", password="pw"))
    return client


def on_page(url: str) -> dict:
    """Headers of an HTMX request from the page at `url`."""
    return {**HX, "HX-Current-URL": ORIGIN + url}


def pane(filament, query="") -> dict:
    return {**on_page(path(filament) + query), "HX-Target": "detail-pane"}


def save(web, filament, field, value, version=None, query=""):
    version = version or Filament.objects.get(pk=filament.pk).updated_at.isoformat()
    return web.post(
        f"{path(filament)}/edit",
        {field: value, "version": version},
        headers=on_page(path(filament) + query),
    )


def fresh(filament) -> Filament:
    return Filament.all_objects.get(pk=filament.pk)


def oob(html: str, element_id: str) -> str:
    """The content of an out-of-band element: to the last close tag on its line, or (for a
    multi-line one) in the rest of the response."""
    opening = rf'<(\w+) id="{element_id}" hx-swap-oob="[^"]+"[^>]*>'
    match = re.search(opening + r"(.*)</\1>", html) or re.search(opening + r"(.*)</\1>", html, re.S)
    assert match, f"no out-of-band #{element_id}"
    return match.group(2)


# --- Field parsing --------------------------------------------------------------------


def test_split_tags_on_commas_and_newlines():
    assert split_tags(" printing, shelf brackets ,\n,music ") == [
        "printing",
        "shelf brackets",
        "music",
    ]
    assert split_tags("") == []


@pytest.mark.parametrize(
    ("post", "error"),
    [
        ({"title": "   "}, "Title can't be empty"),
        ({"title": "x" * 201}, "Title is too long (200 characters max)"),
        ({"body": " \n "}, "Body can't be empty"),
        ({"tags": ",".join(f"t{i}" for i in range(9))}, "Tag limit is 8; got 9"),
    ],
)
def test_refused_fields_get_plain_messages(post, error):
    assert parse_field(post).error == error


def test_only_one_field_per_save():
    assert parse_field({"title": "a", "body": "b"}) is None
    assert parse_field({"version": "x"}) is None


def test_body_newlines_are_normalized():
    assert parse_field({"body": "a\r\nb"}).changes == {"body": "a\nb"}


# --- Opening the editor -------------------------------------------------------------------


def test_read_view_has_edit_and_delete(web):
    shelf = make("Shelf brackets")

    html = web.get(path(shelf), headers=pane(shelf)).text

    assert f'hx-get="{path(shelf)}/edit"' in html
    assert f'hx-post="{path(shelf)}/delete"' in html
    assert "Delete this filament?" in html and "popover" in html


def test_editor_shows_raw_fields_and_keeps_the_url(web):
    shelf = make("Shelf brackets", "# Plan\n\n**2 kilos**", tags=["printing", "diy"])

    response = web.get(f"{path(shelf)}/edit", headers=pane(shelf, "?q=shelf"))

    html = response.text
    assert response.status_code == 200
    assert 'id="edit-title"' in html and 'value="Shelf brackets"' in html
    assert 'value="diy, printing"' in html
    assert "# Plan\n\n**2 kilos**</textarea>" in html
    assert f'value="{shelf.updated_at.isoformat()}"' in html
    assert "HX-Push-Url" not in response and "HX-Replace-Url" not in response
    assert html.count("data-autosave") == 3


def test_editor_for_a_deleted_filament_is_not_found(web):
    shelf = make()
    services.soft_delete_filament(shelf)

    response = web.get(f"{path(shelf)}/edit", headers=pane(shelf))

    assert response.status_code == 404
    assert "exist or was deleted" in response.text


def test_editor_without_htmx_redirects_to_the_filament(web):
    shelf = make()

    response = web.get(f"{path(shelf)}/edit?q=shelf")

    assert response.status_code == 302
    assert response["Location"] == f"{path(shelf)}?q=shelf"


# --- Saving ---------------------------------------------------------------------------


def test_title_save_updates_the_filament_and_the_card(web):
    shelf = make("Shelf brackets")

    response = save(web, shelf, "title", "Shelf brackets v2", query="?q=shelf")

    assert response.status_code == 200
    assert fresh(shelf).title == "Shelf brackets v2"
    html = response.text
    assert oob(html, "save-status") == '<span class="status-saved">Saved</span>'
    assert f'value="{fresh(shelf).updated_at.isoformat()}"' in html  # new version
    card = re.search(rf'<li id="card-{shelf.pk}" hx-swap-oob="true">.*?</li>', html, re.S).group(0)
    assert "Shelf brackets v2" in card and 'aria-current="true"' in card
    assert f'href="{path(shelf)}?q=shelf"' in card  # built with the page's feed query


def test_save_changes_only_its_field(web):
    shelf = make("Shelf brackets", "Body", tags=["printing"])

    save(web, shelf, "body", "New body")

    shelf = fresh(shelf)
    assert (shelf.title, shelf.body) == ("Shelf brackets", "New body")
    assert [t.name for t in shelf.tags.all()] == ["printing"]


def test_tags_are_normalized_and_shown(web):
    shelf = make()

    response = save(web, shelf, "tags", "Printing, shelf brackets, printing")

    assert sorted(t.name for t in fresh(shelf).tags.all()) == ["printing", "shelf-brackets"]
    saved = oob(response.text, "tags-saved")
    assert '<span class="tag">printing</span><span class="tag">shelf-brackets</span>' in saved


def test_empty_tags_field_clears_the_tags(web):
    shelf = make(tags=["printing"])

    response = save(web, shelf, "tags", "  ")

    assert response.status_code == 200
    assert fresh(shelf).tags.count() == 0
    assert "No tags" in oob(response.text, "tags-saved")


def test_unchanged_value_writes_nothing(web):
    shelf = make("Shelf brackets")
    before = fresh(shelf).updated_at

    response = save(web, shelf, "title", "Shelf brackets")

    assert response.status_code == 200
    assert fresh(shelf).updated_at == before


def test_successive_saves_with_returned_versions_succeed(web):
    shelf = make()
    version = None
    for field, value in (("title", "One"), ("body", "Two"), ("tags", "three")):
        response = save(web, shelf, field, value, version=version)
        assert response.status_code == 200
        version = re.search(r'id="edit-version" name="version" value="([^"]+)"', response.text)[1]

    shelf = fresh(shelf)
    assert (shelf.title, shelf.body, shelf.tags.get().name) == ("One", "Two", "three")


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("title", "", "Title can&#x27;t be empty"),
        ("body", "   ", "Body can&#x27;t be empty"),
        ("tags", "a,b,c,d,e,f,g,h,i", "Tag limit is 8; got 9"),
    ],
)
def test_refused_save_changes_nothing_and_says_why(web, field, value, message):
    shelf = make("Shelf brackets", "Body", tags=["printing"])
    before = fresh(shelf).updated_at

    response = save(web, shelf, field, value)

    assert response.status_code == 422
    assert fresh(shelf).updated_at == before
    assert oob(response.text, f"error-{field}") == message
    assert "Not saved" in oob(response.text, "save-status")
    assert f'id="edit-{field}"' not in response.text  # the field itself is never replaced


def test_successful_save_clears_the_field_error(web):
    shelf = make()

    response = save(web, shelf, "title", "Fixed")

    assert oob(response.text, "error-title") == ""


def test_edit_made_elsewhere_is_a_conflict(web):
    shelf = make("Shelf brackets", "Old body")
    opened_version = fresh(shelf).updated_at.isoformat()
    services.update_filament(fresh(shelf), {"body": "Claude's addition"})

    response = save(web, shelf, "title", "Mine", version=opened_version)

    assert response.status_code == 409
    shelf = fresh(shelf)
    assert (shelf.title, shelf.body) == ("Shelf brackets", "Claude's addition")
    status = oob(response.text, "save-status")
    assert "Changed elsewhere" in status and f'hx-get="{path(shelf)}"' in status


def test_save_after_delete_elsewhere_says_so(web):
    shelf = make()
    services.soft_delete_filament(shelf)

    response = save(web, shelf, "title", "Mine", version=shelf.updated_at.isoformat())

    assert response.status_code == 404
    assert "deleted elsewhere" in oob(response.text, "save-status")
    assert fresh(shelf).title == "Note"


@pytest.mark.parametrize(
    "data",
    [
        {"title": "x"},
        {"title": "x", "version": "yesterday"},
        {"version": "2026-11-10T15:00:00+00:00"},
    ],
)
def test_save_without_a_valid_version_or_field_is_a_bad_request(web, data):
    shelf = make()

    response = web.post(f"{path(shelf)}/edit", data, headers=on_page(path(shelf)))

    assert response.status_code == 400
    assert fresh(shelf).title == "Note"


def test_signed_out_save_is_401_not_a_redirect(db):
    shelf = make()

    response = Client().post(
        f"{path(shelf)}/edit",
        {"title": "x", "version": shelf.updated_at.isoformat()},
        headers=on_page(path(shelf)),
    )

    assert response.status_code == 401
    assert "HX-Redirect" not in response
    assert fresh(shelf).title == "Note"


def test_signed_out_htmx_get_still_redirects_to_login(db):
    shelf = make()

    response = Client().get(f"{path(shelf)}/edit", headers=pane(shelf))

    assert response.status_code == 204 and "/accounts/login/" in response["HX-Redirect"]


def test_save_needs_csrf(db):
    shelf = make()
    client = Client(enforce_csrf_checks=True)
    client.force_login(get_user_model().objects.create_user("ross", password="pw"))

    response = client.post(
        f"{path(shelf)}/edit",
        {"title": "x", "version": shelf.updated_at.isoformat()},
        headers=on_page(path(shelf)),
    )

    assert response.status_code == 403
    assert fresh(shelf).title == "Note"


def test_responses_are_never_cached(web):
    shelf = make()

    for response in (
        web.get(f"{path(shelf)}/edit", headers=pane(shelf)),
        save(web, shelf, "title", "x"),
        web.post(f"{path(shelf)}/delete", headers=pane(shelf)),
    ):
        assert "no-store" in response["Cache-Control"]


# --- Delete ---------------------------------------------------------------------------


def test_delete_closes_the_pane_and_drops_the_card(web):
    make("Other shelf", minutes=1)
    shelf = make("Shelf brackets")

    response = web.post(f"{path(shelf)}/delete", headers=pane(shelf, "?q=shelf"))

    assert response.status_code == 200
    assert fresh(shelf).deleted_at is not None
    html = response.text
    assert 'id="home-graph"' in html  # the tag graph replaces the placeholder (step 21)
    assert f'<li id="card-{shelf.pk}" hx-swap-oob="delete">' in html
    assert oob(html, "feed-count") == "1 match"
    assert oob(html, "feed-notice") == "Deleted “Shelf brackets”."
    assert response["HX-Replace-Url"] == "/?q=shelf"
    assert "HX-Push-Url" not in response


def test_deleting_the_last_match_shows_no_results(web):
    shelf = make("Shelf brackets")

    response = web.post(f"{path(shelf)}/delete", headers=pane(shelf, "?q=shelf"))

    assert "No filaments match." in oob(response.text, "feed-results")


def test_deleting_the_last_filament_shows_the_empty_feed(web):
    shelf = make("Shelf brackets")

    response = web.post(f"{path(shelf)}/delete", headers=pane(shelf))

    assert "No filaments yet." in oob(response.text, "feed-results")
    assert response["HX-Replace-Url"] == "/"


def test_delete_of_an_already_deleted_filament_is_not_found(web):
    shelf = make()
    services.soft_delete_filament(shelf)

    response = web.post(f"{path(shelf)}/delete", headers=pane(shelf))

    assert response.status_code == 404
    assert "exist or was deleted" in response.text


def test_delete_without_htmx_redirects_to_the_feed(web):
    shelf = make()

    response = web.post(f"{path(shelf)}/delete?q=shelf")

    assert response.status_code == 303 and response["Location"] == "/?q=shelf"
    assert fresh(shelf).deleted_at is not None


def test_delete_by_get_is_not_allowed(web):
    shelf = make()

    assert web.get(f"{path(shelf)}/delete").status_code == 405
    assert fresh(shelf).deleted_at is None


def test_signed_out_delete_is_401(db):
    shelf = make()

    response = Client().post(f"{path(shelf)}/delete", headers=pane(shelf))

    assert response.status_code == 401
    assert fresh(shelf).deleted_at is None


def test_new_search_clears_the_delete_notice(web):
    make("Shelf brackets")

    html = web.get("/?q=shelf", headers=on_page("/")).text

    assert '<span id="feed-notice" hx-swap-oob="innerHTML"></span>' in html


# --- Pane controls keep the page's feed query --------------------------------------------


def test_done_keeps_the_feed_query_and_replaces_the_url(web):
    shelf = make("Shelf brackets")

    response = web.get(path(shelf), headers=pane(shelf, "?q=shelf&tag=diy"))

    assert response["HX-Replace-Url"] == f"{path(shelf)}?q=shelf&tag=diy"
    assert "HX-Push-Url" not in response


def test_opening_another_filament_still_pushes(web):
    shelf = make("Shelf brackets")
    other = make("Other")

    response = web.get(f"{path(other)}?q=shelf", headers=pane(shelf, "?q=shelf"))

    assert response["HX-Push-Url"] == f"{path(other)}?q=shelf"


def test_pane_request_from_another_filament_page_uses_its_own_query(web):
    shelf = make("Shelf brackets")
    other = make("Other")

    response = web.get(path(other), headers=pane(shelf, "?q=shelf"))

    assert response["HX-Push-Url"] == path(other)


# --- Assets ---------------------------------------------------------------------------


def test_pages_load_the_editor_script(web):
    html = web.get("/").text

    assert '<script src="/static/js/editor.js" defer></script>' in html
    assert html.index("vendor/htmx.min.js") < html.index("js/editor.js")


def test_htmx_swaps_conflict_and_validation_responses(web):
    html = web.get("/").text

    assert '{"code": "409", "swap": true, "error": false}' in html
    assert '{"code": "422", "swap": true, "error": false}' in html


def test_unchanged_save_from_a_stale_editor_keeps_the_stale_version(web):
    # Review finding: an unchanged value must not hand a stale editor the newest version,
    # or its next save would overwrite Claude's edit without a conflict.
    shelf = make("Shelf brackets", "Old body")
    opened = fresh(shelf).updated_at.isoformat()
    services.update_filament(fresh(shelf), {"body": "Claude's addition"})

    response = save(web, shelf, "title", "Shelf brackets", version=opened)

    assert response.status_code == 200
    assert 'id="edit-version"' not in response.text
    follow_up = save(web, shelf, "body", "My body", version=opened)
    assert follow_up.status_code == 409
    assert fresh(shelf).body == "Claude's addition"


def test_delete_of_a_loaded_card_moves_the_scroll_sentinel_back(web):
    # Review finding: with page 1 loaded (offset 20 next), deleting one of its cards must
    # make the next page start at 19, or a filament is skipped.
    notes = [make(f"Note {i}", minutes=i) for i in range(25)]
    newest_first = list(reversed(notes))
    target = newest_first[3]

    response = web.post(f"{path(target)}/delete", {"next_offset": "20"}, headers=pane(target))

    more = re.search(r'<li id="feed-more"[^>]*hx-swap-oob="true"[^>]*>', response.text)
    assert more and 'hx-get="/?offset=19"' in more.group(0)
    assert 'id="feed-next-offset" name="next_offset" value="19"' in response.text
    assert oob(response.text, "feed-count") == "24 filaments"


def test_delete_beyond_the_loaded_cards_leaves_the_sentinel(web):
    notes = [make(f"Note {i}", minutes=i) for i in range(25)]
    oldest = notes[0]  # position 24: not loaded yet

    response = web.post(f"{path(oldest)}/delete", {"next_offset": "20"}, headers=pane(oldest))

    assert 'id="feed-more"' not in response.text


def test_delete_with_one_left_to_load_keeps_the_sentinel(web):
    notes = [make(f"Note {i}", minutes=i) for i in range(21)]

    response = web.post(f"{path(notes[-1])}/delete", {"next_offset": "20"}, headers=pane(notes[-1]))

    assert 'hx-get="/?offset=19"' in response.text  # the one left is now at 19


def test_sentinel_carries_its_offset_and_delete_sends_it(web):
    for i in range(21):
        make(f"Note {i}", minutes=i)
    shelf = make("Shelf", minutes=30)

    feed = web.get("/").text
    pane_html = web.get(path(shelf), headers=pane(shelf)).text

    assert 'id="feed-next-offset" name="next_offset" value="20"' in feed
    assert 'hx-include="#feed-next-offset"' in pane_html


def test_editor_keeps_a_leading_newline_in_the_body(web):
    shelf = make(body="\n- item")

    html = web.get(f"{path(shelf)}/edit", headers=pane(shelf)).text

    assert '[field-sizing:content]">\n\n- item</textarea>' in html


def test_api_update_does_not_put_back_a_concurrent_web_edit():
    shelf = make("Shelf", "Body")
    api_copy = Filament.objects.get(pk=shelf.pk)  # read by the API before the web save
    services.save_web_edit(
        shelf.pk, {"body": "Web body"}, expected_updated_at=fresh(shelf).updated_at
    )

    services.update_filament(api_copy, {"title": "Claude's title"})

    assert (fresh(shelf).title, fresh(shelf).body) == ("Claude's title", "Web body")
