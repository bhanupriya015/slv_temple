(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    initDrawer();
    initFilterChips();
    initSelectLabels();
    initUploadPreview();
    initWizard();
  });

  /* Sidebar-as-drawer on mobile */
  function initDrawer() {
    var burger = document.querySelector("[data-ta-burger]");
    var drawer = document.querySelector("[data-ta-drawer]");
    var overlay = document.querySelector("[data-ta-drawer-overlay]");
    var closeBtn = document.querySelector("[data-ta-drawer-close]");
    if (!burger || !drawer) return;

    function close() {
      drawer.classList.remove("is-open");
      if (overlay) overlay.classList.remove("is-open");
      document.body.classList.remove("ta-lock");
      burger.setAttribute("aria-expanded", "false");
    }
    function open() {
      drawer.classList.add("is-open");
      if (overlay) overlay.classList.add("is-open");
      document.body.classList.add("ta-lock");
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

  /* Filter chips: radio inputs with [data-ta-filter] show/hide [data-cat] items in [data-ta-filter-target] */
  function initFilterChips() {
    var group = document.querySelector("[data-ta-filter-group]");
    var target = document.querySelector("[data-ta-filter-target]");
    if (!group || !target) return;
    var items = Array.prototype.slice.call(target.querySelectorAll("[data-cat]"));

    group.addEventListener("change", function (e) {
      var filter = e.target.getAttribute("data-ta-filter");
      if (!filter) return;
      var visible = 0;
      items.forEach(function (item) {
        var cats = (item.getAttribute("data-cat") || "").split(/\s+/);
        var show = filter === "all" || cats.indexOf(filter) !== -1;
        item.style.display = show ? "" : "none";
        if (show) visible++;
      });
      var emptyState = target.querySelector("[data-ta-empty-state]");
      if (emptyState) emptyState.style.display = visible ? "none" : "";
    });
  }

  /* Floating label support for <select> */
  function initSelectLabels() {
    document.querySelectorAll(".ta-field select").forEach(function (sel) {
      var sync = function () { sel.classList.toggle("has-value", !!sel.value); };
      sync();
      sel.addEventListener("change", sync);
    });
  }

  /* File upload filename preview */
  function initUploadPreview() {
    document.querySelectorAll(".ta-upload input[type=file]").forEach(function (input) {
      var label = input.closest(".ta-upload").querySelector("[data-ta-upload-text]");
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
    var wizard = document.querySelector("[data-ta-wizard]");
    if (!wizard) return;

    var steps = Array.prototype.slice.call(wizard.querySelectorAll(".ta-wizard-step"));
    var panels = Array.prototype.slice.call(wizard.querySelectorAll(".ta-wizard-panel"));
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

    wizard.querySelectorAll("[data-ta-next]").forEach(function (btn) { btn.addEventListener("click", goNext); });
    wizard.querySelectorAll("[data-ta-prev]").forEach(function (btn) { btn.addEventListener("click", goPrev); });
    wizard.querySelectorAll("[data-ta-goto]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        current = parseInt(btn.getAttribute("data-ta-goto"), 10) || 0;
        render();
      });
    });

    render();
  }
})();
