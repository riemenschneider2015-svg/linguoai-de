(() => {
  "use strict";
  document.documentElement.classList.replace("no-js", "has-js");

  // Theme preference, shared by every public page.
  const themeToggles = [...document.querySelectorAll("[data-theme-toggle]")];
  const applyTheme = (theme) => {
    document.documentElement.setAttribute("data-theme", theme);
    const metaThemeColor = document.querySelector('meta[name="theme-color"]');
    if (metaThemeColor) {
      metaThemeColor.setAttribute("content", theme === "light" ? "#f6f7f9" : "#111a23");
    }
    try {
      localStorage.setItem("linguoai-theme", theme);
    } catch (_error) {}
    themeToggles.forEach((button) => {
      button.setAttribute("aria-pressed", theme === "dark" ? "true" : "false");
    });
  };

  if (themeToggles.length) {
    let currentTheme = document.documentElement.getAttribute("data-theme") || "light";
    try {
      const stored = localStorage.getItem("linguoai-theme");
      if (stored === "light" || stored === "dark") {
        currentTheme = stored;
      }
    } catch (_error) {}
    applyTheme(currentTheme);

    themeToggles.forEach((button) => {
      button.addEventListener("click", () => {
        const next = document.documentElement.getAttribute("data-theme") === "light" ? "dark" : "light";
        applyTheme(next);
      });
    });
  }

  const locale = document.documentElement.lang.split("-")[0].toLowerCase();
  const uiText = {
    de: {
      menuOpen: "Navigation öffnen",
      menuClose: "Navigation schließen",
      copied: "Kopiert",
      select: "Bitte markieren",
      copiedToast: "In die Zwischenablage kopiert.",
      copyFailed: "Kopieren war nicht möglich.",
      pauseSlider: "Animation pausieren",
      playSlider: "Animation fortsetzen",
    },
    en: {
      menuOpen: "Open navigation",
      menuClose: "Close navigation",
      copied: "Copied",
      select: "Please select manually",
      copiedToast: "Copied to the clipboard.",
      copyFailed: "Could not copy the text.",
      pauseSlider: "Pause animation",
      playSlider: "Resume animation",
    },
    ru: {
      menuOpen: "Открыть навигацию",
      menuClose: "Закрыть навигацию",
      copied: "Скопировано",
      select: "Выделите вручную",
      copiedToast: "Скопировано в буфер обмена.",
      copyFailed: "Не удалось скопировать текст.",
      pauseSlider: "Пауза анимации",
      playSlider: "Продолжить анимацию",
    },
    uk: {
      menuOpen: "Відкрити навігацію",
      menuClose: "Закрити навігацію",
      copied: "Скопійовано",
      select: "Виділіть вручну",
      copiedToast: "Скопійовано в буфер обміну.",
      copyFailed: "Не вдалося скопіювати текст.",
      pauseSlider: "Призупинити анімацію",
      playSlider: "Продовжити анімацію",
    },
    tr: {
      menuOpen: "Navigasyonu aç",
      menuClose: "Navigasyonu kapat",
      copied: "Kopyalandı",
      select: "Lütfen elle seçin",
      copiedToast: "Panoya kopyalandı.",
      copyFailed: "Metin kopyalanamadı.",
      pauseSlider: "Animasyonu duraklat",
      playSlider: "Animasyonu sürdür",
    },
    es: {
      menuOpen: "Abrir navegación",
      menuClose: "Cerrar navegación",
      copied: "Copiado",
      select: "Selecciona el texto manualmente",
      copiedToast: "Copiado al portapapeles.",
      copyFailed: "No se pudo copiar el texto.",
      pauseSlider: "Pausar animación",
      playSlider: "Reanudar animación",
    },
    it: {
      menuOpen: "Apri navigazione",
      menuClose: "Chiudi navigazione",
      copied: "Copiato",
      select: "Seleziona il testo manualmente",
      copiedToast: "Copiato negli appunti.",
      copyFailed: "Impossibile copiare il testo.",
      pauseSlider: "Metti in pausa animazione",
      playSlider: "Riprendi animazione",
    },
    fr: {
      menuOpen: "Ouvrir le menu",
      menuClose: "Fermer le menu",
      copied: "Copié",
      select: "Sélectionnez le texte manuellement",
      copiedToast: "Copié dans le presse-papiers.",
      copyFailed: "Impossible de copier le texte.",
      pauseSlider: "Mettre l’animation en pause",
      playSlider: "Reprendre l’animation",
    },
    pt: {
      menuOpen: "Abrir o menu",
      menuClose: "Fechar o menu",
      copied: "Copiado",
      select: "Selecione o texto manualmente",
      copiedToast: "Copiado para a área de transferência.",
      copyFailed: "Não foi possível copiar o texto.",
      pauseSlider: "Pausar animação",
      playSlider: "Retomar animação",
    },
    pl: {
      menuOpen: "Otwórz menu",
      menuClose: "Zamknij menu",
      copied: "Skopiowano",
      select: "Zaznacz tekst ręcznie",
      copiedToast: "Skopiowano do schowka.",
      copyFailed: "Nie udało się skopiować tekstu.",
      pauseSlider: "Wstrzymaj animację",
      playSlider: "Wznów animację",
    },
    nl: {
      menuOpen: "Menu openen",
      menuClose: "Menu sluiten",
      copied: "Gekopieerd",
      select: "Selecteer de tekst handmatig",
      copiedToast: "Gekopieerd naar het klembord.",
      copyFailed: "De tekst kon niet worden gekopieerd.",
      pauseSlider: "Animatie pauzeren",
      playSlider: "Animatie hervatten",
    },
  }[locale] ?? {
    menuOpen: "Open navigation",
    menuClose: "Close navigation",
    copied: "Copied",
    select: "Please select manually",
    copiedToast: "Copied to the clipboard.",
    copyFailed: "Could not copy the text.",
    pauseSlider: "Pause animation",
    playSlider: "Resume animation",
  };

  const header = document.querySelector("[data-header]");
  const menuButton = document.querySelector("[data-menu-button]");
  const menu = document.querySelector("[data-menu]");
  const mobileViewport = window.matchMedia("(max-width: 1050px)");
  const copyButtons = [...document.querySelectorAll("[data-copy]")];
  let toast = document.querySelector("[data-toast]");
  let toastTimer = 0;
  let scrollFrame = 0;

  if (!toast && copyButtons.length) {
    toast = document.createElement("div");
    toast.className = "toast";
    toast.dataset.toast = "";
    toast.setAttribute("role", "status");
    toast.setAttribute("aria-live", "polite");
    toast.setAttribute("aria-atomic", "true");
    document.body.append(toast);
  }

  document.querySelectorAll("[data-current-year]").forEach((node) => {
    node.textContent = String(new Date().getFullYear());
  });

  const updateScrollUi = () => {
    scrollFrame = 0;
    header?.classList.toggle("is-scrolled", window.scrollY > 18);
  };

  const requestScrollUpdate = () => {
    if (!scrollFrame) {
      scrollFrame = window.requestAnimationFrame(updateScrollUi);
    }
  };

  if (header) {
    window.addEventListener("scroll", requestScrollUpdate, { passive: true });
    updateScrollUi();
  }

  const updateMenuAccessibility = () => {
    if (!menu || !menuButton) return;
    const hidden = mobileViewport.matches && menuButton.getAttribute("aria-expanded") !== "true";
    if (hidden && menu.contains(document.activeElement)) menuButton.focus();
    menu.inert = hidden;
    menu.toggleAttribute("inert", hidden);
    if (hidden) menu.setAttribute("aria-hidden", "true");
    else menu.removeAttribute("aria-hidden");
  };

  const closeMenu = ({ returnFocus = false } = {}) => {
    if (!menuButton || !menu) return;
    menuButton.setAttribute("aria-expanded", "false");
    const label = menuButton.querySelector(".sr-only");
    if (label) label.textContent = uiText.menuOpen;
    menu.classList.remove("is-open");
    document.body.classList.remove("menu-open");
    updateMenuAccessibility();
    if (returnFocus) menuButton.focus();
  };

  menuButton?.addEventListener("click", () => {
    const open = menuButton.getAttribute("aria-expanded") === "true";
    if (open) {
      closeMenu();
      return;
    }
    menuButton.setAttribute("aria-expanded", "true");
    const label = menuButton.querySelector(".sr-only");
    if (label) label.textContent = uiText.menuClose;
    menu?.classList.add("is-open");
    document.body.classList.add("menu-open");
    updateMenuAccessibility();
  });

  menu?.querySelectorAll("a").forEach((link) => {
    link.addEventListener("click", () => closeMenu());
  });

  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && menu?.classList.contains("is-open")) {
      closeMenu({ returnFocus: true });
    }
  });

  document.addEventListener("click", (event) => {
    if (menu?.classList.contains("is-open") && !menu.contains(event.target) && !menuButton?.contains(event.target)) {
      closeMenu();
    }
  });

  mobileViewport.addEventListener("change", () => closeMenu());
  closeMenu();

  // Open the linked help entry, including any enclosing guide sections.
  const revealGuideTarget = () => {
    let id;
    try { id = decodeURIComponent(window.location.hash.slice(1)); } catch { return; }
    const target = document.getElementById(id);
    let section = target?.closest('details.guide-detail');
    if (!section) return;
    while (section) {
      section.open = true;
      section = section.parentElement?.closest('details.guide-detail');
    }
    target.scrollIntoView();
  };
  window.addEventListener('hashchange', revealGuideTarget);
  revealGuideTarget();

  const showToast = (message) => {
    if (!toast) return;
    window.clearTimeout(toastTimer);
    toast.textContent = message;
    toast.classList.add("is-visible");
    toastTimer = window.setTimeout(() => toast.classList.remove("is-visible"), 2200);
  };

  const fallbackCopy = (text) => {
    const textarea = document.createElement("textarea");
    textarea.value = text;
    textarea.setAttribute("readonly", "");
    textarea.style.position = "fixed";
    textarea.style.opacity = "0";
    document.body.append(textarea);
    textarea.select();
    try {
      return document.execCommand("copy");
    } finally {
      textarea.remove();
    }
  };

  copyButtons.forEach((button) => {
    button.addEventListener("click", async () => {
      const source = document.getElementById(button.dataset.copy);
      if (!source) return;
      const text = source.textContent.trim();
      let copied = false;

      try {
        if (navigator.clipboard && window.isSecureContext) {
          await navigator.clipboard.writeText(text);
          copied = true;
        } else {
          copied = fallbackCopy(text);
        }
      } catch (_error) {
        try {
          copied = fallbackCopy(text);
        } catch (_fallbackError) {
          copied = false;
        }
      }

      const label = button.querySelector("[data-copy-label]");
      const oldLabel = label?.textContent;
      if (label) label.textContent = copied ? uiText.copied : uiText.select;
      showToast(copied ? uiText.copiedToast : uiText.copyFailed);
      window.setTimeout(() => {
        if (label && oldLabel) label.textContent = oldLabel;
      }, 1800);
    });
  });

  document.querySelectorAll(".faq-list details").forEach((details) => {
    details.addEventListener("toggle", () => {
      if (!details.open) return;
      document.querySelectorAll(".faq-list details[open]").forEach((other) => {
        if (other !== details) other.removeAttribute("open");
      });
    });
  });

  // Automatically align the homepage translation preview card with the active site language.
  const sample = document.querySelector("[data-translation-preview]");
  if (sample) {
    const samples = {
      en: { name: "English", greeting: "Hello", text: "It's good to have you here.", prefix: "Translated" },
      ru: { name: "Русский", greeting: "Привет", text: "Как хорошо, что ты здесь.", prefix: "Перевод" },
      uk: { name: "Українська", greeting: "Привіт", text: "Добре, що ти тут.", prefix: "Переклад" },
      tr: { name: "Türkçe", greeting: "Merhaba", text: "Burada olman çok güzel.", prefix: "Çeviri" },
      es: { name: "Español", greeting: "Hola", text: "Qué bien que estés aquí.", prefix: "Traducción" },
      it: { name: "Italiano", greeting: "Ciao", text: "È bello averti qui.", prefix: "Traduzione" },
      fr: { name: "Français", greeting: "Salut", text: "Ça fait plaisir de te voir.", prefix: "Traduction" },
      pt: { name: "Português", greeting: "Olá", text: "Que bom ter você aqui.", prefix: "Tradução" },
      pl: { name: "Polski", greeting: "Cześć", text: "Dobrze, że tu jesteś.", prefix: "Tłumaczenie" },
      nl: { name: "Nederlands", greeting: "Hallo", text: "Fijn dat je er bent.", prefix: "Vertaling" },
    };
    const selected = samples[locale];
    if (selected) {
      const label = sample.querySelector("[data-sample-label]");
      const text = sample.querySelector("[data-sample-text]");
      const greeting = sample.querySelector("[data-sample-greeting]");
      if (label) label.textContent = `${selected.prefix} · ${selected.name}`;
      if (text) {
        text.textContent = selected.text;
        text.lang = locale;
      }
      sample.querySelectorAll("[data-sample-code]").forEach((codeNode) => {
        codeNode.textContent = locale.toUpperCase();
      });
      if (greeting) {
        greeting.textContent = selected.greeting;
        greeting.lang = locale;
      }
    }
  }

  // Animated interactive hero schematic pipeline cycle.
  const schematic = document.querySelector("[data-hero-schematic]");
  if (schematic) {
    const schematicNodes = [...schematic.querySelectorAll("[data-schematic-step]")];
    const reducedSchematicMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const progressStops = ["25%", "50%", "75%", "100%"];
    let schematicIndex = 0;
    let schematicHover = false;
    let schematicTimer = 0;

    const setSchematicStep = (nextIndex) => {
      if (!schematicNodes.length) return;
      schematicIndex = (nextIndex + schematicNodes.length) % schematicNodes.length;
      schematicNodes.forEach((node, index) => {
        const active = index === schematicIndex;
        node.classList.toggle("is-active", active);
        node.setAttribute("aria-pressed", active ? "true" : "false");
      });
      schematic.style.setProperty("--schematic-progress", progressStops[schematicIndex] || "100%");
    };

    const syncSchematicTimer = () => {
      window.clearInterval(schematicTimer);
      if (!reducedSchematicMotion.matches && !schematicHover && schematicNodes.length > 1) {
        schematicTimer = window.setInterval(() => setSchematicStep(schematicIndex + 1), 1750);
      }
    };

    schematicNodes.forEach((node, index) => {
      node.addEventListener("click", () => {
        setSchematicStep(index);
        syncSchematicTimer();
      });
    });
    schematic.addEventListener("mouseenter", () => { schematicHover = true; syncSchematicTimer(); });
    schematic.addEventListener("mouseleave", () => { schematicHover = false; syncSchematicTimer(); });

    setSchematicStep(0);
    syncSchematicTimer();
  }

  // Interactive 6-feature homepage showcase slider (rendered in the active site language).
  const slider = document.querySelector("[data-showcase-slider]");
  if (slider) {
    const slides = [...slider.querySelectorAll("[data-slide]")];
    const tabs = [...slider.querySelectorAll("[data-slide-tab]")];
    const prevBtn = slider.querySelector("[data-slide-prev]");
    const nextBtn = slider.querySelector("[data-slide-next]");
    const toggleBtn = slider.querySelector("[data-slide-toggle]");
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    let activeIndex = 0;
    let manualPaused = reducedMotion.matches;
    let hovering = false;
    let timer = 0;
    let startX = null;

    const restartProgress = () => {
      tabs.forEach((tab, index) => {
        const bar = tab.querySelector(".showcase-tab-progress");
        if (!bar) return;
        bar.style.animation = "none";
        if (index === activeIndex && !manualPaused && !hovering && !reducedMotion.matches) {
          void bar.offsetWidth;
          bar.style.animation = "";
        }
      });
    };

    const showSlide = (nextIndex) => {
      activeIndex = (nextIndex + slides.length) % slides.length;
      slides.forEach((slide, index) => {
        const active = index === activeIndex;
        slide.hidden = !active;
        slide.classList.toggle("is-active", active);
      });
      tabs.forEach((tab, index) => {
        const active = index === activeIndex;
        tab.setAttribute("aria-selected", active ? "true" : "false");
        tab.tabIndex = active ? 0 : -1;
      });
      restartProgress();
    };

    const syncTimer = () => {
      window.clearInterval(timer);
      const paused = manualPaused || hovering || reducedMotion.matches;
      slider.classList.toggle("is-paused", paused);
      if (toggleBtn) {
        toggleBtn.setAttribute("aria-pressed", manualPaused ? "true" : "false");
        toggleBtn.setAttribute("aria-label", manualPaused ? uiText.playSlider : uiText.pauseSlider);
      }
      restartProgress();
      if (!paused && slides.length > 1) {
        timer = window.setInterval(() => showSlide(activeIndex + 1), 5500);
      }
    };

    tabs.forEach((tab, index) => {
      tab.addEventListener("click", () => {
        const alreadyOnSetup = index === 0 && activeIndex === 0;
        showSlide(index);
        syncTimer();
        if (alreadyOnSetup && typeof window.__linguoaiOpenDesktopModal === "function") {
          window.__linguoaiOpenDesktopModal();
        }
      });
      tab.addEventListener("keydown", (event) => {
        if (event.key === "ArrowRight") { event.preventDefault(); showSlide(activeIndex + 1); tabs[activeIndex]?.focus(); syncTimer(); }
        if (event.key === "ArrowLeft") { event.preventDefault(); showSlide(activeIndex - 1); tabs[activeIndex]?.focus(); syncTimer(); }
      });
    });
    prevBtn?.addEventListener("click", () => { showSlide(activeIndex - 1); syncTimer(); });
    nextBtn?.addEventListener("click", () => { showSlide(activeIndex + 1); syncTimer(); });
    toggleBtn?.addEventListener("click", () => { manualPaused = !manualPaused; syncTimer(); });
    slider.addEventListener("mouseenter", () => { hovering = true; syncTimer(); });
    slider.addEventListener("mouseleave", () => { hovering = false; syncTimer(); });
    slider.addEventListener("pointerdown", (event) => { startX = event.clientX; });
    slider.addEventListener("pointerup", (event) => {
      if (startX === null) return;
      const delta = event.clientX - startX;
      startX = null;
      if (Math.abs(delta) > 45) {
        showSlide(delta < 0 ? activeIndex + 1 : activeIndex - 1);
        syncTimer();
      }
    });

    showSlide(0);
    syncTimer();

    document.querySelectorAll("[data-slide-jump]").forEach((button) => {
      button.addEventListener("click", () => {
        const targetIndex = Number(button.dataset.slideJump);
        if (!Number.isFinite(targetIndex)) return;
        showSlide(targetIndex);
        syncTimer();
        slider.scrollIntoView({ behavior: reducedMotion.matches ? "auto" : "smooth", block: "nearest" });
      });
    });
  }

  // Web 3.0 pointer spotlight + subtle 3D rollover tilt and scroll-reveal animations.
  const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const finePointer = window.matchMedia("(pointer: fine)").matches;
  if (!prefersReducedMotion && finePointer) {
    document.querySelectorAll(".web3-glow-surface").forEach((surface) => {
      let frameId = 0;
      const maxTilt = surface.classList.contains("showcase-slider") || surface.classList.contains("download-modal") ? 1.1 : 3.2;
      surface.addEventListener("pointermove", (event) => {
        if (frameId) return;
        const { clientX, clientY } = event;
        frameId = window.requestAnimationFrame(() => {
          frameId = 0;
          const rect = surface.getBoundingClientRect();
          if (!rect.width || !rect.height) return;
          const px = Math.max(0, Math.min(1, (clientX - rect.left) / rect.width));
          const py = Math.max(0, Math.min(1, (clientY - rect.top) / rect.height));
          surface.classList.add("is-tilting");
          surface.style.setProperty("--mx", `${(px * 100).toFixed(1)}%`);
          surface.style.setProperty("--my", `${(py * 100).toFixed(1)}%`);
          surface.style.setProperty("--rx", `${((0.5 - py) * 2 * maxTilt).toFixed(2)}deg`);
          surface.style.setProperty("--ry", `${((px - 0.5) * 2 * maxTilt).toFixed(2)}deg`);
          surface.style.setProperty("--ty", "-3px");
        });
      }, { passive: true });
      surface.addEventListener("pointerleave", () => {
        window.cancelAnimationFrame(frameId);
        frameId = 0;
        surface.style.setProperty("--rx", "0deg");
        surface.style.setProperty("--ry", "0deg");
        surface.style.setProperty("--ty", "0px");
        surface.classList.remove("is-tilting");
      });
    });
  }

  // Tabbed package switchers (#downloads card + desktop download overlay).
  document.querySelectorAll("[data-download-tabs]").forEach((group) => {
    const groupTabs = [...group.querySelectorAll("[data-dl-tab]")];
    const groupPanels = [...group.querySelectorAll("[data-dl-panel]")];
    const activateTab = (name) => {
      groupTabs.forEach((tab) => {
        const active = tab.dataset.dlTab === name;
        tab.setAttribute("aria-selected", active ? "true" : "false");
        tab.tabIndex = active ? 0 : -1;
      });
      groupPanels.forEach((panel) => {
        const active = panel.dataset.dlPanel === name;
        panel.hidden = !active;
        panel.classList.toggle("is-active", active);
      });
    };
    groupTabs.forEach((tab, index) => {
      tab.addEventListener("click", () => activateTab(tab.dataset.dlTab));
      tab.addEventListener("keydown", (event) => {
        if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
        event.preventDefault();
        const nextIndex = (index + (event.key === "ArrowRight" ? 1 : -1) + groupTabs.length) % groupTabs.length;
        const nextTab = groupTabs[nextIndex];
        if (!nextTab) return;
        activateTab(nextTab.dataset.dlTab);
        nextTab.focus();
      });
    });
  });

  // Interactive Desktop download modal triggered by Downloads / Desktop tabs.
  const downloadModal = document.querySelector("[data-download-modal]");
  if (downloadModal) {
    let lastFocusedBeforeModal = null;
    const closeDownloadModal = () => {
      if (downloadModal.hidden) return;
      downloadModal.hidden = true;
      document.body.classList.remove("menu-open");
      if (lastFocusedBeforeModal && typeof lastFocusedBeforeModal.focus === "function") {
        lastFocusedBeforeModal.focus();
      }
      lastFocusedBeforeModal = null;
    };
    const openDownloadModal = () => {
      lastFocusedBeforeModal = document.activeElement;
      const windowsTab = downloadModal.querySelector('[data-dl-tab="windows"]');
      windowsTab?.click();
      downloadModal.hidden = false;
      closeMenu();
      downloadModal.querySelector("[data-download-close]")?.focus();
    };
    window.__linguoaiOpenDesktopModal = openDownloadModal;

    document.querySelectorAll("[data-desktop-download-open]").forEach((trigger) => {
      trigger.addEventListener("click", (event) => {
        event.preventDefault();
        openDownloadModal();
      });
    });
    downloadModal.querySelectorAll("[data-download-close]").forEach((btn) => {
      btn.addEventListener("click", () => closeDownloadModal());
    });
    downloadModal.addEventListener("click", (event) => {
      if (event.target === downloadModal) closeDownloadModal();
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && !downloadModal.hidden) closeDownloadModal();
    });
  }

  const revealTargets = [...document.querySelectorAll("[data-reveal]")];
  if (revealTargets.length) {
    const revealElementTree = (node) => {
      if (!node) return;
      if (node.hasAttribute?.("data-reveal")) node.classList.add("is-visible");
      node.querySelectorAll?.("[data-reveal]").forEach((child) => child.classList.add("is-visible"));
    };
    const revealNearViewport = () => {
      const cutoff = window.innerHeight * 1.15;
      revealTargets.forEach((node) => {
        if (node.classList.contains("is-visible")) return;
        if (node.getBoundingClientRect().top <= cutoff) {
          node.classList.add("is-visible");
        }
      });
    };
    if (prefersReducedMotion || typeof window.IntersectionObserver !== "function") {
      revealTargets.forEach((node) => node.classList.add("is-visible"));
    } else {
      const revealObserver = new IntersectionObserver((entries, observer) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          entry.target.classList.add("is-visible");
          observer.unobserve(entry.target);
        });
      }, { rootMargin: "0px 0px 140px 0px", threshold: 0.01 });
      revealTargets.forEach((node) => revealObserver.observe(node));
      revealNearViewport();
      if (window.location.hash.length > 1) {
        revealElementTree(document.getElementById(window.location.hash.slice(1)));
      }
      window.addEventListener("hashchange", () => {
        if (window.location.hash.length > 1) {
          revealElementTree(document.getElementById(window.location.hash.slice(1)));
        }
        revealNearViewport();
      });
      document.querySelectorAll('a[href*="#"]').forEach((anchor) => {
        anchor.addEventListener("click", () => {
          const href = anchor.getAttribute("href") || "";
          const hashIdx = href.indexOf("#");
          if (hashIdx >= 0) {
            const targetId = href.slice(hashIdx + 1);
            if (targetId) revealElementTree(document.getElementById(targetId));
          }
          window.requestAnimationFrame(revealNearViewport);
        });
      });
    }
  }

  // Direct launch on version Registerkarten hover-link + whole-card click.
  document.querySelectorAll("[data-version-tab]").forEach((tab) => {
    const targetCard = document.getElementById(tab.dataset.versionTab || "");
    if (!targetCard) return;
    const toggleHighlight = (active) => targetCard.classList.toggle("is-tab-linked", active);
    tab.addEventListener("mouseenter", () => toggleHighlight(true));
    tab.addEventListener("mouseleave", () => toggleHighlight(false));
    tab.addEventListener("focus", () => toggleHighlight(true));
    tab.addEventListener("blur", () => toggleHighlight(false));
  });

  document.querySelectorAll(".version-card[data-card-launch]").forEach((card) => {
    card.addEventListener("click", (event) => {
      if (event.target.closest("a, button, summary, input, select, label")) return;
      if (window.getSelection?.().toString()) return;
      const mode = card.dataset.cardLaunch;
      if (mode === "desktop" && typeof window.__linguoaiOpenDesktopModal === "function") {
        window.__linguoaiOpenDesktopModal();
        return;
      }
      const primaryLink = card.querySelector(".version-card-actions a.button[href]");
      if (primaryLink) {
        primaryLink.click();
      }
    });
  });

  // Interactive engine filtering + live search across all 38 language flag cards.
  document.querySelectorAll("[data-lang-catalog]").forEach((catalog) => {
    const buttons = [...catalog.querySelectorAll("[data-lang-filter]")];
    const cards = [...catalog.querySelectorAll("[data-engines]")];
    const searchInput = catalog.querySelector("[data-lang-search]");
    const countNode = catalog.querySelector("[data-lang-count]");
    const emptyNode = catalog.querySelector("[data-lang-empty]");
    const total = cards.length;
    if (!buttons.length || !total) return;

    const fold = (value) =>
      String(value || "")
        .normalize("NFKD")
        .replace(/[\u0300-\u036f]/g, "")
        .toLowerCase()
        .trim();

    let activeFilter = "all";
    const applyFilter = () => {
      const query = fold(searchInput?.value || "");
      let visible = 0;
      cards.forEach((card) => {
        const engines = (card.dataset.engines || "").split(/\s+/);
        const engineMatch = activeFilter === "all" || engines.includes(activeFilter);
        const haystack = fold(
          `${card.textContent || ""} ${card.dataset.nllb || ""} ${card.dataset.engines || ""}`
        );
        const searchMatch = !query || haystack.includes(query);
        const match = engineMatch && searchMatch;
        card.hidden = !match;
        if (match) visible += 1;
      });
      buttons.forEach((btn) => {
        btn.setAttribute("aria-pressed", btn.dataset.langFilter === activeFilter ? "true" : "false");
      });
      if (countNode) {
        countNode.textContent = `${visible} / ${total}`;
      }
      if (emptyNode) {
        emptyNode.hidden = visible > 0;
      }
    };

    buttons.forEach((btn) => {
      btn.addEventListener("click", () => {
        activeFilter = btn.dataset.langFilter || "all";
        applyFilter();
      });
    });
    if (searchInput) {
      searchInput.addEventListener("input", applyFilter);
    }
  });

  // One-click clipboard copy for FLORES-200 / NLLB code chips.
  document.querySelectorAll("[data-copy-value]").forEach((chip) => {
    chip.addEventListener("click", async () => {
      const value = chip.dataset.copyValue || "";
      if (!value) return;
      try {
        await navigator.clipboard?.writeText(value);
      } catch (_copyError) {
        // Fallback still toggles visual confirmation if clipboard API is restricted.
      }
      chip.classList.add("is-copied");
      window.setTimeout(() => chip.classList.remove("is-copied"), 1300);
    });
  });
})();
