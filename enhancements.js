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

  /* 1. Scroll progress bar -------------------------------- */
  const progressBar = document.createElement("div");
  progressBar.className = "afya-progress";
  progressBar.setAttribute("aria-hidden", "true");
  document.body.appendChild(progressBar);

  let progressTicking = false;
  function updateProgress() {
    const doc = document.documentElement;
    const max = doc.scrollHeight - window.innerHeight;
    const ratio = max > 0 ? Math.min(1, Math.max(0, window.scrollY / max)) : 0;
    progressBar.style.transform = `scaleX(${ratio})`;
    progressTicking = false;
  }
  window.addEventListener("scroll", () => {
    if (!progressTicking) {
      progressTicking = true;
      window.requestAnimationFrame(updateProgress);
    }
  }, { passive: true });
  window.addEventListener("resize", updateProgress);
  updateProgress();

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
