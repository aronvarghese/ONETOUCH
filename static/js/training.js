/* ==========================================================================
   ONETOUCH training.js: Session Builder.
   - Pick drills (search + category filter), add the same drill more than once
   - Reorder (drag, or the arrow buttons) and remove
   - Workload presets + custom sliders, with a live duration estimate
   - Autosaves drafts; "Save" stores the session for good
   The server re-checks everything (limits, ownership, workload), so this file
   is a convenience layer, not the source of truth.
   Also: data-confirm on any form asks before submitting (used for delete).
   ========================================================================== */
(function () {
  "use strict";

  // ---- confirm before destructive form submits (works on any page) -------
  document.addEventListener("submit", function (event) {
    var form = event.target;
    var message = form.getAttribute && form.getAttribute("data-confirm");
    if (message && !window.confirm(message)) event.preventDefault();
  });

  var root = document.querySelector("[data-builder]");
  if (!root) return;

  var NS = "http://www.w3.org/2000/svg";
  var catalog = JSON.parse(document.getElementById("builder-catalog").textContent);
  var config = JSON.parse(document.getElementById("builder-config").textContent);
  var L = config.limits;
  var PRESETS = config.presets;

  var byId = {};
  catalog.forEach(function (d) { byId[d.id] = d; });

  // ---- state ----------------------------------------------------------------
  var uidCounter = 0;
  var state = {
    id: config.state.id,
    status: config.state.status,
    name: config.state.name || "",
    workload: config.state.workload,
    scale: config.state.scale,
    rest: config.state.rest,
    items: config.state.drillIds
      .filter(function (id) { return byId[id]; })
      .map(function (id) { return { uid: ++uidCounter, id: id }; })
  };
  var autosaveOn = config.state.status !== "saved"; // saved sessions change only on an explicit Save
  var dirty = false;
  var version = 0;
  var lastOrder = null;
  var step = 1;
  var search = "";
  var category = "";

  // ---- element lookups ----------------------------------------------------
  function $(selector) { return root.querySelector(selector); }
  function $$(selector) { return Array.prototype.slice.call(root.querySelectorAll(selector)); }

  var els = {
    live: root.querySelector("[data-live]"),
    searchInput: $("[data-search]"),
    catList: $("[data-catalog-list]"),
    catEmpty: $("[data-catalog-empty]"),
    arrangeList: $("[data-arrange-list]"),
    arrangeEmpty: $("[data-arrange-empty]"),
    suggest: $("[data-suggest]"),
    undo: $("[data-undo]"),
    scale: $("[data-scale]"),
    rest: $("[data-rest]"),
    scaleOut: $("[data-scale-out]"),
    restOut: $("[data-rest-out]"),
    estimate: $("[data-estimate]"),
    breakdown: $("[data-breakdown]"),
    guidance: $("[data-guidance]"),
    warnings: $("[data-warnings]"),
    safety: $("[data-general-safety]"),
    name: $("[data-name]"),
    review: $("[data-review]"),
    save: $("[data-save]"),
    saveError: $("[data-save-error]"),
    saveStatus: $("[data-save-status]"),
    sumCount: $("[data-sum-count]"),
    sumMinutes: $("[data-sum-minutes]"),
    back: $("[data-back]"),
    next: $("[data-next]")
  };

  // ---- small DOM helpers (text only, never innerHTML) ---------------------
  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text != null) node.textContent = text;
    return node;
  }
  function icon(name) {
    var svg = document.createElementNS(NS, "svg");
    svg.setAttribute("class", "icon");
    svg.setAttribute("aria-hidden", "true");
    var use = document.createElementNS(NS, "use");
    use.setAttribute("href", "#i-" + name);
    svg.appendChild(use);
    return svg;
  }
  function iconButton(name, label, onClick, disabled) {
    var btn = el("button", "icon-btn");
    btn.type = "button";
    btn.setAttribute("aria-label", label);
    btn.appendChild(icon(name));
    btn.disabled = !!disabled;
    btn.addEventListener("click", onClick);
    return btn;
  }
  function plural(n, word) { return n + " " + word + (n === 1 ? "" : "s"); }
  function announce(message) {
    els.live.textContent = "";
    setTimeout(function () { els.live.textContent = message; }, 30);
  }

  // ---- maths (mirrors training/workload.py) -------------------------------
  function estimate() {
    var n = state.items.length;
    if (!n) return { total: 0, work: 0, rest: 0 };
    var sum = 0;
    state.items.forEach(function (item) { sum += byId[item.id].minutes; });
    var work = sum * state.scale / 100;
    var rest = state.rest * (n - 1) / 60;
    return { total: Math.round(work + rest), work: Math.round(work), rest: Math.round(rest) };
  }

  // ---- step 1: pick drills -------------------------------------------------
  var pickRefs = {}; // drill id -> { count, button }

  function countOf(id) {
    return state.items.filter(function (item) { return item.id === id; }).length;
  }

  function renderCatalog() {
    els.catList.textContent = "";
    pickRefs = {};
    var q = search.trim().toLowerCase();
    var shown = catalog.filter(function (d) {
      if (d.retired) return false;
      if (category && d.categorySlug !== category) return false;
      return !q || d.name.toLowerCase().indexOf(q) !== -1;
    });
    els.catEmpty.hidden = shown.length > 0;

    shown.forEach(function (d) {
      var li = el("li", "pick-item");
      var img = el("img", "pick-thumb");
      img.src = d.thumb; img.alt = ""; img.loading = "lazy"; img.width = 64; img.height = 48;

      var info = el("div", "pick-info");
      var name = el("a", "pick-name", d.name);
      name.href = d.url; name.target = "_blank"; name.rel = "noopener";
      var meta = el("span", "pick-meta", d.category + " · " + d.minutes + " min · " + d.difficultyLabel + (d.private ? " · Private" : ""));
      info.appendChild(name); info.appendChild(meta);

      var count = el("span", "pick-count");
      var add = el("button", "btn btn-primary btn-sm");
      add.type = "button";
      add.appendChild(icon("plus"));
      add.appendChild(document.createTextNode(" Add"));
      add.setAttribute("aria-label", "Add " + d.name + " to session");
      add.addEventListener("click", function () { addDrill(d.id); });

      li.appendChild(img); li.appendChild(info); li.appendChild(count); li.appendChild(add);
      els.catList.appendChild(li);
      pickRefs[d.id] = { count: count, button: add };
    });
    updatePickState();
  }

  function updatePickState() {
    var full = state.items.length >= L.maxDrills;
    Object.keys(pickRefs).forEach(function (key) {
      var ref = pickRefs[key];
      var n = countOf(Number(key));
      ref.count.textContent = n ? "×" + n + " added" : "";
      ref.button.disabled = full;
    });
  }

  function addDrill(id) {
    if (state.items.length >= L.maxDrills) {
      announce("You've reached the limit of " + L.maxDrills + " drills.");
      return;
    }
    state.items.push({ uid: ++uidCounter, id: id });
    announce(byId[id].name + " added. " + plural(state.items.length, "drill") + " in your session.");
    changed();
  }

  // ---- step 2: arrange --------------------------------------------------------
  var dragUid = null;

  function indexOfUid(uid) {
    for (var i = 0; i < state.items.length; i++) if (state.items[i].uid === uid) return i;
    return -1;
  }

  function moveItem(from, to) {
    if (from === to || from < 0 || to < 0 || to >= state.items.length) return;
    var moved = state.items.splice(from, 1)[0];
    state.items.splice(to, 0, moved);
  }

  function renderArrange(focus) {
    els.arrangeList.textContent = "";
    var last = state.items.length - 1;
    els.arrangeEmpty.hidden = state.items.length > 0;
    els.suggest.disabled = state.items.length < 2;

    state.items.forEach(function (item, index) {
      var d = byId[item.id];
      var li = el("li", "arrange-item");
      li.draggable = true;
      li.dataset.uid = item.uid;

      var grip = el("span", "grip");
      grip.appendChild(icon("grip")); grip.firstChild.classList.add("icon-fill");
      grip.setAttribute("aria-hidden", "true");

      var num = el("span", "arrange-index", String(index + 1));
      var img = el("img", "arrange-thumb");
      img.src = d.thumb; img.alt = ""; img.loading = "lazy"; img.width = 56; img.height = 42;

      var info = el("div", "arrange-info");
      info.appendChild(el("span", "arrange-name", d.name));
      var scaled = Math.max(1, Math.round(d.minutes * state.scale / 100));
      info.appendChild(el("span", "arrange-meta", d.category + " · " + scaled + " min" + (d.retired ? " · No longer public" : "")));

      var actions = el("div", "arrange-actions");
      var up = iconButton("up", "Move " + d.name + " up", function () { moveItem(indexOfUid(item.uid), indexOfUid(item.uid) - 1); announce(d.name + " moved to position " + (indexOfUid(item.uid) + 1)); changed("move", { uid: item.uid, action: "up" }); }, index === 0);
      var down = iconButton("down", "Move " + d.name + " down", function () { moveItem(indexOfUid(item.uid), indexOfUid(item.uid) + 1); announce(d.name + " moved to position " + (indexOfUid(item.uid) + 1)); changed("move", { uid: item.uid, action: "down" }); }, index === last);
      var remove = iconButton("trash", "Remove " + d.name, function () { removeItem(item.uid); });
      up.dataset.action = "up"; down.dataset.action = "down"; remove.dataset.action = "remove";
      remove.classList.add("icon-btn-danger");
      actions.appendChild(up); actions.appendChild(down); actions.appendChild(remove);

      li.appendChild(grip); li.appendChild(num); li.appendChild(img); li.appendChild(info); li.appendChild(actions);

      // Mouse drag and drop (touch users use the arrow buttons).
      li.addEventListener("dragstart", function (event) {
        dragUid = item.uid;
        li.classList.add("is-dragging");
        if (event.dataTransfer) { event.dataTransfer.effectAllowed = "move"; event.dataTransfer.setData("text/plain", String(item.uid)); }
      });
      li.addEventListener("dragend", function () {
        dragUid = null;
        $$(".arrange-item").forEach(function (n) { n.classList.remove("is-dragging", "drop-before", "drop-after"); });
      });
      li.addEventListener("dragover", function (event) {
        if (dragUid === null) return;
        event.preventDefault();
        var rect = li.getBoundingClientRect();
        var after = event.clientY > rect.top + rect.height / 2;
        li.classList.toggle("drop-after", after);
        li.classList.toggle("drop-before", !after);
      });
      li.addEventListener("dragleave", function () { li.classList.remove("drop-before", "drop-after"); });
      li.addEventListener("drop", function (event) {
        event.preventDefault();
        if (dragUid === null) return;
        var rect = li.getBoundingClientRect();
        var after = event.clientY > rect.top + rect.height / 2;
        var from = indexOfUid(dragUid);
        var target = indexOfUid(item.uid);
        var to = target + (after ? 1 : 0);
        if (from < to) to -= 1;
        moveItem(from, to);
        announce(byId[state.items[to].id].name + " moved to position " + (to + 1));
        dragUid = null;
        changed("move");
      });

      els.arrangeList.appendChild(li);
    });

    if (focus) {
      var li = els.arrangeList.querySelector('[data-uid="' + focus.uid + '"]');
      var target = li && li.querySelector('[data-action="' + focus.action + '"]:not(:disabled)');
      if (!target && li) target = li.querySelector(".icon-btn:not(:disabled)");
      if (target) target.focus();
    }
  }

  function removeItem(uid) {
    var index = indexOfUid(uid);
    if (index < 0) return;
    var name = byId[state.items[index].id].name;
    state.items.splice(index, 1);
    announce(name + " removed. " + plural(state.items.length, "drill") + " left.");
    changed("remove");
    // Keep keyboard focus inside the list after a removal.
    var next = els.arrangeList.children[Math.min(index, els.arrangeList.children.length - 1)];
    var btn = next && next.querySelector(".icon-btn:not(:disabled)");
    if (btn) btn.focus();
  }

  function suggestOrder() {
    if (state.items.length < 2) return;
    lastOrder = state.items.slice();
    var indexed = state.items.map(function (item, i) { return { item: item, i: i }; });
    indexed.sort(function (a, b) {
      var da = byId[a.item.id], db = byId[b.item.id];
      var fa = da.categorySlug === "fitness-stamina" ? 1 : 0;
      var fb = db.categorySlug === "fitness-stamina" ? 1 : 0;
      return (fa - fb) || (da.difficulty - db.difficulty) || (a.i - b.i);
    });
    state.items = indexed.map(function (x) { return x.item; });
    announce("Suggested an order: gentler drills first, fitness work last. You can change it freely.");
    changed("suggest");
    els.undo.hidden = false;
  }

  function undoSuggest() {
    if (!lastOrder) return;
    state.items = lastOrder;
    lastOrder = null;
    announce("Your previous order is back.");
    changed("undo");
  }

  // ---- workload panel --------------------------------------------------------
  function renderWorkload() {
    $$("[data-preset-input]").forEach(function (input) { input.checked = input.value === state.workload; });
    els.scale.min = L.scaleMin; els.scale.max = L.scaleMax;
    els.rest.min = L.restMin; els.rest.max = L.restMax;
    els.scale.value = state.scale;
    els.rest.value = state.rest;
    els.scaleOut.textContent = state.scale + "%";
    els.restOut.textContent = state.rest + " sec";

    var est = estimate();
    els.estimate.textContent = est.total;
    els.breakdown.textContent = state.items.length ? "Drills " + est.work + " min + rest " + est.rest + " min" : "";
    els.guidance.textContent = (PRESETS[state.workload] || PRESETS.custom).guidance;

    els.warnings.textContent = "";
    var notes = [];
    if (est.total > L.maxMinutes) notes.push({ text: "Sessions over " + L.maxMinutes + " minutes can't be saved. Remove a drill or choose a lighter workload.", level: "error" });
    else if (est.total > L.longMinutes) notes.push({ text: "This is a long session. Consider splitting it in two and leaving time to recover.", level: "warn" });
    if (state.items.length >= L.maxDrills) notes.push({ text: "You've reached the limit of " + L.maxDrills + " drills in one session.", level: "warn" });
    notes.forEach(function (n) { els.warnings.appendChild(el("li", "warn-" + n.level, n.text)); });
  }

  function applyPreset(key) {
    state.workload = key;
    if (key !== "custom" && PRESETS[key]) { state.scale = PRESETS[key].scale; state.rest = PRESETS[key].rest; }
    changed("workload");
  }

  // ---- step 3: review ----------------------------------------------------------
  function renderReview() {
    els.review.textContent = "";
    var est = estimate();
    function row(label, value) {
      var wrap = el("div");
      wrap.appendChild(el("dt", null, label));
      wrap.appendChild(el("dd", null, value));
      els.review.appendChild(wrap);
    }
    row("Drills", plural(state.items.length, "drill"));
    row("Estimated time", "≈ " + est.total + " min");
    var label = (PRESETS[state.workload] || PRESETS.custom).label;
    row("Workload", label + " (" + state.scale + "% drill time, " + state.rest + " sec rest)");
    var order = state.items.map(function (item, i) { return (i + 1) + ". " + byId[item.id].name; }).join("  ·  ");
    row("Order", order || "—");
  }

  // ---- summary bar + step navigation --------------------------------------
  function renderSummary() {
    var est = estimate();
    els.sumCount.textContent = plural(state.items.length, "drill");
    els.sumMinutes.textContent = est.total;
  }

  function renderStep() {
    $$("[data-step]").forEach(function (panel) { panel.hidden = Number(panel.getAttribute("data-step")) !== step; });
    $$("[data-step-btn]").forEach(function (btn) {
      var n = Number(btn.getAttribute("data-step-btn"));
      btn.classList.toggle("is-current", n === step);
      btn.classList.toggle("is-done", n < step);
      if (n === step) btn.setAttribute("aria-current", "step"); else btn.removeAttribute("aria-current");
    });
    els.back.hidden = step === 1;
    els.next.hidden = step === 3;
    els.next.textContent = step === 1 ? "Next: Arrange Session" : "Next: Save";
    els.next.disabled = state.items.length === 0;
  }

  function goStep(n) {
    if (n > 1 && state.items.length === 0) {
      announce("Add at least one drill first.");
      n = 1;
    }
    step = n;
    if (step === 3) { els.name.value = state.name; renderReview(); }
    renderStep();
    root.scrollIntoView({ block: "start" });
  }

  // ---- change handling ------------------------------------------------------
  function changed(source, focus) {
    version += 1;
    dirty = true;
    if (source !== "suggest") { lastOrder = null; els.undo.hidden = true; }
    updatePickState();
    renderArrange(focus);
    renderWorkload();
    renderSummary();
    renderStep();
    scheduleAutosave();
  }

  // ---- saving ---------------------------------------------------------------
  var chain = Promise.resolve();
  var autosaveTimer = null;

  function enqueue(task) {
    var run = chain.then(task);
    chain = run.catch(function () {});
    return run;
  }

  function setStatus(text) { els.saveStatus.textContent = text; }

  function post(finalize) {
    var payload = {
      id: state.id,
      name: state.name,
      workload: state.workload,
      scale: state.scale,
      rest: state.rest,
      drills: state.items.map(function (item) { return item.id; }),
      finalize: !!finalize
    };
    var sentVersion = version;
    return fetch(config.saveUrl, {
      method: "POST",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json", "X-CSRFToken": config.csrfToken },
      body: JSON.stringify(payload)
    }).then(function (response) {
      return response.json().catch(function () { return { ok: false, error: "The server sent an unexpected reply." }; });
    }).then(function (data) {
      if (!data.ok) throw new Error(data.error || "Couldn't save.");
      state.id = data.id;
      state.status = data.status;
      if (sentVersion === version) dirty = false;
      if (!finalize && data.editUrl && window.history && window.history.replaceState) {
        window.history.replaceState(null, "", data.editUrl); // refresh now reopens this draft
      }
      return data;
    });
  }

  function scheduleAutosave() {
    if (!autosaveOn || state.items.length === 0) return;
    clearTimeout(autosaveTimer);
    setStatus("Unsaved changes…");
    autosaveTimer = setTimeout(function () {
      setStatus("Saving draft…");
      enqueue(function () { return post(false); }).then(function (data) {
        setStatus("Draft saved at " + data.savedAt + ".");
      }, function (error) {
        setStatus("Couldn't save the draft: " + error.message);
      });
    }, 1200);
  }

  function finalSave() {
    clearTimeout(autosaveTimer);
    els.saveError.hidden = true;
    state.name = els.name.value.trim();
    if (!state.name) {
      showSaveError("Give your session a name before saving.");
      els.name.focus();
      return;
    }
    els.save.disabled = true;
    setStatus("Saving…");
    enqueue(function () { return post(true); }).then(function (data) {
      dirty = false;
      window.location.assign(data.redirect || config.builderUrl);
    }, function (error) {
      els.save.disabled = false;
      setStatus("");
      showSaveError(error.message);
    });
  }

  function showSaveError(message) {
    els.saveError.textContent = message;
    els.saveError.hidden = false;
  }

  // ---- wiring ---------------------------------------------------------------
  els.searchInput.addEventListener("input", function () { search = els.searchInput.value; renderCatalog(); });

  $$("[data-cat-chip]").forEach(function (chip) {
    chip.addEventListener("click", function () {
      category = chip.getAttribute("data-cat-chip");
      $$("[data-cat-chip]").forEach(function (c) {
        var on = c === chip;
        c.classList.toggle("is-active", on);
        c.setAttribute("aria-pressed", String(on));
      });
      renderCatalog();
    });
  });

  $$("[data-preset-input]").forEach(function (input) {
    input.addEventListener("change", function () { if (input.checked) applyPreset(input.value); });
  });
  els.scale.addEventListener("input", function () { state.workload = "custom"; state.scale = Number(els.scale.value); changed("workload"); });
  els.rest.addEventListener("input", function () { state.workload = "custom"; state.rest = Number(els.rest.value); changed("workload"); });

  els.suggest.addEventListener("click", suggestOrder);
  els.undo.addEventListener("click", undoSuggest);

  els.name.addEventListener("input", function () { state.name = els.name.value; dirty = true; version += 1; scheduleAutosave(); });
  els.name.addEventListener("keydown", function (event) { if (event.key === "Enter") { event.preventDefault(); finalSave(); } });
  els.save.addEventListener("click", finalSave);

  els.next.addEventListener("click", function () { goStep(step + 1); });
  els.back.addEventListener("click", function () { goStep(step - 1); });
  $$("[data-step-btn]").forEach(function (btn) {
    btn.addEventListener("click", function () { goStep(Number(btn.getAttribute("data-step-btn"))); });
  });
  $$("[data-goto]").forEach(function (btn) {
    btn.addEventListener("click", function () { goStep(Number(btn.getAttribute("data-goto"))); });
  });

  window.addEventListener("beforeunload", function (event) {
    if (dirty && (state.items.length > 0 || state.name)) {
      event.preventDefault();
      event.returnValue = "";
    }
  });

  // ---- first paint ------------------------------------------------------------
  var maxLabel = root.querySelector("[data-max-drills]");
  if (maxLabel) maxLabel.textContent = L.maxDrills;
  els.safety.textContent = config.generalSafety;
  els.searchInput.value = "";
  renderCatalog();
  renderArrange();
  renderWorkload();
  renderSummary();
  step = state.id && state.items.length ? 2 : 1; // reopening a session starts at "Arrange"
  renderStep();
})();
