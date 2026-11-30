from urllib.parse import urlsplit

from django.contrib.auth import REDIRECT_FIELD_NAME
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import redirect_to_login
from django.http import HttpResponse
from django.shortcuts import render
from django.utils.cache import patch_vary_headers
from django.views import View

from filaments.queries import search_filaments
from ui.feed import PAGE_SIZE, excerpt, feed_url, parse_params

# `id`s of the elements whose requests come from typing in or submitting the search box.
SEARCH_TRIGGERS = {"feed-search", "feed-search-form"}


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


class FeedView(HtmxLoginRequiredMixin, View):
    """`/`: the split-pane shell with the feed, or just the part an HTMX request needs.

    - normal load, or HTMX history restore: the whole page
    - HTMX request at offset 0 (a new search or filter): the results list
    - HTMX request at offset > 0 (infinite scroll): the next cards and sentinel
    """

    def get(self, request):
        feed = parse_params(request.GET)
        context = {"feed": feed, **self._results(feed)}

        is_htmx = bool(request.headers.get("HX-Request"))
        is_partial = is_htmx and not request.headers.get("HX-History-Restore-Request")
        if not is_partial:
            template = "ui/shell.html"
        elif feed.offset:
            template = "ui/partials/feed_page.html"
        else:
            template = "ui/partials/feed_results.html"
            context["oob"] = True  # also refresh the form's hidden tag inputs
            # A tag link or "Clear search" changes the search too: reset the box. Not while
            # typing in it, or a slow response would overwrite newer keystrokes.
            context["oob_search"] = request.headers.get("HX-Trigger") not in SEARCH_TRIGGERS

        response = render(request, template, context)
        if template == "ui/partials/feed_results.html" and feed.error is None:
            # Push the canonical URL (`/` rather than `/?q=`, tags sorted), whatever sent it.
            response["HX-Push-Url"] = feed_url(feed.q, feed.tags)
        # History restores also send HX-Request, and they want the whole page.
        patch_vary_headers(response, ["HX-Request", "HX-History-Restore-Request"])
        return response

    def _results(self, feed) -> dict:
        if feed.params is None:
            return {"cards": [], "total": 0, "next_url": None, **self._filters(feed)}
        page, total = search_filaments(feed.params)
        cards = [
            {
                "filament": filament,
                "excerpt": excerpt(filament.body),
                "tags": [
                    {"name": tag.name, "url": feed_url(feed.q, feed.tags, add_tag=tag.name)}
                    for tag in sorted(filament.tags.all(), key=lambda t: t.name)
                ],
            }
            for filament in page
        ]
        end = feed.offset + PAGE_SIZE
        return {
            "cards": cards,
            "total": total,
            "next_url": feed_url(feed.q, feed.tags, offset=end) if end < total else None,
            **self._filters(feed),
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
