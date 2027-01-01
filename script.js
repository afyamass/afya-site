document.documentElement.classList.add("js-ready");

const heroSlides = [
  {
    title: "Construire des structures durables partout en France.",
    lead: "AFYA Maçonnerie déploie ses équipes sur l'ensemble du territoire national pour l'élévation de murs porteurs, cloisons industrielles, façades en briques et murs de clôture."
  },
  {
    title: "Gros œuvre résidentiel et maisons individuelles.",
    lead: "Élévation de murs en parpaings certifiés NF/CE, réalisation des linteaux, chaînages béton armé et arases étanches avec une précision irréprochable."
  },
  {
    title: "Cloisons maçonnées pour bâtiments industriels et tertiaires.",
    lead: "Intervention sécurisée sur échafaudage et cadence maîtrisée pour les halls d'activité, entrepôts, commerces et chantiers professionnels."
  },
  {
    title: "Fondations armées, soubassements et murs de clôture.",
    lead: "Implantation au cordeau, semelles filantes, attentes de chaînage vertical et maçonnerie extérieure bâtie pour durer."
  }
];

const cinemaVideos = [
  {
    src: "assets/videos/chantier-fondations.mp4",
    poster: "assets/images/fondations-parpaings.jpg",
    title: "Soubassement et élévation des fondations",
    desc: "Montage des rangées de fondation en parpaings dans les tranchées avec attentes de chaînage."
  },
  {
    src: "assets/videos/chantier-elevation-1.mp4",
    poster: "assets/images/cloison-industrielle.jpg",
    title: "Montage de murs en parpaings sur échafaudage",
    desc: "Élévation de cloisons de grande hauteur en bâtiment professionnel avec alignement au cordeau."
  },
  {
    src: "assets/videos/chantier-elevation-2.mp4",
    poster: "assets/images/chantier-equipe-mur.jpg",
    title: "Pose au cordeau et finition des joints",
    desc: "Travail coordonné de l'équipe sur échafaudage pour des rangées nettes et régulières."
  },
  {
    src: "assets/videos/chantier-structure.mp4",
    poster: "assets/images/pignon-briques-grue.jpg",
    title: "Gros œuvre et finition de pignon",
    desc: "Vue d'ensemble sur l'avancement du gros œuvre et la finition des murs porteurs."
  }
];

const mapCities = {
  blois: {
    pill: "Centre-Val de Loire",
    name: "Blois & Centre-Val de Loire — Siège central",
    info: "20 rue Mirabeau, 41000 Blois · Point de départ central de nos équipes pour toute la France."
  },
  paris: {
    pill: "Île-de-France",
    name: "Paris & Île-de-France",
    info: "Intervention complète : gros œuvre résidentiel, cloisons de bâtiments professionnels et murs de clôture."
  },
  nantes: {
    pill: "Grand Ouest",
    name: "Nantes, Rennes & Grand Ouest",
    info: "Pays de la Loire, Bretagne & Normandie · Mobilisation rapide pour chantiers neufs et bâtiments pro."
  },
  lille: {
    pill: "Hauts-de-France",
    name: "Lille & Hauts-de-France",
    info: "Maçonnerie en briques terre cuite, pignons, murs porteurs en blocs béton et halls d'activité."
  },
  strasbourg: {
    pill: "Grand Est",
    name: "Strasbourg, Reims & Grand Est",
    info: "Équipes mobiles pour l'élévation de murs porteurs, soubassements et cloisons sur tout le Grand Est."
  },
  lyon: {
    pill: "Rhône-Alpes",
    name: "Lyon & Auvergne-Rhône-Alpes",
    info: "Chantiers résidentiels, locaux industriels et maçonnerie structurelle conforme aux normes NF/CE."
  },
  bordeaux: {
    pill: "Sud-Ouest",
    name: "Bordeaux & Nouvelle-Aquitaine",
    info: "Maisons individuelles, extensions, murs en pierre ou parpaings et clôtures bâties sur mesure."
  },
  marseille: {
    pill: "Grand Sud",
    name: "Marseille, Toulouse & Grand Sud",
    info: "Occitanie & PACA · Déploiement d'équipes dédiées pour vos projets de maçonnerie et gros œuvre."
  }
};

const cityKeys = Object.keys(mapCities);
const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

let activeHeroIdx = 0;
let activeVideoIdx = 0;
let activeCityKey = "paris";
let lastSubmittedSummary = "";

