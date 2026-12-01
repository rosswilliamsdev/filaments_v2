// The web UI editor's client side (roadmap step 15; openspec web-ui "Auto-save" and
// "Failed saves are retried and never lost silently"). HTMX sends each field's save and
// the server answers with out-of-band pieces; this script adds only what HTMX can't:
//
//  - "Saving…" and the failure states in #save-status
//  - retries after a network error, a 5xx, a 401 or a 403: 5 attempts in all (gaps of
//    2, 4, 8 and 16 s), then "Not saved" with a Retry button. 400/404/409/422 are final:
//    the server's message stays and nothing is retried.
//  - the CSRF token from the cookie on every request: signing in again (in another tab,
//    after the session ended) rotates it, and the token in the page would be refused.
//  - before the pane is replaced (a card, Close, Back, Done, Reload, Delete): send pending
//    edits first, and ask if a save has failed. HTMX fires htmx:confirm again when a
//    queued request is sent, so a save that fails while a navigation waits is caught too.
//  - before leaving the page: the browser's "leave site?" prompt while anything is unsaved
//  - Back/Forward can't be cancelled: unsaved fields that aren't already in flight are
//    sent with keepalive fetches, one after another, each with the version the previous
//    one returned. A save racing one still in flight may get a 409; that's the limit.
//
// No framework. State lives on each field (`el._autosave`). Fields are `[data-autosave]`.
(function () {
  "use strict";

  var RETRY_DELAYS = [2000, 4000, 8000, 16000]; // between attempts: 5 in all
  var FINAL = { 400: true, 404: true, 409: true, 422: true };
  var LEAVE_QUESTION = "Your last edits aren't saved. Leave anyway?";
  var confirmedLeaves = new WeakSet(); // triggering events the user already said "leave" to

  function fields() {
    return Array.prototype.slice.call(document.querySelectorAll("[data-autosave]"));
  }

  function isField(el) {
    return !!(el && el.hasAttribute && el.hasAttribute("data-autosave"));
  }

  // saved: the last value the server holds; sent: the last value sent (or in flight);
  // failed: the last attempt couldn't reach the server (retrying or given up);
  // refused: the server answered and won't take it (validation, conflict, deleted).
  function state(el) {
    if (!el._autosave) {
      el._autosave = { saved: el.value, sent: el.value, failures: 0, failed: false, refused: false, inFlight: false, timer: null };
    }
    return el._autosave;
  }

  function unsaved(el) {
    return el.value !== state(el).saved;
  }

  function unsent(el) {
    return el.value !== state(el).sent;
  }

  function stuck(el) {
    var s = state(el);
    return unsaved(el) && (s.failed || s.refused);
  }

  function setStatus(text, isError, withRetry) {
    var box = document.getElementById("save-status");
    if (!box) return;
    box.textContent = "";
    var span = document.createElement("span");
    span.textContent = text;
    if (isError) span.className = "status-error";
    box.appendChild(span);
    if (withRetry) {
      var button = document.createElement("button");
      button.type = "button";
      button.className = "btn btn-ghost ml-2 h-8 px-2 text-xs";
      button.textContent = "Retry";
      button.addEventListener("click", retryAll);
      box.appendChild(button);
    }
  }

  function retry(el) {
    var s = state(el);
    clearTimeout(s.timer);
    s.timer = null;
    if (document.body.contains(el)) htmx.trigger(el, "filaments:retry");
  }

  function retryAll() {
    fields().forEach(function (el) {
      var s = state(el);
      if (s.failed) {
        s.failures = 0;
        retry(el);
      }
    });
  }

  function failureMessage(code, givenUp) {
    if (code === 401 || code === 403) {
      return givenUp ? "Not saved: signed out. Sign in again in another tab, then Retry." : "Signed out. Sign in again in another tab; retrying…";
    }
    return givenUp ? "Not saved." : "Not saved, retrying…";
  }

  // Remember each field's starting value as soon as it's on the page.
  htmx.onLoad(function (root) {
    if (isField(root)) state(root);
    if (root.querySelectorAll) root.querySelectorAll("[data-autosave]").forEach(state);
  });

  document.addEventListener("htmx:beforeRequest", function (evt) {
    var el = evt.detail.elt;
    if (!isField(el)) return;
    var s = state(el);
    clearTimeout(s.timer);
    s.timer = null;
    s.sent = el.value; // the value this request carries (collected in the same tick)
    s.inFlight = true;
    setStatus("Saving…");
  });

  document.addEventListener("htmx:afterRequest", function (evt) {
    var el = evt.detail.elt;
    if (!isField(el)) return;
    var s = state(el);
    s.inFlight = false;
    var code = evt.detail.xhr ? evt.detail.xhr.status : 0;
    if (code >= 200 && code < 300) {
      s.saved = s.sent;
      s.failures = 0;
      s.failed = false;
      s.refused = false;
      el.removeAttribute("aria-invalid");
      // The server said "Saved" for this field; don't hide another field's failure.
      var other = fields().filter(function (f) { return f !== el && state(f).failed && unsaved(f); })[0];
      if (other) {
        var givenUp = state(other).failures >= 5;
        setStatus(failureMessage(state(other).lastCode, givenUp), true, givenUp);
      }
      return;
    }
    if (FINAL[code]) {
      s.failed = false;
      s.refused = true;
      s.failures = 0;
      if (code === 422) el.setAttribute("aria-invalid", "true");
      if (code === 400) setStatus("Not saved.", true);
      return; // the server's message (out of band) explains it
    }
    // Network error, timeout, 5xx or signed out: keep the text and try again.
    s.failed = true;
    s.failures += 1;
    s.lastCode = code;
    if (s.failures < 5) {
      setStatus(failureMessage(code, false), true);
      s.timer = setTimeout(function () { retry(el); }, RETRY_DELAYS[s.failures - 1]);
    } else {
      setStatus(failureMessage(code, true), true, true);
    }
  });

  // Before anything replaces the pane: send pending edits, then ask if a save failed.
  document.addEventListener("htmx:confirm", function (evt) {
    var target = evt.detail.target;
    if (!target || target.id !== "detail-pane") return;
    var list = fields();
    if (!list.length) return;
    var trigger = evt.detail.triggeringEvent;
    if (trigger && confirmedLeaves.has(trigger)) return;
    list.forEach(function (el) {
      if (unsent(el)) retry(el); // joins the shared queue ahead of this request
    });
    if (list.some(stuck)) {
      if (window.confirm(LEAVE_QUESTION)) {
        if (trigger) confirmedLeaves.add(trigger);
      } else {
        evt.preventDefault();
      }
    }
  });

  window.addEventListener("beforeunload", function (evt) {
    if (fields().some(unsaved)) {
      evt.preventDefault();
      evt.returnValue = ""; // older browsers need this to show the prompt
    }
  });

  // The cookie holds the current token (rotated by every sign-in); the page's copy in
  // <body hx-headers> is only the fallback.
  function csrfToken() {
    var match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    if (match) return decodeURIComponent(match[1]);
    try {
      return JSON.parse(document.body.getAttribute("hx-headers") || "{}")["X-CSRFToken"] || "";
    } catch (e) {
      return "";
    }
  }

  document.addEventListener("htmx:configRequest", function (evt) {
    var token = csrfToken();
    if (token) evt.detail.headers["X-CSRFToken"] = token;
  });

  // Back/Forward: HTMX reloads the page and can't be stopped. Send what isn't saved and
  // isn't already on its way, one field at a time so each carries the newest version.
  window.addEventListener("popstate", function () {
    var versionInput = document.getElementById("edit-version");
    if (!versionInput) return;
    var pending = fields().filter(function (el) {
      var s = state(el);
      return unsaved(el) && !s.refused && !(s.inFlight && s.sent === el.value);
    }).map(function (el) {
      return { url: el.getAttribute("hx-post"), name: el.name, value: el.value };
    });
    var version = versionInput.value;
    var token = csrfToken();
    pending.reduce(function (previous, field) {
      return previous.then(function () {
        var body = new FormData();
        body.append(field.name, field.value);
        body.append("version", version);
        return fetch(field.url, {
          method: "POST",
          body: body,
          keepalive: true,
          credentials: "same-origin",
          headers: { "X-CSRFToken": token, "HX-Request": "true" },
        }).then(function (response) {
          return response.text();
        }).then(function (html) {
          var found = html.match(/id="edit-version" name="version" value="([^"]+)"/);
          if (found) version = found[1];
        });
      }).catch(function () {});
    }, Promise.resolve());
  });
})();
