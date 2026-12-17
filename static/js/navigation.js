/* ==========================================================================
   ONETOUCH navigation.js: sidebar drawer on tablets and phones.
   On wide screens the sidebar is always visible and this file does nothing.
   ========================================================================== */
(function () {
  "use strict";

  var sidebar = document.querySelector("[data-sidebar]");
  var openBtn = document.querySelector("[data-nav-open]");
  var closeBtn = document.querySelector("[data-nav-close]");
  var backdrop = document.querySelector("[data-nav-backdrop]");
  if (!sidebar || !openBtn) return;

  var wide = window.matchMedia("(min-width: 961px)");

  function setOpen(open) {
    sidebar.classList.toggle("is-open", open);
    document.body.classList.toggle("nav-open", open);
    openBtn.setAttribute("aria-expanded", String(open));
    if (backdrop) backdrop.hidden = !open;
    if (open) {
      var first = sidebar.querySelector("a, button");
      if (first) first.focus();
    }
  }

  openBtn.addEventListener("click", function () { setOpen(true); });
  if (closeBtn) closeBtn.addEventListener("click", function () { setOpen(false); openBtn.focus(); });
  if (backdrop) backdrop.addEventListener("click", function () { setOpen(false); });

  sidebar.addEventListener("click", function (event) {
    if (event.target.closest("a")) setOpen(false);
  });

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && sidebar.classList.contains("is-open")) {
      setOpen(false);
      openBtn.focus();
    }
  });

  // If the window grows past the drawer breakpoint, reset the drawer state.
  var onChange = function () { if (wide.matches) setOpen(false); };
  if (wide.addEventListener) wide.addEventListener("change", onChange);
  else if (wide.addListener) wide.addListener(onChange);
})();
