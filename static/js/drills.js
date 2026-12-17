/* ==========================================================================
   ONETOUCH drills.js: drill library and drill details.
   - Favourite hearts toggle in place (falls back to a normal form post)
   - Tabs on the drill details page
   ========================================================================== */
(function () {
  "use strict";

  // ---- favourites -----------------------------------------------------------
  document.addEventListener("submit", function (event) {
    var form = event.target;
    if (!form.matches || !form.matches("form[data-favourite-form]")) return;
    event.preventDefault();

    var button = form.querySelector("button[type='submit']");
    if (button) button.disabled = true;

    fetch(form.action, {
      method: "POST",
      body: new FormData(form),
      credentials: "same-origin",
      headers: { "X-Requested-With": "XMLHttpRequest", "Accept": "application/json" }
    }).then(function (response) {
      if (!response.ok) throw new Error("Request failed");
      return response.json();
    }).then(function (data) {
      if (!button) return;
      var on = !!data.favourited;
      button.disabled = false;
      button.classList.toggle("is-fav", on);
      button.setAttribute("aria-pressed", String(on));

      var label = button.getAttribute(on ? "data-label-on" : "data-label-off");
      if (label) button.setAttribute("aria-label", label);

      var text = button.querySelector("[data-fav-label]");
      if (text) text.textContent = text.getAttribute(on ? "data-text-on" : "data-text-off");
    }).catch(function () {
      form.submit(); // let the server handle it the normal way
    });
  });

  // ---- tabs -------------------------------------------------------------------
  document.querySelectorAll("[data-tabs]").forEach(function (box) {
    var tabs = Array.prototype.slice.call(box.querySelectorAll("[role='tab']"));
    var panels = tabs.map(function (tab) { return document.getElementById(tab.getAttribute("aria-controls")); });
    box.classList.add("js-tabs"); // without JS every panel simply stays visible

    function select(index, focus) {
      tabs.forEach(function (tab, i) {
        var on = i === index;
        tab.classList.toggle("is-active", on);
        tab.setAttribute("aria-selected", String(on));
        tab.tabIndex = on ? 0 : -1;
        if (panels[i]) panels[i].hidden = !on;
      });
      if (focus) tabs[index].focus();
    }

    tabs.forEach(function (tab, i) {
      tab.addEventListener("click", function () { select(i, false); });
      tab.addEventListener("keydown", function (event) {
        var next = null;
        if (event.key === "ArrowRight") next = (i + 1) % tabs.length;
        else if (event.key === "ArrowLeft") next = (i - 1 + tabs.length) % tabs.length;
        else if (event.key === "Home") next = 0;
        else if (event.key === "End") next = tabs.length - 1;
        if (next !== null) { event.preventDefault(); select(next, true); }
      });
    });

    select(0, false);
  });
})();
