import re
import uuid
from datetime import timedelta
from urllib.parse import quote, urlsplit

from django.contrib.auth import REDIRECT_FIELD_NAME
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import redirect_to_login
from django.http import HttpResponse
from django.shortcuts import render
from django.utils.cache import add_never_cache_headers, patch_vary_headers
from django.views import View

from filaments.models import Filament
from filaments.queries import search_filaments
from ui.feed import PAGE_SIZE, excerpt, feed_url, filament_path, parse_params
from ui.markdown import render as render_markdown

# `id`s of the elements whose requests come from typing in or submitting the search box.
SEARCH_TRIGGERS = {"feed-search", "feed-search-form"}

# The page path of an open filament, as found in HX-Current-URL.
_OPEN_PATH = re.compile(r"/filaments/([0-9a-fA-F-]{32,36})")

# Saving sets both timestamps a moment apart; only a later change counts as an update.
_EDIT_GRACE = timedelta(minutes=1)


class HtmxLoginRequiredMixin(LoginRequiredMixin):
    """Login required; a signed-out HTMX request reloads the whole page at the login form.

    A plain 302 would make HTMX swap the login form into part of the page.
    """

    def handle_no_permission(self):
        request = self.request
        if request.user.is_authenticated or not request.headers.get("HX-Request"):
            return super().handle_no_permission()
        current = urlsplit(request.headers.get("HX-Current-URL", ""))
        back_to = current.path + (f"?{current.query}" if current.query else "") or "/"
        login = redirect_to_login(back_to, self.get_login_url(), REDIRECT_FIELD_NAME)
        response = HttpResponse(status=204)
        response["HX-Redirect"] = login["Location"]
        return response


