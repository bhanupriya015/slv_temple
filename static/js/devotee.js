(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", function () {
    initStickyNav();
    initMobileDrawer();
    initScrollReveal();
    initFaqAccordion();
    initSelectLabels();
    initUploadPreview();
    initCounters();
    initCategoryFilter();
    initPhoneInputs();
  });

  /* Filter chips: radio inputs with [data-dv-filter] show/hide [data-cat] items in [data-dv-filter-target] */
  function initCategoryFilter() {
    var group = document.querySelector("[data-dv-filter-group]");
    var target = document.querySelector("[data-dv-filter-target]");
    if (!group || !target) return;
    var inputs = Array.prototype.slice.call(group.querySelectorAll("[data-dv-filter]"));
    var items = Array.prototype.slice.call(target.querySelectorAll("[data-cat]"));

    group.addEventListener("change", function (e) {
      var filter = e.target.getAttribute("data-dv-filter");
      if (!filter) return;
      items.forEach(function (item) {
        var cats = (item.getAttribute("data-cat") || "").split(/\s+/);
        var show = filter === "all" || cats.indexOf(filter) !== -1;
        item.style.display = show ? "" : "none";
      });
    });
  }

  /* Sticky nav shadow on scroll */
  function initStickyNav() {
    var nav = document.querySelector(".dv-appbar");
    if (!nav) return;
    var onScroll = function () {
      nav.classList.toggle("is-scrolled", window.scrollY > 8);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
  }

  /* Hamburger drawer (full app menu) */
  function initMobileDrawer() {
    var burger = document.querySelector("[data-dv-burger]");
    var drawer = document.querySelector("[data-dv-drawer]");
    var overlay = document.querySelector("[data-dv-drawer-overlay]");
    if (!burger || !drawer) return;

    function close() {
      drawer.classList.remove("is-open");
      if (overlay) overlay.classList.remove("is-open");
      document.body.classList.remove("dv-lock");
      burger.setAttribute("aria-expanded", "false");
    }
    function open() {
      drawer.classList.add("is-open");
      if (overlay) overlay.classList.add("is-open");
      document.body.classList.add("dv-lock");
      burger.setAttribute("aria-expanded", "true");
    }

    burger.addEventListener("click", open);
    if (overlay) overlay.addEventListener("click", close);
    drawer.querySelectorAll("a").forEach(function (a) {
      a.addEventListener("click", close);
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") close();
    });
  }

  /* Fade-up reveal on scroll */
  function initScrollReveal() {
    var items = document.querySelectorAll(".dv-reveal");
    if (!items.length) return;
    if (!("IntersectionObserver" in window)) {
      items.forEach(function (el) { el.classList.add("is-visible"); });
      return;
    }
    var io = new IntersectionObserver(
      function (entries) {
        entries.forEach(function (entry) {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            io.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: "0px 0px -40px 0px" }
    );
    items.forEach(function (el) { io.observe(el); });
  }

  /* FAQ accordion */
  function initFaqAccordion() {
    document.querySelectorAll(".dv-faq-q").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var faq = btn.closest(".dv-faq");
        var wasOpen = faq.classList.contains("is-open");
        faq.parentElement.querySelectorAll(".dv-faq.is-open").forEach(function (f) {
          f.classList.remove("is-open");
        });
        if (!wasOpen) faq.classList.add("is-open");
      });
    });
  }

  /* Floating label support for <select> (needs a class toggle, unlike :placeholder-shown).
     A native <select> always renders the selected option's text — even when that
     option's value is "" (e.g. "Any Available Priest") — so the label must always
     float, otherwise it sits on top of the visible option text. */
  function initSelectLabels() {
    document.querySelectorAll(".dv-field select").forEach(function (sel) {
      var sync = function () {
        sel.classList.add("has-value");
      };
      sync();
      sel.addEventListener("change", sync);
    });
  }

  /* File upload filename preview */
  function initUploadPreview() {
    document.querySelectorAll(".dv-upload input[type=file]").forEach(function (input) {
      var label = input.closest(".dv-upload").querySelector("[data-dv-upload-text]");
      input.addEventListener("change", function () {
        if (!label) return;
        if (input.files && input.files.length) {
          label.textContent = input.files.length > 1 ? input.files.length + " files selected" : input.files[0].name;
        }
      });
    });
  }

  /* Restrict phone-number inputs to digits (frontend UX only — backend validation is untouched) */
  function initPhoneInputs() {
    document.querySelectorAll('input[type="tel"]').forEach(function (input) {
      input.addEventListener("input", function () {
        var value = input.value;
        var hasPlus = value.charAt(0) === "+";
        value = value.replace(/[^\d]/g, "");
        if (hasPlus) value = "+" + value;
        input.value = value;
      });
    });
  }

  /* Simple count-up for trust numbers */
  function initCounters() {
    var counters = document.querySelectorAll("[data-dv-counter]");
    if (!counters.length || !("IntersectionObserver" in window)) return;
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (!entry.isIntersecting) return;
        var el = entry.target;
        var target = parseInt(el.getAttribute("data-dv-counter"), 10) || 0;
        var duration = 900;
        var start = null;
        function step(ts) {
          if (!start) start = ts;
          var progress = Math.min((ts - start) / duration, 1);
          el.textContent = Math.floor(progress * target);
          if (progress < 1) requestAnimationFrame(step);
          else el.textContent = target;
        }
        requestAnimationFrame(step);
        io.unobserve(el);
      });
    }, { threshold: 0.5 });
    counters.forEach(function (el) { io.observe(el); });
  }
})();
