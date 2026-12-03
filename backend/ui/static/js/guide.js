// The /guide editor: ask before leaving with unsaved changes (openspec writing-guide).
// Saving is a plain form POST; this only guards against losing typed text.
(function () {
  "use strict";
  var form = document.querySelector("[data-guide-form]");
  if (!form) return;
  var field = form.querySelector("textarea");
  var saved = field.defaultValue;
  // A refused save (stale, invalid, signed out) comes back with the user's text in the
  // field: nothing in it is stored yet, so leaving must still ask.
  var unsaved = form.hasAttribute("data-unsaved");
  var submitting = false;

  form.addEventListener("submit", function () {
    submitting = true;
  });
  window.addEventListener("beforeunload", function (evt) {
    if (submitting || (!unsaved && field.value === saved)) return;
    evt.preventDefault();
    evt.returnValue = "";
  });
})();