def _as_uuid(value: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(value)
    except (TypeError, ValueError):
        return None


def _current_open_id(request) -> uuid.UUID | None:
    """The filament open on the page that sent this HTMX request, if any."""
    path = urlsplit(request.headers.get("HX-Current-URL", "")).path
    match = _OPEN_PATH.fullmatch(path)
    return _as_uuid(match.group(1)) if match else None


def _find(filament_id: uuid.UUID | None) -> Filament | None:
    if filament_id is None:
        return None
    return Filament.objects.prefetch_related("tags").filter(pk=filament_id).first()


def _tag_links(filament, feed) -> list[dict]:
    """A filament's tags, each linking to the feed with that tag added to the filters."""
    return [
        {"name": tag.name, "url": feed_url(feed.q, feed.tags, add_tag=tag.name)}
        for tag in sorted(filament.tags.all(), key=lambda t: t.name)
    ]


class FeedView(HtmxLoginRequiredMixin, View):
    """`/` and `/filaments/<id>`: the path says which filament is open, the query what the
    feed shows. A normal load or HTMX history restore gets the whole page; an HTMX request
    gets only the part it targets:

    - `HX-Target: detail-pane` (a card, close or back link): the detail pane
    - otherwise at offset 0 (a new search or filter): the feed's results list
    - otherwise at offset > 0 (infinite scroll): the next cards and sentinel
    """

    def get(self, request, pk=None):
        feed = parse_params(request.GET)
        is_partial = bool(request.headers.get("HX-Request")) and not request.headers.get(
            "HX-History-Restore-Request"
        )
        filament = _find(_as_uuid(pk)) if pk is not None else None
        missing = pk is not None and filament is None
        status = 404 if missing else 200

        if is_partial and request.headers.get("HX-Target") == "detail-pane":
            response = self._detail_response(request, feed, pk, filament, status)
        elif is_partial:
            open_id = filament.pk if filament else _current_open_id(request)
            response = self._feed_response(request, feed, open_id)
        else:
            open_id = filament.pk if filament else None
            context = {
                "feed": feed,
                **self._results(feed, open_id),
                **self._detail(feed, filament, missing),
            }
            response = render(request, "ui/shell.html", context, status=status)

        # One URL gives different bodies by these headers (history restores also send
        # HX-Request and want the whole page), and every page is behind a session: never
        # cache any of it.
        patch_vary_headers(
            response, ["HX-Request", "HX-History-Restore-Request", "HX-Target", "HX-Current-URL"]
        )
        add_never_cache_headers(response)
        return response

    # --- Responses -----------------------------------------------------------------------

    def _feed_response(self, request, feed, open_id):
        context = {"feed": feed, **self._results(feed, open_id)}
        if feed.offset:
            return render(request, "ui/partials/feed_page.html", context)
        context["oob"] = True  # also refresh the form's hidden tag inputs
        # A tag link or "Clear search" changes the search too: reset the box. Not while
        # typing in it, or a slow response would overwrite newer keystrokes.
        context["oob_search"] = request.headers.get("HX-Trigger") not in SEARCH_TRIGGERS
        # With a filament open, its close and tag links must follow the new feed query.
        if open_filament := _find(open_id):
            context["oob_detail"] = self._detail(feed, open_filament, False)
        response = render(request, "ui/partials/feed_results.html", context)
        if feed.error is None:
            # The canonical URL (`/`, not `/?q=`; tags sorted), keeping an open filament.
            path = filament_path(open_id) if open_id else "/"
            response["HX-Push-Url"] = feed_url(feed.q, feed.tags, path=path)
        return response

    def _detail_response(self, request, feed, pk, filament, status):
        missing = pk is not None and filament is None
        context = {"feed": feed, **self._detail(feed, filament, missing)}
        # Move the card highlight: the newly open card on, the previously open one off.
        previous_id = _current_open_id(request)
        oob_cards = []
        if filament:
            oob_cards.append(self._card(filament, feed, filament.pk))
        if previous_id and (not filament or previous_id != filament.pk):
            if previous := _find(previous_id):
                oob_cards.append(self._card(previous, feed, None))
        context["oob_cards"] = oob_cards
        response = render(request, "ui/partials/detail_content.html", context, status=status)
        # Canonical in every case, a missing filament too (the URL it was asked for).
        if filament:
            path = filament_path(filament.pk)
        elif missing:
            path = filament_path(quote(pk, safe=""))
        else:
            path = "/"
        response["HX-Push-Url"] = feed_url(feed.q, feed.tags, path=path)
        return response

    # --- Context -------------------------------------------------------------------------

    def _results(self, feed, open_id) -> dict:
        if feed.params is None:
            return {"cards": [], "total": 0, "next_url": None, **self._filters(feed)}
        page, total = search_filaments(feed.params)
        end = feed.offset + PAGE_SIZE
        return {
            "cards": [self._card(filament, feed, open_id) for filament in page],
            "total": total,
            "next_url": feed_url(feed.q, feed.tags, offset=end) if end < total else None,
            **self._filters(feed),
        }

    @staticmethod
    def _card(filament, feed, open_id) -> dict:
        return {
            "filament": filament,
            "url": feed_url(feed.q, feed.tags, path=filament_path(filament.pk)),
            "selected": filament.pk == open_id,
            "excerpt": excerpt(filament.body),
            "tags": _tag_links(filament, feed),
        }

    @staticmethod
    def _filters(feed) -> dict:
        return {
            "chips": [
                {"name": name, "url": feed_url(feed.q, feed.tags, remove_tag=name)}
                for name in feed.tags
            ],
            "clear_url": feed_url(),
        }

    @staticmethod
    def _detail(feed, filament, missing) -> dict:
        detail = {
            "missing": missing,
            "filament": filament,
            "close_url": feed_url(feed.q, feed.tags),
        }
        if filament:
            detail["body_html"] = render_markdown(filament.body)
            detail["was_edited"] = filament.updated_at - filament.created_at > _EDIT_GRACE
            detail["tags"] = _tag_links(filament, feed)
        return detail