// Header scroll & Mega-menu hover state
const siteHeader = document.getElementById("site-header");
if (siteHeader) {
  const pageScroller = document.getElementById("page-scroll");
  function handleScroll() {
    const y = pageScroller ? pageScroller.scrollTop : window.scrollY;
    siteHeader.classList.toggle("is-scrolled", y > 40);
  }
  (pageScroller || window).addEventListener("scroll", handleScroll, { passive: true });
  handleScroll();

  document.querySelectorAll(".nav-item").forEach((item) => {
    if (item.querySelector(".mega-panel")) {
      item.addEventListener("mouseenter", () => siteHeader.classList.add("mega-open"));
      item.addEventListener("mouseleave", () => siteHeader.classList.remove("mega-open"));
    }
  });
}

// Full-Screen Corporate Overlay Drawer
const corpDrawer = document.getElementById("corp-drawer");
const openDrawerBtn = document.getElementById("open-drawer");
const closeDrawerBtn = document.getElementById("close-drawer");

if (corpDrawer && openDrawerBtn && closeDrawerBtn) {
  openDrawerBtn.addEventListener("click", () => corpDrawer.showModal());
  closeDrawerBtn.addEventListener("click", () => corpDrawer.close());
  corpDrawer.querySelectorAll("a").forEach((a) => {
    a.addEventListener("click", () => corpDrawer.close());
  });
  corpDrawer.addEventListener("click", (e) => {
    if (e.target === corpDrawer) corpDrawer.close();
  });
}

// Scroll reveal
const revealEls = document.querySelectorAll("[data-reveal]");
if ("IntersectionObserver" in window) {
  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        }
      });
    },
    { threshold: 0.08 }
  );
  revealEls.forEach((el) => observer.observe(el));
} else {
  revealEls.forEach((el) => el.classList.add("is-visible"));
}

// 1. Full-Bleed Hero Slider
const heroCarousel = document.getElementById("hero-carousel");
const heroTitleEl = document.getElementById("hero-dynamic-title");
const heroLeadEl = document.getElementById("hero-dynamic-lead");
const heroTabsContainer = document.getElementById("hero-switcher");
const heroTabs = document.querySelectorAll(".hero-tab");
const heroSection = document.querySelector(".corp-hero");
let heroTimer = null;
let heroPaused = false;

function setHeroSlide(index) {
  if (!heroCarousel) return;
  activeHeroIdx = (index + heroSlides.length) % heroSlides.length;
  heroCarousel.style.setProperty("--slide-idx", String(activeHeroIdx));
  const slide = heroSlides[activeHeroIdx];
  if (heroTitleEl) heroTitleEl.textContent = slide.title;
  if (heroLeadEl) heroLeadEl.textContent = slide.lead;

  heroTabs.forEach((tab, i) => {
    const active = i === activeHeroIdx;
    tab.classList.remove("is-active");
    if (active) {
      void tab.offsetWidth;
      tab.classList.add("is-active");
    }
    tab.setAttribute("aria-selected", String(active));
  });
}

function startHeroAuto() {
  if (!heroCarousel || prefersReducedMotion) return;
  clearInterval(heroTimer);
  heroTimer = setInterval(() => {
    if (!heroPaused) setHeroSlide(activeHeroIdx + 1);
  }, 4500);
}

if (heroCarousel) {
  heroTabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      setHeroSlide(Number(tab.dataset.slide));
      startHeroAuto();
    });
  });

  const prevHero = document.getElementById("hero-prev");
  const nextHero = document.getElementById("hero-next");
  if (prevHero) prevHero.addEventListener("click", () => { setHeroSlide(activeHeroIdx - 1); startHeroAuto(); });
  if (nextHero) nextHero.addEventListener("click", () => { setHeroSlide(activeHeroIdx + 1); startHeroAuto(); });

  if (heroSection && heroTabsContainer) {
    heroSection.addEventListener("mouseenter", () => {
      heroPaused = true;
      heroTabsContainer.classList.add("is-paused");
    });
    heroSection.addEventListener("mouseleave", () => {
      heroPaused = false;
      heroTabsContainer.classList.remove("is-paused");
    });
  }
  setHeroSlide(0);
  startHeroAuto();
}

