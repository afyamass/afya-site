/* ============================================================
   AFYA — Immersive Visual Enhancements (v1)
   - Scroll progress bar
   - Cursor-following hero spotlight
   - 3D tilt + spotlight on gallery cards
   - Animated statistic counters
   - Floating glass toast on quote submission
   ============================================================ */
(function () {
  "use strict";

  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* 1. Theme toggle (light / dark) ----------------------- */
  const THEME_KEY = "afya-theme";
  const root = document.documentElement;
  const storedTheme = (() => {
    try { return localStorage.getItem(THEME_KEY); } catch { return null; }
  })();
  const systemDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
  const initialTheme = storedTheme || (systemDark ? "dark" : "light");
  root.setAttribute("data-theme", initialTheme);

  function applyTheme(theme, persist) {
    root.setAttribute("data-theme", theme);
    if (persist) {
      try { localStorage.setItem(THEME_KEY, theme); } catch { /* ignore */ }
    }
    document.querySelectorAll(".theme-toggle").forEach((btn) => {
      btn.setAttribute("aria-pressed", String(theme === "dark"));
      btn.setAttribute("aria-label", theme === "dark" ? "Activer le mode clair" : "Activer le mode sombre");
      btn.setAttribute("title", theme === "dark" ? "Mode clair" : "Mode sombre");
    });
  }

  function buildToggleButton() {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "theme-toggle";
    btn.innerHTML = `
      <svg class="theme-icon theme-icon-sun" viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <circle cx="12" cy="12" r="4.2"/>
        <path d="M12 2.5v2.2M12 19.3v2.2M4.6 4.6l1.6 1.6M17.8 17.8l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.6 19.4l1.6-1.6M17.8 6.2l1.6-1.6"/>
      </svg>
      <svg class="theme-icon theme-icon-moon" viewBox="0 0 24 24" width="19" height="19" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
        <path d="M20.5 14.2A8.5 8.5 0 1 1 9.8 3.5a6.8 6.8 0 0 0 10.7 10.7z"/>
      </svg>
    `;
    btn.addEventListener("click", () => {
      const next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
      applyTheme(next, true);
    });
    return btn;
  }

  document.querySelectorAll(".header-actions").forEach((actions) => {
    if (actions.querySelector(".theme-toggle")) return;
    const btn = buildToggleButton();
    const drawerBtn = actions.querySelector(".drawer-toggle");
    actions.insertBefore(btn, drawerBtn || null);
  });

  applyTheme(initialTheme, false);




  /* 2. Cursor-following spotlight on hero ----------------- */
  const hero = document.querySelector(".corp-hero");
  if (hero && !reduceMotion) {
    let heroRaf = null;
    let pendingX = 0;
    let pendingY = 0;

    hero.addEventListener("pointermove", (event) => {
      const rect = hero.getBoundingClientRect();
      pendingX = ((event.clientX - rect.left) / rect.width) * 100;
      pendingY = ((event.clientY - rect.top) / rect.height) * 100;
      hero.classList.add("is-pointer-active");
      if (!heroRaf) {
        heroRaf = window.requestAnimationFrame(() => {
          hero.style.setProperty("--mx", `${pendingX}%`);
          hero.style.setProperty("--my", `${pendingY}%`);
          heroRaf = null;
        });
      }
    });

    hero.addEventListener("pointerleave", () => {
      hero.classList.remove("is-pointer-active");
    });
  }

  /* 3. 3D tilt + light spotlight on gallery cards --------- */
  if (!reduceMotion) {
    const tiltCards = document.querySelectorAll(".gallery-card");
    tiltCards.forEach((card) => {
      let raf = null;
      let rx = 0;
      let ry = 0;
      let gx = 50;
      let gy = 50;

      function applyTilt() {
        card.style.transform = `perspective(900px) rotateX(${rx}deg) rotateY(${ry}deg) translateY(-4px)`;
        card.style.setProperty("--gx", `${gx}%`);
        card.style.setProperty("--gy", `${gy}%`);
        raf = null;
      }

      card.addEventListener("pointermove", (event) => {
        const rect = card.getBoundingClientRect();
        const px = (event.clientX - rect.left) / rect.width;
        const py = (event.clientY - rect.top) / rect.height;
        ry = (px - 0.5) * 10;
        rx = (0.5 - py) * 8;
        gx = px * 100;
        gy = py * 100;
        if (!raf) raf = window.requestAnimationFrame(applyTilt);
      });

      card.addEventListener("pointerleave", () => {
        card.style.transform = "";
      });
    });
  }

  /* 4. Animated counters for figures ---------------------- */
  const figureNums = document.querySelectorAll(".figures-band .figure-num");
  if (figureNums.length && "IntersectionObserver" in window && !reduceMotion) {
    const animateNumber = (el) => {
      const raw = el.textContent.trim();
      const match = raw.match(/^(\d+)(%?)$/);
      if (!match) return; // Skip NF / CE, 41000 style labels
      const target = parseInt(match[1], 10);
      const suffix = match[2] || "";
      const duration = 1400;
      const start = performance.now();

      function tick(now) {
        const t = Math.min(1, (now - start) / duration);
        const eased = 1 - Math.pow(1 - t, 3);
        el.textContent = `${Math.round(target * eased)}${suffix}`;
        if (t < 1) window.requestAnimationFrame(tick);
        else el.textContent = `${target}${suffix}`;
      }
      window.requestAnimationFrame(tick);
    };

    const counterObserver = new IntersectionObserver((entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          animateNumber(entry.target);
          counterObserver.unobserve(entry.target);
        }
      });
    }, { threshold: 0.6 });

    figureNums.forEach((el) => {
      const raw = el.textContent.trim();
      if (/^\d+%?$/.test(raw)) counterObserver.observe(el);
    });
  }

  /* 6. Smooth lightbox animation (Cahier de réalisations) ---- */
  const lightboxDialog = document.getElementById("lightbox-dialog");
  const lightboxImage = document.getElementById("lightbox-img");
  const closeLightboxSmoothly = () => {
    if (!lightboxDialog || !lightboxDialog.open || lightboxDialog.classList.contains("is-closing")) return;
    lightboxDialog.classList.add("is-closing");
    window.setTimeout(() => {
      lightboxDialog.classList.remove("is-closing");
      lightboxDialog.close();
    }, 320);
  };

  if (lightboxDialog) {
    // Silent open animation trigger
    const openObserver = new MutationObserver(() => {
      if (lightboxDialog.open) {
        lightboxDialog.classList.remove("is-closing");
        lightboxDialog.classList.remove("is-opening");
        void lightboxDialog.offsetWidth;
        lightboxDialog.classList.add("is-opening");
      }
    });
    openObserver.observe(lightboxDialog, { attributes: true, attributeFilter: ["open"] });

    // Smooth close on X button or backdrop click (intercept before base script)
    lightboxDialog.addEventListener("click", (event) => {
      const clickedClose = event.target.closest && event.target.closest("#lightbox-close");
      const clickedBackdrop = event.target === lightboxDialog;
      if (clickedClose || clickedBackdrop) {
        event.preventDefault();
        event.stopPropagation();
        closeLightboxSmoothly();
      }
    }, true);

    // Smooth close on Escape key
    lightboxDialog.addEventListener("cancel", (event) => {
      event.preventDefault();
      closeLightboxSmoothly();
    }, true);
  }

  if (lightboxImage) {
    const imgObserver = new MutationObserver(() => {
      lightboxImage.classList.remove("is-switching");
      void lightboxImage.offsetWidth;
      lightboxImage.classList.add("is-switching");
      resetZoom();
    });
    imgObserver.observe(lightboxImage, { attributes: true, attributeFilter: ["src"] });

    /* 6b. Zoom & pan inside the lightbox */
    const MIN_ZOOM = 1;
    const MAX_ZOOM = 3.5;
    const STEP = 0.35;
    let zoom = 1;
    let panX = 0;
    let panY = 0;
    let dragging = false;
    let dragStartX = 0;
    let dragStartY = 0;
    let badge = null;

    function applyZoom() {
      if (!lightboxImage) return;
      lightboxImage.style.transform = `scale(${zoom}) translate(${panX / zoom}px, ${panY / zoom}px)`;
      lightboxImage.classList.toggle("is-zoomed", zoom > 1.01);
      if (badge) badge.textContent = `${Math.round(zoom * 100)}%`;
    }

    function setZoom(next) {
      zoom = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, next));
      if (zoom <= 1.01) { panX = 0; panY = 0; }
      applyZoom();
    }

    function resetZoom() {
      zoom = 1;
      panX = 0;
      panY = 0;
      applyZoom();
    }

    const controls = lightboxDialog ? lightboxDialog.querySelector(".lightbox-controls") : null;
    if (controls && !controls.querySelector(".lightbox-zoom-btn")) {
      const zoomOutBtn = document.createElement("button");
      zoomOutBtn.type = "button";
      zoomOutBtn.className = "icon-btn lightbox-zoom-btn";
      zoomOutBtn.setAttribute("aria-label", "Réduire le zoom");
      zoomOutBtn.title = "Zoom arrière (−)";
      zoomOutBtn.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M5 12h14"/></svg>';

      badge = document.createElement("span");
      badge.className = "lightbox-zoom-badge";
      badge.textContent = "100%";

      const zoomInBtn = document.createElement("button");
      zoomInBtn.type = "button";
      zoomInBtn.className = "icon-btn lightbox-zoom-btn";
      zoomInBtn.setAttribute("aria-label", "Agrandir l'image");
      zoomInBtn.title = "Zoom avant (+)";
      zoomInBtn.innerHTML = '<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>';

      zoomOutBtn.addEventListener("click", () => setZoom(zoom - STEP));
      zoomInBtn.addEventListener("click", () => setZoom(zoom + STEP));

      const prevBtn = controls.querySelector("#lightbox-prev");
      controls.insertBefore(zoomOutBtn, prevBtn || controls.firstChild);
      controls.insertBefore(badge, prevBtn || controls.firstChild);
      controls.insertBefore(zoomInBtn, prevBtn || controls.firstChild);
    }

    // Double-click to zoom in/out
    lightboxImage.addEventListener("dblclick", (event) => {
      event.preventDefault();
      setZoom(zoom > 1.01 ? 1 : 2);
    });

    // Mouse wheel zoom
    if (lightboxDialog) {
      lightboxDialog.addEventListener("wheel", (event) => {
        if (!lightboxDialog.open) return;
        event.preventDefault();
        setZoom(zoom + (event.deltaY < 0 ? STEP * 0.6 : -STEP * 0.6));
      }, { passive: false });

      // Keyboard shortcuts: +, -, 0 and Escape handled elsewhere
      lightboxDialog.addEventListener("keydown", (event) => {
        if (event.key === "+" || event.key === "=") { event.preventDefault(); setZoom(zoom + STEP); }
        if (event.key === "-" || event.key === "_") { event.preventDefault(); setZoom(zoom - STEP); }
        if (event.key === "0") { event.preventDefault(); resetZoom(); }
      });

      // Drag to pan when zoomed
      lightboxImage.addEventListener("pointerdown", (event) => {
        if (zoom <= 1.01) return;
        dragging = true;
        dragStartX = event.clientX - panX;
        dragStartY = event.clientY - panY;
        lightboxImage.setPointerCapture(event.pointerId);
        lightboxImage.classList.add("is-dragging");
      });
      lightboxImage.addEventListener("pointermove", (event) => {
        if (!dragging) return;
        panX = event.clientX - dragStartX;
        panY = event.clientY - dragStartY;
        applyZoom();
      });
      const stopDrag = () => {
        dragging = false;
        lightboxImage.classList.remove("is-dragging");
      };
      lightboxImage.addEventListener("pointerup", stopDrag);
      lightboxImage.addEventListener("pointercancel", stopDrag);

      // Reset zoom each time the lightbox opens
      const resetOnOpen = new MutationObserver(() => {
        if (lightboxDialog.open) resetZoom();
      });
      resetOnOpen.observe(lightboxDialog, { attributes: true, attributeFilter: ["open"] });
    }
  }

  /* 5. Floating glass toast ------------------------------- */
  let toastEl = null;
  let toastTimer = null;

  function ensureToast() {
    if (toastEl) return toastEl;
    toastEl = document.createElement("div");
    toastEl.className = "afya-toast";
    toastEl.setAttribute("role", "status");
    toastEl.setAttribute("aria-live", "polite");
    toastEl.innerHTML = `
      <span class="afya-toast-icon" aria-hidden="true">
        <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round">
          <path d="M20 6L9 17l-5-5"/>
        </svg>
      </span>
      <span class="afya-toast-body">
        <strong class="afya-toast-title"></strong>
        <span class="afya-toast-msg"></span>
      </span>
    `;
    document.body.appendChild(toastEl);
    return toastEl;
  }

  function showToast(title, message, duration = 5200) {
    const el = ensureToast();
    el.querySelector(".afya-toast-title").textContent = title;
    el.querySelector(".afya-toast-msg").textContent = message;
    window.clearTimeout(toastTimer);
    // Force reflow so transition replays if already shown
    el.classList.remove("is-visible");
    void el.offsetWidth;
    el.classList.add("is-visible");
    toastTimer = window.setTimeout(() => {
      el.classList.remove("is-visible");
    }, duration);
  }

  // Hook into the quote form submission
  const quoteForm = document.getElementById("quote-form");
  const feedback = document.getElementById("form-feedback");
  if (quoteForm && feedback) {
    quoteForm.addEventListener("submit", () => {
      window.setTimeout(() => {
        if (!feedback.hidden && !feedback.classList.contains("is-error")) {
          showToast(
            "Demande envoyée avec succès",
            "Merci ! L'équipe AFYA Maçonnerie vous recontactera très rapidement pour votre devis gratuit."
          );
        }
      }, 60);
    });
  }
})();

