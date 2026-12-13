/* ==========================================================================
   ONETOUCH main.js: common interactions used across pages.
   - Show / hide password
   - Mobile menu toggle on the public navbar
   - Dismissible messages
   - Prevent double form submits
   (Sidebar navigation arrives in navigation.js in Batch 2.)
   ========================================================================== */

(function () {
  "use strict";

  // ---- Show / hide password -------------------------------------------------
  document.querySelectorAll("[data-toggle-password]").forEach(function (button) {
    button.addEventListener("click", function () {
      var input = button.closest(".input-wrap").querySelector("input");
      if (!input) return;
      var reveal = input.type === "password";
      input.type = reveal ? "text" : "password";
      button.setAttribute("aria-pressed", String(reveal));
      button.setAttribute("aria-label", reveal ? "Hide password" : "Show password");
    });
  });

  // ---- Mobile menu (landing page) ------------------------------------------
  var navToggle = document.querySelector("[data-nav-toggle]");
  var menu = document.getElementById("site-menu");
  if (navToggle && menu) {
    var setOpen = function (open) {
      menu.classList.toggle("is-open", open);
      navToggle.setAttribute("aria-expanded", String(open));
      navToggle.setAttribute("aria-label", open ? "Close menu" : "Open menu");
    };
    navToggle.addEventListener("click", function () {
      setOpen(navToggle.getAttribute("aria-expanded") !== "true");
    });
    // Close after choosing a link, or when Escape is pressed.
    menu.addEventListener("click", function (event) {
      if (event.target.closest("a")) setOpen(false);
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape") setOpen(false);
    });
  }

  // ---- Dismissible messages -------------------------------------------------
  document.querySelectorAll("[data-dismissible]").forEach(function (alert) {
    setTimeout(function () {
      alert.style.transition = "opacity 0.4s ease";
      alert.style.opacity = "0";
      setTimeout(function () { alert.remove(); }, 400);
    }, 6000);
  });

  // ---- Prevent double submits ----------------------------------------------
  document.querySelectorAll("form[data-prevent-double-submit]").forEach(function (form) {
    form.addEventListener("submit", function () {
      var submit = form.querySelector('button[type="submit"]');
      if (submit) {
        // Disable on the next tick so the form still submits normally.
        setTimeout(function () { submit.disabled = true; }, 0);
      }
    });
  });

  // A page restored from the back/forward cache should have a usable button again.
  window.addEventListener("pageshow", function (event) {
    if (event.persisted) {
      document.querySelectorAll("form[data-prevent-double-submit] button[type='submit']").forEach(function (b) {
        b.disabled = false;
      });
    }
  });
})();