// 2. Expanding Corporate Blades
const blades = document.querySelectorAll(".blade");
blades.forEach((blade) => {
  const trigger = blade.querySelector(".blade-trigger");
  if (trigger) {
    trigger.addEventListener("click", () => {
      blades.forEach((b) => {
        const active = b === blade;
        b.classList.toggle("is-active", active);
        const btn = b.querySelector(".blade-trigger");
        if (btn) btn.setAttribute("aria-expanded", String(active));
      });
    });
  }
});

// 3. Split-Curtain Comparison (on secteurs.html)
const curtainRange = document.getElementById("curtain-range");
const curtainStage = document.querySelector(".curtain-stage");
const curtainBox = document.getElementById("curtain-box");
let curtainUserTouched = false;

if (curtainRange && curtainStage) {
  curtainRange.addEventListener("input", () => {
    curtainUserTouched = true;
    curtainStage.style.setProperty("--split", `${curtainRange.value}%`);
  });

  if (!prefersReducedMotion && "IntersectionObserver" in window && curtainBox) {
    const curtainObs = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            curtainObs.unobserve(entry.target);
            const start = performance.now();
            function frame(now) {
              if (curtainUserTouched) return;
              const t = Math.min(1, (now - start) / 2200);
              const val = 50 - Math.sin(t * Math.PI * 2) * 20;
              curtainRange.value = val.toFixed(1);
              curtainStage.style.setProperty("--split", `${val.toFixed(1)}%`);
              if (t < 1) requestAnimationFrame(frame);
            }
            requestAnimationFrame(frame);
          }
        });
      },
      { threshold: 0.45 }
    );
    curtainObs.observe(curtainBox);
  }
}

// 4. Pellicule Auto-Sliding Carousel & Filters
const galleryGrid = document.getElementById("gallery-grid");
const galleryWrap = document.getElementById("gallery-wrap");
const galleryCards = document.querySelectorAll(".gallery-card");
const filterButtons = document.querySelectorAll(".filter-btn");
const viewButtons = document.querySelectorAll(".view-btn");
const stripNav = document.getElementById("strip-nav");
const stripDotsContainer = document.getElementById("strip-dots");

let activeStripIndex = 0;
let stripAutoTimer = null;
let stripPaused = false;

function getVisibleCards() {
  return Array.from(galleryCards).filter((c) => !c.hidden);
}

function buildStripDots() {
  if (!stripDotsContainer) return;
  const visible = getVisibleCards();
  stripDotsContainer.innerHTML = "";
  visible.forEach((_, idx) => {
    const dot = document.createElement("button");
    dot.type = "button";
    dot.className = `strip-dot${idx === activeStripIndex ? " is-active" : ""}`;
    dot.setAttribute("aria-label", `Photo ${idx + 1}`);
    dot.addEventListener("click", () => {
      scrollToStripCard(idx);
      restartStripAuto();
    });
    stripDotsContainer.appendChild(dot);
  });
}

function updateActiveDot(idx) {
  activeStripIndex = idx;
  if (!stripDotsContainer) return;
  stripDotsContainer.querySelectorAll(".strip-dot").forEach((dot, i) => {
    dot.classList.toggle("is-active", i === idx);
  });
}

function scrollToStripCard(index) {
  if (!galleryGrid || galleryGrid.dataset.view !== "strip") return;
  const visible = getVisibleCards();
  if (!visible.length) return;
  const targetIdx = (index + visible.length) % visible.length;
  const targetCard = visible[targetIdx];
  const gridRect = galleryGrid.getBoundingClientRect();
  const cardRect = targetCard.getBoundingClientRect();
  const delta = cardRect.left - gridRect.left;
  galleryGrid.scrollBy({ left: delta, behavior: "smooth" });
  updateActiveDot(targetIdx);
}

function restartStripAuto() {
  if (!galleryGrid || prefersReducedMotion) return;
  clearInterval(stripAutoTimer);
  stripAutoTimer = setInterval(() => {
    if (!stripPaused && galleryGrid.dataset.view === "strip") {
      const visible = getVisibleCards();
      if (!visible.length) return;
      scrollToStripCard((activeStripIndex + 1) % visible.length);
    }
  }, 3200);
}

