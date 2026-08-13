// SLV Temple Consultancy — vanilla JS interactions. No dependencies.
document.addEventListener("DOMContentLoaded", () => {

  /* ---------- Navbar scroll state ---------- */
  const navbar = document.getElementById("navbar");
  const onScroll = () => {
    navbar.classList.toggle("scrolled", window.scrollY > 40);
  };
  onScroll();
  window.addEventListener("scroll", onScroll, { passive: true });

  /* ---------- Mobile nav toggle ---------- */
  const navToggle = document.getElementById("navToggle");
  const navLinks = document.getElementById("navLinks");
  navToggle.addEventListener("click", () => {
    const open = navLinks.classList.toggle("open");
    navToggle.classList.toggle("open", open);
    navToggle.setAttribute("aria-expanded", open);
    document.body.style.overflow = open ? "hidden" : "";
  });
  navLinks.querySelectorAll("a").forEach(a => a.addEventListener("click", () => {
    navLinks.classList.remove("open");
    navToggle.classList.remove("open");
    navToggle.setAttribute("aria-expanded", "false");
    document.body.style.overflow = "";
  }));

  /* ---------- Scroll-spy active link ---------- */
  const sections = [...document.querySelectorAll("main section[id]")];
  const spyLinks = [...document.querySelectorAll(".nav-links a[href^='#']")];
  const spyObserver = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        const id = entry.target.getAttribute("id");
        spyLinks.forEach(link => {
          link.classList.toggle("active", link.getAttribute("href") === `#${id}`);
        });
      }
    });
  }, { rootMargin: "-45% 0px -50% 0px", threshold: 0 });
  sections.forEach(sec => spyObserver.observe(sec));

  /* ---------- Reveal-on-scroll ---------- */
  const revealEls = document.querySelectorAll(".reveal");
  const revealObserver = new IntersectionObserver((entries, obs) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        entry.target.classList.add("in-view");
        obs.unobserve(entry.target);
      }
    });
  }, { threshold: 0.15 });
  revealEls.forEach(el => revealObserver.observe(el));

  /* ---------- Counter animation ---------- */
  const counters = document.querySelectorAll("[data-count]");
  const animateCount = (el) => {
    const target = parseInt(el.dataset.count, 10);
    const duration = 1600;
    const start = performance.now();
    const step = (now) => {
      const progress = Math.min((now - start) / duration, 1);
      const eased = 1 - Math.pow(1 - progress, 3);
      el.textContent = Math.round(eased * target).toLocaleString();
      if (progress < 1) requestAnimationFrame(step);
      else el.textContent = target.toLocaleString() + (el.dataset.suffix || "");
    };
    requestAnimationFrame(step);
  };
  const counterObserver = new IntersectionObserver((entries, obs) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        animateCount(entry.target);
        obs.unobserve(entry.target);
      }
    });
  }, { threshold: 0.6 });
  counters.forEach(el => counterObserver.observe(el));

  /* ---------- FAQ accordion ---------- */
  document.querySelectorAll(".accordion-item").forEach(item => {
    const btn = item.querySelector(".accordion-btn");
    const panel = item.querySelector(".accordion-panel");
    btn.addEventListener("click", () => {
      const isActive = item.classList.contains("active");
      item.closest(".faq-accordion").querySelectorAll(".accordion-item").forEach(other => {
        other.classList.remove("active");
        other.querySelector(".accordion-panel").style.maxHeight = null;
        other.querySelector(".accordion-btn").setAttribute("aria-expanded", "false");
      });
      if (!isActive) {
        item.classList.add("active");
        panel.style.maxHeight = panel.scrollHeight + "px";
        btn.setAttribute("aria-expanded", "true");
      }
    });
  });

  /* ---------- Hero slider (image + text, synced) ---------- */
  const heroSlider = document.getElementById("heroSlider");
  const heroTextSlider = document.getElementById("heroTextSlider");
  if (heroSlider && heroTextSlider) {
    const slides = [...heroSlider.querySelectorAll(".hero-slide")];
    const textSlides = [...heroTextSlider.querySelectorAll(".hero-text-slide")];
    const dotsWrap = document.getElementById("heroSliderDots");
    let hIndex = 0;
    let hTimer;

    slides.forEach((_, i) => {
      const dot = document.createElement("button");
      dot.setAttribute("aria-label", `Go to slide ${i + 1}`);
      if (i === 0) dot.classList.add("active");
      dot.addEventListener("click", () => hGoTo(i));
      dotsWrap.appendChild(dot);
    });
    const hDots = [...dotsWrap.children];

    function hGoTo(i) {
      hIndex = (i + slides.length) % slides.length;
      slides.forEach((s, si) => s.classList.toggle("active", si === hIndex));
      textSlides.forEach((s, si) => s.classList.toggle("active", si === hIndex));
      hDots.forEach((d, di) => d.classList.toggle("active", di === hIndex));
    }
    function hNext() { hGoTo(hIndex + 1); }
    function hPrev() { hGoTo(hIndex - 1); }
    function hStartAuto() { hTimer = setInterval(hNext, 5000); }
    function hStopAuto() { clearInterval(hTimer); }

    const heroSection = heroSlider.closest(".hero");

    hStartAuto();
    heroSection.addEventListener("mouseenter", hStopAuto);
    heroSection.addEventListener("mouseleave", hStartAuto);

    /* ---------- Hero swipe / drag navigation ---------- */
    let heroPointerId = null;
    let heroStartX = 0, heroStartY = 0, heroDeltaX = 0;
    let heroDragging = false;
    let heroAxis = null;

    heroSection.addEventListener("pointerdown", (e) => {
      if (e.pointerType === "mouse" && e.button !== 0) return;
      heroPointerId = e.pointerId;
      heroStartX = e.clientX;
      heroStartY = e.clientY;
      heroDeltaX = 0;
      heroAxis = null;
      heroDragging = true;
      hStopAuto();
    });

    heroSection.addEventListener("pointermove", (e) => {
      if (!heroDragging || e.pointerId !== heroPointerId) return;
      const dx = e.clientX - heroStartX;
      const dy = e.clientY - heroStartY;
      if (!heroAxis && (Math.abs(dx) > 8 || Math.abs(dy) > 8)) {
        heroAxis = Math.abs(dx) > Math.abs(dy) ? "x" : "y";
      }
      if (heroAxis === "x") {
        e.preventDefault();
        heroDeltaX = dx;
      }
    }, { passive: false });

    const heroSwipeEnd = (e) => {
      if (!heroDragging || e.pointerId !== heroPointerId) return;
      heroDragging = false;
      if (heroAxis === "x" && Math.abs(heroDeltaX) > 40) {
        if (heroDeltaX < 0) hNext(); else hPrev();
      }
      heroAxis = null;
      heroDeltaX = 0;
      hStartAuto();
    };
    heroSection.addEventListener("pointerup", heroSwipeEnd);
    heroSection.addEventListener("pointercancel", heroSwipeEnd);
  }

  /* ---------- Testimonial slider ---------- */
  const track = document.getElementById("testimonialTrack");
  if (track) {
    const cards = [...track.children];
    const dotsWrap = document.getElementById("testimonialDots");
    let index = 0;
    let timer;

    cards.forEach((_, i) => {
      const dot = document.createElement("button");
      dot.setAttribute("aria-label", `Go to testimonial ${i + 1}`);
      if (i === 0) dot.classList.add("active");
      dot.addEventListener("click", () => goTo(i));
      dotsWrap.appendChild(dot);
    });
    const dots = [...dotsWrap.children];

    function goTo(i) {
      index = (i + cards.length) % cards.length;
      track.style.transform = `translateX(-${index * 100}%)`;
      dots.forEach((d, di) => d.classList.toggle("active", di === index));
    }
    function next() { goTo(index + 1); }
    function startAuto() { timer = setInterval(next, 5500); }
    function stopAuto() { clearInterval(timer); }

    startAuto();
    const slider = document.querySelector(".testimonial-slider");
    slider.addEventListener("mouseenter", stopAuto);
    slider.addEventListener("mouseleave", startAuto);
    slider.addEventListener("focusin", stopAuto);
    slider.addEventListener("focusout", startAuto);
  }

  /* ---------- Gallery lightbox ---------- */
  const galleryItems = [...document.querySelectorAll(".gallery-item")];
  const lightbox = document.getElementById("lightbox");
  if (lightbox && galleryItems.length) {
    const lbImg = lightbox.querySelector("img");
    let lbIndex = 0;

    const openLightbox = (i) => {
      lbIndex = i;
      const img = galleryItems[i].querySelector("img");
      lbImg.src = img.src;
      lbImg.alt = img.alt;
      lightbox.classList.add("open");
      document.body.style.overflow = "hidden";
      lightbox.querySelector(".lightbox-close").focus();
    };
    const closeLightbox = () => {
      lightbox.classList.remove("open");
      document.body.style.overflow = "";
    };
    const showDelta = (delta) => openLightbox((lbIndex + delta + galleryItems.length) % galleryItems.length);

    galleryItems.forEach((item, i) => item.addEventListener("click", () => openLightbox(i)));
    lightbox.querySelector(".lightbox-close").addEventListener("click", closeLightbox);
    lightbox.querySelector(".lightbox-prev").addEventListener("click", () => showDelta(-1));
    lightbox.querySelector(".lightbox-next").addEventListener("click", () => showDelta(1));
    lightbox.addEventListener("click", (e) => { if (e.target === lightbox) closeLightbox(); });
    document.addEventListener("keydown", (e) => {
      if (!lightbox.classList.contains("open")) return;
      if (e.key === "Escape") closeLightbox();
      if (e.key === "ArrowLeft") showDelta(-1);
      if (e.key === "ArrowRight") showDelta(1);
    });
  }

  /* ---------- Contact form: validate + mailto ---------- */
  const form = document.getElementById("contactForm");
  if (form) {
    const successBox = document.getElementById("formSuccess");
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      let valid = true;
      const fields = form.querySelectorAll("[data-required]");
      fields.forEach(field => {
        const wrap = field.closest(".field");
        const value = field.value.trim();
        let ok = value.length > 0;
        if (ok && field.type === "email") ok = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value);
        if (ok && field.type === "tel") ok = /^[0-9+\-\s()]{7,}$/.test(value);
        wrap.classList.toggle("invalid", !ok);
        if (!ok) valid = false;
      });
      if (!valid) return;

      const name = form.name.value.trim();
      const phone = form.phone.value.trim();
      const email = form.email.value.trim();
      const service = form.service.value;
      const message = form.message.value.trim();

      const subject = encodeURIComponent(`Consultation Request — ${service}`);
      const body = encodeURIComponent(
        `Name: ${name}\nPhone: ${phone}\nEmail: ${email}\nService: ${service}\n\nMessage:\n${message}`
      );
      window.location.href = `mailto:naraharihari30@gmail.com?subject=${subject}&body=${body}`;

      successBox.classList.add("show");
      form.reset();
      setTimeout(() => successBox.classList.remove("show"), 6000);
    });
  }

  /* ---------- Button ripple ---------- */
  document.querySelectorAll(".btn").forEach(btn => {
    btn.addEventListener("click", function (e) {
      const rect = this.getBoundingClientRect();
      const ripple = document.createElement("span");
      const size = Math.max(rect.width, rect.height);
      ripple.className = "ripple";
      ripple.style.width = ripple.style.height = `${size}px`;
      ripple.style.left = `${e.clientX - rect.left - size / 2}px`;
      ripple.style.top = `${e.clientY - rect.top - size / 2}px`;
      this.appendChild(ripple);
      setTimeout(() => ripple.remove(), 600);
    });
  });
});
