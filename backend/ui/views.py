import re
import uuid
from datetime import timedelta
from urllib.parse import quote, urlsplit

from django.contrib.auth import REDIRECT_FIELD_NAME
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import redirect_to_login
from django.http import HttpResponse, HttpResponseBadRequest, QueryDict
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.utils.cache import add_never_cache_headers, patch_vary_headers
from django.views import View
from pydantic import ValidationError

from filaments import services
from filaments.models import Filament
from filaments.queries import search_filaments
from schemas import MAX_GUIDE_LENGTH, GuideUpdate
from ui.editing import parse_field, parse_version, tags_text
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

    A plain 302 would make HTMX swap the login form into part of the page. A signed-out
    HTMX save or delete gets a bare 401 instead: a redirect would replace the page, and
    any unsaved text in the editor with it (the editor script says "Signed out").
    """

    def handle_no_permission(self):
        request = self.request
        if request.user.is_authenticated or not request.headers.get("HX-Request"):
            return super().handle_no_permission()
        if request.method != "GET":
            return HttpResponse(status=401)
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


def _is_partial(request) -> bool:
    """An HTMX request for part of the page (a history restore wants the whole page)."""
    return bool(request.headers.get("HX-Request")) and not request.headers.get(
        "HX-History-Restore-Request"
    )


def _current_url(request) -> str:
    current = urlsplit(request.headers.get("HX-Current-URL", ""))
    return current.path + (f"?{current.query}" if current.query else "")


def _pane_feed(request, pk):
    """The feed state for a request from inside the detail pane.

    Edit, Done, Delete, saves and Reload send no query of their own (so they never go
    stale after a search): they keep the feed query of the page showing that same
    filament. Anything with its own query, or from another page, uses its own.
    """
    if request.GET or not _is_partial(request):
        return parse_params(request.GET)
    current = urlsplit(request.headers.get("HX-Current-URL", ""))
    match = _OPEN_PATH.fullmatch(current.path)
    if match is None or _as_uuid(match.group(1)) != _as_uuid(pk):
        return parse_params(request.GET)
    return parse_params(QueryDict(current.query))


def _positive_int(value) -> int | None:
    try:
        number = int(value)
    except (TypeError, ValueError):
        return None
    return number if number > 0 else None


def _never_cached(response):
    # One URL gives different bodies by these headers (history restores also send
    # HX-Request and want the whole page), and every page is behind a session: never
    # cache any of it.
    patch_vary_headers(
        response, ["HX-Request", "HX-History-Restore-Request", "HX-Target", "HX-Current-URL"]
    )
    add_never_cache_headers(response)
    return response


def _find(filament_id: uuid.UUID | None) -> Filament | None:
    if filament_id is None:
        return None
    return Filament.objects.prefetch_related("tags", "dictations").filter(pk=filament_id).first()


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
        is_partial = _is_partial(request)
        to_pane = is_partial and request.headers.get("HX-Target") == "detail-pane"
        feed = _pane_feed(request, pk) if to_pane and pk is not None else parse_params(request.GET)
        filament = _find(_as_uuid(pk)) if pk is not None else None
        missing = pk is not None and filament is None
        status = 404 if missing else 200

        if to_pane:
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
                "send_title": False,  # the shell sets <title> in <head>
            }
            response = render(request, "ui/shell.html", context, status=status)
        return _never_cached(response)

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
        if pk is None and self._feed_changes(request, feed):
            # Closing to another feed (a tag tapped in a filament on a phone): the feed
            # beside the pane follows, in the same response.
            response.content += render_to_string(
                "ui/partials/feed_results_oob.html",
                {"feed": feed, **self._results(feed, None)},
                request,
            ).encode()
        # Canonical in every case, a missing filament too (the URL it was asked for).
        if filament:
            path = filament_path(filament.pk)
        elif missing:
            path = filament_path(quote(pk, safe=""))
        else:
            path = "/"
        url = feed_url(feed.q, feed.tags, path=path)
        # Reopening what's already shown (Done, Reload, the open card again) adds no entry.
        response["HX-Replace-Url" if url == _current_url(request) else "HX-Push-Url"] = url
        return response

    @staticmethod
    def _feed_changes(request, feed) -> bool:
        """Whether this request's feed query differs from the page's (canonically)."""
        current = parse_params(QueryDict(urlsplit(request.headers.get("HX-Current-URL", "")).query))
        return feed_url(feed.q, feed.tags) != feed_url(current.q, current.tags)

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
            "next_offset": end,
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
            # The document title; pane responses carry it as <title> (`send_title`).
            "page_title": (
                f"{filament.title} · Filaments"
                if filament
                else "Not found · Filaments"
                if missing
                else "Filaments"
            ),
            "send_title": True,
        }
        if filament:
            detail["read_url"] = filament_path(filament.pk)
            detail["edit_url"] = f"{filament_path(filament.pk)}/edit"
            detail["delete_url"] = f"{filament_path(filament.pk)}/delete"
            detail["body_html"] = render_markdown(filament.body)
            detail["was_edited"] = filament.updated_at - filament.created_at > _EDIT_GRACE
            detail["tags"] = _tag_links(filament, feed)
            # The user's own words, oldest first: shown read-only, never edited here.
            detail["dictations"] = list(filament.dictations.all())
        return detail


class FilamentEditView(HtmxLoginRequiredMixin, View):
    """`/filaments/<id>/edit`: GET swaps the editor into the pane; POST saves one field.

    A save swaps nothing itself (`hx-swap="none"`); its response is out-of-band pieces
    only: the status line, the field's error, the new version, the card and, for tags,
    the normalized names. See openspec web-ui "Auto-save".
    """

    def get(self, request, pk):
        feed = _pane_feed(request, pk)
        filament = _find(_as_uuid(pk))
        if not _is_partial(request):
            # Editing needs the script; without HTMX, show the filament.
            path = filament_path(filament.pk if filament else quote(pk, safe=""))
            return _never_cached(redirect(feed_url(feed.q, feed.tags, path=path)))
        context = {"feed": feed, **FeedView._detail(feed, filament, filament is None)}
        if filament:
            names = sorted(tag.name for tag in filament.tags.all())
            context["editor"] = {
                "title": filament.title,
                "tags_text": tags_text(names),
                "tags": names,
                "body": filament.body,
                "version": filament.updated_at.isoformat(),
            }
        status = 200 if filament else 404
        response = render(request, "ui/partials/detail_content.html", context, status=status)
        return _never_cached(response)

    def post(self, request, pk):
        edit = parse_field(request.POST)
        version = parse_version(request.POST.get("version"))
        if edit is None or version is None:
            return _never_cached(HttpResponseBadRequest())
        feed = _pane_feed(request, pk)
        context = {"field": edit.field, "read_url": filament_path(quote(pk, safe=""))}
        if edit.error:
            return self._respond(request, {**context, "state": "invalid", "error": edit.error}, 422)
        filament_id = _as_uuid(pk)
        try:
            if filament_id is None:
                raise Filament.DoesNotExist
            result = services.save_web_edit(filament_id, edit.changes, expected_updated_at=version)
        except Filament.DoesNotExist:
            return self._respond(request, {**context, "state": "gone"}, 404)
        except services.FilamentConflict:
            return self._respond(request, {**context, "state": "conflict"}, 409)
        except services.CloseTag as exc:
            # A spelling variant of an existing tag: refused like any invalid field.
            return self._respond(request, {**context, "state": "invalid", "error": str(exc)}, 422)
        filament = _find(filament_id)
        context.update(state="saved", card=FeedView._card(filament, feed, filament.pk))
        if result.written:
            # Only a write hands out the new version: after a no-op the editor keeps the
            # one it has, which may be older than the row (a later save then conflicts).
            context["version"] = filament.updated_at.isoformat()
        if edit.field == "tags":
            context["saved_tags"] = sorted(tag.name for tag in filament.tags.all())
        return self._respond(request, context, 200)

    @staticmethod
    def _respond(request, context, status):
        response = render(request, "ui/partials/edit_response.html", context, status=status)
        return _never_cached(response)


class FilamentDeleteView(HtmxLoginRequiredMixin, View):
    """`POST /filaments/<id>/delete`: soft-delete, close the pane, drop the card."""

    def post(self, request, pk):
        feed = _pane_feed(request, pk)
        feed_home = feed_url(feed.q, feed.tags)
        filament = _find(_as_uuid(pk))
        if not _is_partial(request):
            if filament:
                services.soft_delete_filament(filament)
            response = redirect(feed_home)
            response.status_code = 303  # see other: the feed, by GET
            return _never_cached(response)
        if filament is None:
            context = {"feed": feed, **FeedView._detail(feed, None, True)}
            response = render(request, "ui/partials/detail_content.html", context, status=404)
            return _never_cached(response)

        # Was its card among the loaded ones? Then the scroll sentinel's offset moves back
        # by one, or the next page would skip a filament. (model_copy doesn't validate,
        # so the limit can exceed the API's 100.)
        loaded_until = _positive_int(request.POST.get("next_offset"))
        was_loaded = False
        if loaded_until and feed.params is not None:
            page, _ = search_filaments(
                feed.params.model_copy(update={"offset": 0, "limit": loaded_until})
            )
            was_loaded = filament.pk in {item.pk for item in page}

        services.soft_delete_filament(filament)
        context = {"feed": feed, **FeedView._detail(feed, None, False), "deleted": filament}
        if feed.params is not None:
            _, total = search_filaments(feed.params.model_copy(update={"offset": 0, "limit": 1}))
            context["total"] = total
            if total == 0:
                # The feed's empty or no-results state replaces the (now empty) list.
                context.update(FeedView._results(FeedView(), feed, None), oob_results=True)
            elif was_loaded:
                # A sentinel means more remained than were loaded, so one still remains.
                offset = loaded_until - 1
                context.update(
                    more_moved=True,
                    next_offset=offset,
                    next_url=feed_url(feed.q, feed.tags, offset=offset),
                )
        response = render(request, "ui/partials/delete_response.html", context)
        # Back shouldn't return to a filament that no longer exists.
        response["HX-Replace-Url"] = feed_home
        return _never_cached(response)


GUIDE_CHANGED = "The guide was changed elsewhere. Copy your text, then press Cancel to see it."
GUIDE_SIGNED_OUT = "You're signed out, so this wasn't saved. Copy your text, then sign in again."


class GuideView(HtmxLoginRequiredMixin, View):
    """`/guide`: read the writing guide, and edit it (`?edit`) with a plain form.

    A save is based on the version the form was opened with, so a change Claude made in
    the meantime is never overwritten: the form comes back (409) with the user's text and
    a message. See openspec writing-guide "The guide page in the web UI".
    """

    def handle_no_permission(self):
        # A plain form POST would be redirected to the login page and the typed text lost:
        # give the form back with the text instead (nothing is read or stored).
        request = self.request
        if request.method == "POST" and not request.user.is_authenticated:
            text = request.POST.get("text", "").replace("\r\n", "\n")
            return self._editor(
                request, text, request.POST.get("version", ""), error=GUIDE_SIGNED_OUT, status=401
            )
        return super().handle_no_permission()

    def get(self, request):
        guide = services.get_guide()
        if "edit" in request.GET:
            return self._editor(request, guide.text, services.guide_version(guide))
        context = {"guide_html": render_markdown(guide.text), "editing": False}
        return _never_cached(render(request, "ui/guide.html", context))

    def post(self, request):
        # Browsers send CRLF line breaks; store LF like the filament editor does.
        text = request.POST.get("text", "").replace("\r\n", "\n")
        version = request.POST.get("version", "")
        try:
            data = GuideUpdate(text=text, version=version)
        except ValidationError as exc:
            message = exc.errors()[0]["msg"]
            return self._editor(request, text, version, error=message, status=422)
        try:
            services.save_guide(data.text, expected_version=data.version)
        except services.GuideConflict:
            return self._editor(request, text, version, error=GUIDE_CHANGED, status=409)
        response = redirect("guide")
        response.status_code = 303  # see other: the next GET shows the saved guide
        return _never_cached(response)

    @staticmethod
    def _editor(request, text, version, *, error=None, status=200):
        context = {
            "editing": True,
            "text": text,
            "version": version,
            "error": error,
            "max_length": MAX_GUIDE_LENGTH,
        }
        return _never_cached(render(request, "ui/guide.html", context, status=status))