if (galleryGrid) {
  galleryGrid.addEventListener(
    "scroll",
    () => {
      if (galleryGrid.dataset.view !== "strip") return;
      const visible = getVisibleCards();
      if (!visible.length) return;
      const gridRect = galleryGrid.getBoundingClientRect();
      let closest = 0;
      let minDiff = Infinity;
      visible.forEach((card, idx) => {
        const cardRect = card.getBoundingClientRect();
        const diff = Math.abs(cardRect.left - gridRect.left);
        if (diff < minDiff) {
          minDiff = diff;
          closest = idx;
        }
      });
      updateActiveDot(closest);
    },
    { passive: true }
  );

  let isDraggingStrip = false;
  let dragStartX = 0;
  let dragStartScroll = 0;
  let stripDraggedDistance = 0;

  galleryGrid.addEventListener("mousedown", (e) => {
    if (galleryGrid.dataset.view !== "strip") return;
    isDraggingStrip = true;
    stripDraggedDistance = 0;
    dragStartX = e.pageX;
    dragStartScroll = galleryGrid.scrollLeft;
    galleryGrid.classList.add("is-dragging");
  });

  window.addEventListener("mousemove", (e) => {
    if (!isDraggingStrip) return;
    const dx = e.pageX - dragStartX;
    stripDraggedDistance = Math.abs(dx);
    galleryGrid.scrollLeft = dragStartScroll - dx;
  });

  window.addEventListener("mouseup", () => {
    if (!isDraggingStrip) return;
    isDraggingStrip = false;
    galleryGrid.classList.remove("is-dragging");
  });

  galleryGrid.addEventListener(
    "click",
    (e) => {
      if (stripDraggedDistance > 8) {
        e.stopPropagation();
        e.preventDefault();
        stripDraggedDistance = 0;
      }
    },
    true
  );

  if (galleryWrap) {
    galleryWrap.addEventListener("mouseenter", () => { stripPaused = true; });
    galleryWrap.addEventListener("mouseleave", () => { stripPaused = false; });
    galleryWrap.addEventListener("touchstart", () => { stripPaused = true; }, { passive: true });
  }

  filterButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const filter = btn.dataset.filter;
      filterButtons.forEach((b) => {
        const selected = b === btn;
        b.classList.toggle("is-active", selected);
        b.setAttribute("aria-selected", String(selected));
      });
      galleryCards.forEach((card) => {
        card.hidden = !(filter === "all" || card.dataset.category === filter);
      });
      activeStripIndex = 0;
      galleryGrid.scrollTo({ left: 0, behavior: "smooth" });
      buildStripDots();
    });
  });

  viewButtons.forEach((btn) => {
    btn.addEventListener("click", () => {
      const mode = btn.dataset.view;
      galleryGrid.dataset.view = mode;
      if (stripNav) stripNav.hidden = mode !== "strip";
      viewButtons.forEach((b) => {
        const active = b === btn;
        b.classList.toggle("is-active", active);
        b.setAttribute("aria-pressed", String(active));
      });
      if (mode === "strip") {
        buildStripDots();
        restartStripAuto();
      }
    });
  });

  const stripPrev = document.getElementById("strip-prev");
  const stripNext = document.getElementById("strip-next");
  if (stripPrev) stripPrev.addEventListener("click", () => { scrollToStripCard(activeStripIndex - 1); restartStripAuto(); });
  if (stripNext) stripNext.addEventListener("click", () => { scrollToStripCard(activeStripIndex + 1); restartStripAuto(); });

  buildStripDots();
  restartStripAuto();
}

// 5. Cinema Video Playlist (on projets.html)
const cinemaVideo = document.getElementById("cinema-video");
const cinemaTitle = document.getElementById("cinema-title");
const cinemaDesc = document.getElementById("cinema-desc");
const playlistBtns = document.querySelectorAll(".playlist-item");

function setCinemaVideo(index, autoplay = false) {
  if (!cinemaVideo) return;
  activeVideoIdx = index;
  const item = cinemaVideos[index];
  const currentSource = cinemaVideo.querySelector("source").getAttribute("src");
  if (currentSource !== item.src) {
    cinemaVideo.pause();
    cinemaVideo.poster = item.poster;
    cinemaVideo.querySelector("source").setAttribute("src", item.src);
    cinemaVideo.load();
    if (autoplay) cinemaVideo.play().catch(() => {});
  }
  if (cinemaTitle) cinemaTitle.textContent = item.title;
  if (cinemaDesc) cinemaDesc.textContent = item.desc;
  playlistBtns.forEach((b, i) => {
    const active = i === index;
    b.classList.toggle("is-active", active);
    b.setAttribute("aria-selected", String(active));
  });
}

