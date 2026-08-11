(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    initDrawer();
    initFilterChips();
    initSelectLabels();
    initUploadPreview();
    initWizard();
    initCalendarTabs();
  });

  /* Sidebar-as-drawer on mobile */
  function initDrawer() {
    var burger = document.querySelector("[data-pr-burger]");
    var drawer = document.querySelector("[data-pr-drawer]");
    var overlay = document.querySelector("[data-pr-drawer-overlay]");
    var closeBtn = document.querySelector("[data-pr-drawer-close]");
    if (!burger || !drawer) return;

    function close() {
      drawer.classList.remove("is-open");
      if (overlay) overlay.classList.remove("is-open");
      document.body.classList.remove("pr-lock");
      burger.setAttribute("aria-expanded", "false");
    }
    function open() {
      drawer.classList.add("is-open");
      if (overlay) overlay.classList.add("is-open");
      document.body.classList.add("pr-lock");
      burger.setAttribute("aria-expanded", "true");
    }

    burger.addEventListener("click", open);
    if (closeBtn) closeBtn.addEventListener("click", close);
    if (overlay) overlay.addEventListener("click", close);
    drawer.querySelectorAll("a").forEach(function (a) {
      a.addEventListener("click", function () {
        if (window.innerWidth < 992) close();
      });
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") close();
    });
  }

  /* Filter chips: radio inputs with [data-pr-filter] show/hide [data-cat] items in [data-pr-filter-target] */
  function initFilterChips() {
    var group = document.querySelector("[data-pr-filter-group]");
    var target = document.querySelector("[data-pr-filter-target]");
    if (!group || !target) return;
    var items = Array.prototype.slice.call(target.querySelectorAll("[data-cat]"));

    group.addEventListener("change", function (e) {
      var filter = e.target.getAttribute("data-pr-filter");
      if (!filter) return;
      var visible = 0;
      items.forEach(function (item) {
        var cats = (item.getAttribute("data-cat") || "").split(/\s+/);
        var show = filter === "all" || cats.indexOf(filter) !== -1;
        item.style.display = show ? "" : "none";
        if (show) visible++;
      });
      var emptyState = target.querySelector("[data-pr-empty-state]");
      if (emptyState) emptyState.style.display = visible ? "none" : "";
    });
  }

  /* Floating label support for <select> */
  function initSelectLabels() {
    document.querySelectorAll(".pr-field select").forEach(function (sel) {
      var sync = function () { sel.classList.toggle("has-value", !!sel.value); };
      sync();
      sel.addEventListener("change", sync);
    });
  }

  /* File upload filename preview */
  function initUploadPreview() {
    document.querySelectorAll(".pr-upload input[type=file]").forEach(function (input) {
      var label = input.closest(".pr-upload").querySelector("[data-pr-upload-text]");
      input.addEventListener("change", function () {
        if (!label) return;
        if (input.files && input.files.length) {
          label.textContent = input.files.length > 1 ? input.files.length + " files selected" : input.files[0].name;
        }
      });
    });
  }

  /* Multi-step registration wizard */
  function initWizard() {
    var wizard = document.querySelector("[data-pr-wizard]");
    if (!wizard) return;

    var steps = Array.prototype.slice.call(wizard.querySelectorAll(".pr-wizard-step"));
    var panels = Array.prototype.slice.call(wizard.querySelectorAll(".pr-wizard-panel"));
    var current = 0;

    function render() {
      steps.forEach(function (s, i) {
        s.classList.toggle("is-active", i === current);
        s.classList.toggle("is-done", i < current);
      });
      panels.forEach(function (p, i) { p.classList.toggle("is-active", i === current); });
      window.scrollTo({ top: wizard.offsetTop - 90, behavior: "smooth" });
    }

    function goNext() { if (current < panels.length - 1) { current++; render(); } }
    function goPrev() { if (current > 0) { current--; render(); } }

    wizard.querySelectorAll("[data-pr-next]").forEach(function (btn) { btn.addEventListener("click", goNext); });
    wizard.querySelectorAll("[data-pr-prev]").forEach(function (btn) { btn.addEventListener("click", goPrev); });
    wizard.querySelectorAll("[data-pr-goto]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        current = parseInt(btn.getAttribute("data-pr-goto"), 10) || 0;
        render();
      });
    });

    render();
  }

  /* Calendar Today / Week / Month tabs */
  function initCalendarTabs() {
    var tabs = document.querySelectorAll("[data-pr-cal-tab]");
    if (!tabs.length) return;
    var views = document.querySelectorAll("[data-pr-cal-view]");
    tabs.forEach(function (tab) {
      tab.addEventListener("click", function () {
        var target = tab.getAttribute("data-pr-cal-tab");
        tabs.forEach(function (t) { t.classList.toggle("is-active", t === tab); });
        views.forEach(function (v) {
          v.style.display = v.getAttribute("data-pr-cal-view") === target ? "" : "none";
        });
      });
    });
  }
})();
