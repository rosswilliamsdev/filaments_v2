// The detail pane's layout and focus (roadmap step 16; openspec web-ui "Reading a filament
// on a phone" and "Focus follows the open filament"). Everything else is HTMX and CSS; the
// page works without this file, just without these touches:
//
//  - Below 768px an open filament covers the feed (CSS). While it does, the feed is made
//    `inert`: no keyboard focus, no screen-reader cursor, no clicks behind the filament.
//  - After the pane changes in place (never on a full page load), focus moves with it:
//    the filament's title, the title field in the editor, or back to the card that was
//    open (else the search box) when the pane closes.
//  - The delete dialog (a native popover) focuses its Cancel button when it opens;
//    closing it returns focus to the Delete button natively.
//
// No framework.
(function () {
  "use strict";

  // Exactly the complement of Tailwind's `md` (min-width: 48rem), fractional widths included.
  var narrow = window.matchMedia("not all and (min-width: 48rem)");
  var lastOpen = null; // id of the filament the pane last showed
  // htmx:afterSettle fires once per settled element (the pane and every out-of-band
  // card or notice) with the same request; act once per request.
  var handled = new WeakSet();

  function openMarker() {
    return document.querySelector("#detail-pane [data-pane-open]");
  }

  function syncInert() {
    var feed = document.getElementById("feed-pane");
    if (feed) feed.inert = narrow.matches && !!openMarker();
  }

  function focusAfterSwap() {
    var marker = openMarker();
    if (marker) {
      lastOpen = marker.getAttribute("data-pane-open");
      var target =
        document.getElementById("edit-title") ||
        document.getElementById("detail-title") ||
        document.getElementById("detail-missing");
      if (target) target.focus({ preventScroll: true });
      return;
    }
    // Closed: back to the card that was open, if it's still in the feed.
    var card = lastOpen && document.querySelector("#card-" + CSS.escape(lastOpen) + " h2 a");
    lastOpen = null;
    var fallback = document.getElementById("feed-search");
    (card || fallback) && (card || fallback).focus();
  }

  document.addEventListener("htmx:afterSettle", function (evt) {
    var request = evt.detail.xhr;
    if (request) {
      if (handled.has(request)) return;
      handled.add(request);
    }
    syncInert();
    if (evt.detail.target && evt.detail.target.id === "detail-pane") focusAfterSwap();
  });

  // Back/Forward reloads the whole page through HTMX.
  document.addEventListener("htmx:historyRestore", function () {
    var marker = openMarker();
    lastOpen = marker ? marker.getAttribute("data-pane-open") : null;
    syncInert();
  });

  narrow.addEventListener("change", syncInert);

  // The delete dialog: focus Cancel when it opens.
  document.addEventListener(
    "toggle",
    function (evt) {
      if (evt.target.id === "delete-confirm" && evt.newState === "open") {
        var cancel = evt.target.querySelector("[popovertargetaction='hide']");
        if (cancel) cancel.focus();
      }
    },
    true // toggle doesn't bubble
  );

  function start() {
    var marker = openMarker();
    lastOpen = marker ? marker.getAttribute("data-pane-open") : null;
    syncInert();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start);
  } else {
    start();
  }
})();