playlistBtns.forEach((btn) => {
  btn.addEventListener("click", () => setCinemaVideo(Number(btn.dataset.video), true));
});
if (cinemaVideo) {
  setCinemaVideo(0, false);
}

// 6. Interactive All-France Territory Map (on index.html)
const franceMapCard = document.getElementById("france-map-card");
const mapNodes = document.querySelectorAll(".map-node");
const regionPills = document.querySelectorAll(".region-pill");
const mapActiveArc = document.getElementById("map-active-arc");
const mapCityName = document.getElementById("map-city-name");
const mapCityInfo = document.getElementById("map-city-info");
let mapTourPaused = false;

function selectMapCity(key) {
  if (!franceMapCard) return;
  activeCityKey = key;
  const info = mapCities[key];
  if (mapCityName) mapCityName.textContent = info.name;
  if (mapCityInfo) mapCityInfo.textContent = info.info;

  mapNodes.forEach((node) => {
    const active = node.dataset.city === key;
    node.classList.toggle("is-selected", active);
    if (active && mapActiveArc) {
      mapActiveArc.setAttribute("d", node.dataset.arc);
    }
  });

  regionPills.forEach((pill) => {
    const cKey = pill.dataset.city;
    pill.classList.toggle("is-active", cKey === key);
    pill.textContent = mapCities[cKey].pill;
  });
}

if (franceMapCard) {
  mapNodes.forEach((node) => {
    node.addEventListener("click", () => { mapTourPaused = true; selectMapCity(node.dataset.city); });
    node.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        mapTourPaused = true;
        selectMapCity(node.dataset.city);
      }
    });
  });

  regionPills.forEach((pill) => {
    pill.addEventListener("click", () => { mapTourPaused = true; selectMapCity(pill.dataset.city); });
  });

  franceMapCard.addEventListener("mouseenter", () => { mapTourPaused = true; });
  franceMapCard.addEventListener("mouseleave", () => { mapTourPaused = false; });

  if (!prefersReducedMotion) {
    setInterval(() => {
      if (!mapTourPaused) {
        const nextIdx = (cityKeys.indexOf(activeCityKey) + 1) % cityKeys.length;
        selectMapCity(cityKeys[nextIdx]);
      }
    }, 3200);
  }
  selectMapCity(activeCityKey);
}

// 7. Single Unified Quote Form
const quoteForm = document.getElementById("quote-form");
const projectTypeInput = document.getElementById("project-type");
const profileInput = document.getElementById("client-profile");
const tileBtns = document.querySelectorAll(".tile-btn");
const segBtns = document.querySelectorAll(".seg-btn");
const formFeedback = document.getElementById("form-feedback");
const formFeedbackText = document.getElementById("form-feedback-text");
const copySummaryBtn = document.getElementById("copy-summary-btn");

function selectProjectTile(value) {
  if (projectTypeInput) projectTypeInput.value = value;
  tileBtns.forEach((t) => t.classList.toggle("is-active", t.dataset.chip === value));
}

tileBtns.forEach((t) => t.addEventListener("click", () => selectProjectTile(t.dataset.chip)));

segBtns.forEach((btn) => {
  btn.addEventListener("click", () => {
    if (profileInput) profileInput.value = btn.dataset.profile;
    segBtns.forEach((b) => b.classList.toggle("is-active", b === btn));
  });
});

document.querySelectorAll(".blade-cta").forEach((cta) => {
  cta.addEventListener("click", () => {
    selectProjectTile(cta.dataset.projectValue);
    const contactEl = document.getElementById("contact");
    if (contactEl) {
      contactEl.scrollIntoView({ behavior: "smooth" });
      setTimeout(() => {
        const nameInput = document.getElementById("client-name");
        if (nameInput) nameInput.focus();
      }, 420);
    }
  });
});