/* 8. Active page/section indicator in the header menu ------ */
(function () {
  const scroller = document.getElementById("page-scroll");
  const navLinks = Array.from(document.querySelectorAll(".main-nav .nav-link"));
  if (!navLinks.length) return;

  const currentFile = (() => {
    const parts = window.location.pathname.split("/");
    const last = parts[parts.length - 1];
    return last && last.endsWith(".html") ? last : "index.html";
  })();

  const sectionLinks = [];
  navLinks.forEach((link) => {
    const href = link.getAttribute("href") || "";
    if (href.startsWith("#")) {
      const target = document.getElementById(href.slice(1));
      if (target) sectionLinks.push({ link, target });
      return;
    }
    const file = href.split("#")[0];
    if (file === currentFile) {
      link.classList.add("is-current");
      link.setAttribute("aria-current", "page");
    } else {
      link.classList.remove("is-current");
      link.removeAttribute("aria-current");
    }
  });

  if (!scroller || !sectionLinks.length) return;

  let raf = null;
  function updateActiveSection() {
    raf = null;
    const header = document.getElementById("site-header");
    const headerH = header ? header.offsetHeight : 0;
    const scrollerTop = scroller.getBoundingClientRect().top;
    let active = null;

    sectionLinks.forEach((entry) => {
      const rect = entry.target.getBoundingClientRect();
      const top = rect.top - scrollerTop;
      if (top <= headerH + 90 && rect.bottom > headerH + 40) active = entry;
    });

    sectionLinks.forEach((entry) => {
      const on = entry === active;
      entry.link.classList.toggle("is-current", on);
      if (on) entry.link.setAttribute("aria-current", "location");
      else entry.link.removeAttribute("aria-current");
    });
  }

  function onScroll() {
    if (raf) return;
    raf = window.requestAnimationFrame(updateActiveSection);
  }

  scroller.addEventListener("scroll", onScroll, { passive: true });
  window.addEventListener("resize", onScroll);
  updateActiveSection();
})();