if (quoteForm) {
  quoteForm.addEventListener("submit", (event) => {
    event.preventDefault();

    if (!quoteForm.checkValidity()) {
      formFeedback.hidden = false;
      formFeedback.className = "form-feedback is-error";
      formFeedbackText.textContent =
        "Veuillez renseigner tous les champs obligatoires avec des coordonnées valides.";
      copySummaryBtn.hidden = true;
      const firstInvalid = quoteForm.querySelector(":invalid");
      if (firstInvalid) firstInvalid.focus();
      return;
    }

    const profile = profileInput.value;
    const type = projectTypeInput.value;
    const city = quoteForm.elements.city.value.trim() || "France";
    const surface = quoteForm.elements.surface.value.trim() || "—";
    const name = quoteForm.elements.name.value.trim();
    const phone = quoteForm.elements.phone.value.trim();
    const email = quoteForm.elements.email.value.trim();
    const details = quoteForm.elements.details.value.trim();

    lastSubmittedSummary = [
      "AFYA MAÇONNERIE SARL — Demande de devis (France entière)",
      `Profil : ${profile}`,
      `Ouvrage : ${type}`,
      `Ville / Département : ${city}`,
      `Surface / longueur : ${surface}`,
      `Client : ${name}`,
      `Téléphone : ${phone}`,
      `E-mail : ${email}`,
      `Détails : ${details}`
    ].join("\n");

    formFeedback.hidden = false;
    formFeedback.className = "form-feedback";
    formFeedbackText.textContent = `Votre demande (${profile} · ${type}) à ${city} est enregistrée. L'équipe AFYA Maçonnerie vous recontactera rapidement.`;
    copySummaryBtn.hidden = false;
    copySummaryBtn.textContent = "Copier le récapitulatif";
    quoteForm.reset();
    selectProjectTile("Murs porteurs / Gros œuvre");
  });
}

if (copySummaryBtn) {
  copySummaryBtn.addEventListener("click", async () => {
    if (!lastSubmittedSummary) return;
    try {
      await navigator.clipboard.writeText(lastSubmittedSummary);
      copySummaryBtn.textContent = "Récapitulatif copié";
    } catch {
      const ta = document.createElement("textarea");
      ta.value = lastSubmittedSummary;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
      copySummaryBtn.textContent = "Récapitulatif copié";
    }
  });
}

// 8. Lightbox Dialog
const lightbox = document.getElementById("lightbox-dialog");
const lightboxImg = document.getElementById("lightbox-img");
const lightboxCaption = document.getElementById("lightbox-caption");
const lightboxCounter = document.getElementById("lightbox-counter");

let visibleTriggers = [];
let activeLightIdx = 0;

function renderLightboxItem(index) {
  if (!visibleTriggers.length || !lightboxImg) return;
  activeLightIdx = (index + visibleTriggers.length) % visibleTriggers.length;
  const trigger = visibleTriggers[activeLightIdx];
  const img = trigger.querySelector("img");
  lightboxImg.src = trigger.dataset.src;
  lightboxImg.alt = img ? img.alt : "";
  lightboxCaption.textContent = trigger.dataset.captionFr || (img ? img.alt : "");
  lightboxCounter.textContent = `${activeLightIdx + 1} / ${visibleTriggers.length}`;
}

if (lightbox) {
  document.querySelectorAll(".gallery-trigger").forEach((trigger) => {
    trigger.addEventListener("click", () => {
      visibleTriggers = Array.from(document.querySelectorAll(".gallery-card:not([hidden]) .gallery-trigger"));
      const index = visibleTriggers.indexOf(trigger);
      renderLightboxItem(index >= 0 ? index : 0);
      lightbox.showModal();
    });
  });

  document.getElementById("lightbox-prev").addEventListener("click", () => renderLightboxItem(activeLightIdx - 1));
  document.getElementById("lightbox-next").addEventListener("click", () => renderLightboxItem(activeLightIdx + 1));
  document.getElementById("lightbox-close").addEventListener("click", () => lightbox.close());
  lightbox.addEventListener("click", (e) => { if (e.target === lightbox) lightbox.close(); });
  lightbox.addEventListener("keydown", (e) => {
    if (e.key === "ArrowLeft") renderLightboxItem(activeLightIdx - 1);
    if (e.key === "ArrowRight") renderLightboxItem(activeLightIdx + 1);
  });
}

// 9. Legal Notice Dialog
const legalDialog = document.getElementById("legal-dialog");
const openLegalBtn = document.getElementById("open-legal");
const closeLegalBtn = document.getElementById("close-legal");

if (legalDialog && openLegalBtn && closeLegalBtn) {
  openLegalBtn.addEventListener("click", () => legalDialog.showModal());
  closeLegalBtn.addEventListener("click", () => legalDialog.close());
  legalDialog.addEventListener("click", (e) => { if (e.target === legalDialog) legalDialog.close(); });
}
