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

  // Bidirectional sync callback set if the showcase slider is present on the page.
  let syncShowcaseLanguage = null;

  // An illustrative text example; it makes no audio or translation API request.
  const sample = document.querySelector('[data-translation-preview]');
  let syncHeroLanguage = null;
  if (sample) {
    const samples = {
      en: {name: 'English', greeting: 'Hello', text: "It's good to have you here."},
      es: {name: 'Español', greeting: 'Hola', text: 'Qué bien que estés aquí.'},
      fr: {name: 'Français', greeting: 'Salut', text: 'Ça fait plaisir de te voir.'},
      ru: {name: 'Русский', greeting: 'Привет', text: 'Как хорошо, что ты здесь.'},
      uk: {name: 'Українська', greeting: 'Привіт', text: 'Добре, що ти тут.'},
    };
    const label = sample.querySelector('[data-sample-label]');
    const prefix = label.textContent.split(' · ')[0];
    const text = sample.querySelector('[data-sample-text]');
    const code = sample.querySelector('[data-sample-code]');
    const greeting = sample.querySelector('[data-sample-greeting]');
    const result = sample.querySelector('[data-sample-result]');
    const controls = sample.querySelector('.sample-languages');
    const updateSample = (lang, announce = true) => {
      const selected = samples[lang];
      if (!selected) return;
      label.textContent = prefix + ' · ' + selected.name;
      text.textContent = selected.text;
      text.lang = lang;
      code.textContent = lang.toUpperCase();
      greeting.textContent = selected.greeting;
      greeting.lang = lang;
      if (announce) { result.lang = lang; result.textContent = selected.text; }
    };
    syncHeroLanguage = (lang) => {
      const radio = controls.querySelector(`input[name="sample-language"][value="${lang}"]`);
      if (!radio) return;
      radio.checked = true;
      updateSample(lang, false);
    };
    controls.addEventListener('change', (event) => {
      if (event.target.matches('input[name="sample-language"]')) {
        updateSample(event.target.value);
        syncShowcaseLanguage?.(event.target.value, false);
      }
    });
    window.addEventListener('pageshow', () => updateSample(controls.querySelector('input:checked').value, false));
    controls.hidden = false;
  }

  /* LINGUOAI-SLIDER-LOCALES-START */
  const SLIDER_LOCALES = {"de":{"name":"Deutsch","tabs":["01 · Profi-Setup & Updates","02 · Spracherkennung & SRT","03 · Übersetzen & Vertonen","04 · Grafik-Lernhilfe","05 · Fakten-PDF (Text)","06 · Desktop, Colab & Studio"],"kickers":["01 · Profi-Setup & Auto-Updates","02 · Spracherkennung & Batch-Ordner","03 · KI-Übersetzung & Neuvertonung","04 · Mit Grafiken & Animation","05 · Nur Text-Zusammenfassung","06 · Desktop, Colab & Video Studio"],"titles":["1-Klick-Installer & automatische Updates","SRT übernehmen oder lokal transkribieren","Übersetzen & synchron neu vertonen","A4-PDF mit Diagrammen & interaktiver Animation","Nur die wichtigsten Fakten ohne Ballast","Lokal am PC arbeiten – oder direkt im Browser"],"descs":["Das Windows Profi-Setup installiert Python 3.11, FFmpeg, wählbare KI-Module, API-Schlüssel und Verknüpfungen vollautomatisch. Beim Start über start.bat lädt der Updater neue Versionen geprüft nach.","Nutzt vorhandene SRT-Dateien zeitgenau oder transkribiert Einzelvideos und ganze Ordner lokal mit Whisper, Parakeet v3 (CPU, 25 europäische Sprachen) oder primeline Deutsch.","Übersetzt mit Gemini, DeepL, Google Translate oder lokalem NLLB-200 und erzeugt eine zeitlich abgestimmte Sprachspur über Edge TTS, gTTS, Google Cloud TTS, Chatterbox oder Piper.","Per Haken entstehen in deiner Zielsprache ein strukturiertes A4-PDF mit Ablaufdiagramm und Schrittkarten sowie eine offline nutzbare HTML-Animation mit Lernkarten und Quiz.","Verdichtetes Fakten-PDF mit Zeitmarken, Definitionen, Kennzahlen, Kernregeln und Selbsttest-Fragen. Mit Gemini greift der strenge Fakten-Prompt, ohne API-Schlüssel die lokale Auswertung.","Bevorzugt offline und datensparsam in der lokalen Desktop-App arbeiten – alternativ ohne Installation in Google Colab oder über das geschützte Video Studio im Browser."],"chips":["Profi-Setup (.exe) · Python 3.11 + FFmpeg · Auto-Update ✓","SRT 00:00:04 · Schön, dass du da bist.","Zielsprache Deutsch · „Schön, dass du da bist.“","Zielsprache DE · summary.pdf + summary.html","Fakten-PDF · Kernfakten, Definitionen & Selbsttest","Desktop (Empfohlen) · Google Colab · Video Studio"],"huds":["1-Klick-Setup & Updater","Whisper · Parakeet v3 · Batch","DE · Audio-Sync","Grafik & HTML-Animation","Fakten-Destillat · Offline-Fallback","Windows & Linux · Cloud-Optionen"]},"en":{"name":"English","tabs":["01 · Pro Setup & Updates","02 · Speech & SRT","03 · Translate & Dub","04 · Visual Study Aid","05 · Facts PDF (Text)","06 · Desktop, Colab & Studio"],"kickers":["01 · Pro Setup & Auto-Updates","02 · Speech Recognition & Batch Folders","03 · AI Translation & Voice Dubbing","04 · With Graphics & Animation","05 · Text-Only Summary","06 · Desktop, Colab & Video Studio"],"titles":["1-Click Installer & Automatic Updates","Import SRT or transcribe locally","Translate & dub in perfect sync","A4 PDF with diagrams & interactive animation","Only the essential facts, zero fluff","Work locally on your PC — or directly in the browser"],"descs":["The Windows Pro Setup automatically installs Python 3.11, FFmpeg, selectable AI modules, API keys, and shortcuts. Launching via start.bat verifies and applies new releases automatically.","Imports existing SRT subtitles with exact timestamps or transcribes single videos and whole folders locally using Whisper, Parakeet v3 (CPU, 25 European languages), or primeline German.","Translates via Gemini, DeepL, Google Translate, or local NLLB-200 and synthesizes time-aligned speech with Edge TTS, gTTS, Google Cloud TTS, Chatterbox, or Piper.","One checkbox builds a structured A4 PDF in your target language complete with flow diagram and step cards, plus a clickable offline HTML animation with flashcards and quiz.","Dense facts PDF containing timestamps, definitions, key numbers, core rules, and self-test questions. Uses the strict fact prompt with Gemini or deterministic offline extraction without an API key.","Work offline with full privacy in the local desktop app — or run in the cloud with zero setup in Google Colab or the hosted Video Studio."],"chips":["Pro Setup (.exe) · Python 3.11 + FFmpeg · Auto-Update ✓","SRT 00:00:04 · It's good to have you here.","Target English · “It's good to have you here.”","Target EN · summary.pdf + summary.html","Facts PDF · Key Facts, Definitions & Self-Test","Desktop (Recommended) · Google Colab · Video Studio"],"huds":["1-Click Setup & Updater","Whisper · Parakeet v3 · Batch","EN · Audio Sync","Graphics & HTML Animation","Facts Distillate · Offline Fallback","Windows & Linux · Cloud options"]},"ru":{"name":"Русский","tabs":["01 · Pro-установка и обновления","02 · Речь и SRT","03 · Перевод и озвучка","04 · Графический конспект","05 · PDF-факты (текст)","06 · ПК, Colab и Студия"],"kickers":["01 · Pro-установка и автообновления","02 · Распознавание речи и пакеты папок","03 · ИИ-перевод и озвучка","04 · Со схемами и анимацией","05 · Только текстовый конспект","06 · ПК, Colab и Video Studio"],"titles":["Установка в 1 клик и автообновления","Импорт SRT или локальная транскрибация","Перевод и точная озвучка","PDF A4 со схемами и интерактивной анимацией","Только главные факты без «воды»","Работайте локально на ПК — или прямо в браузере"],"descs":["Мастер Windows Pro автоматически устанавливает Python 3.11, FFmpeg, модули ИИ, ключи API и ярлыки. При запуске через start.bat встроенный апдейтер сам проверяет обновления.","Точно переносит готовые субтитры SRT или локально транскрибирует отдельные видео и целые папки с помощью Whisper, Parakeet v3 (CPU, 25 европейских языков) или primeline для немецкого.","Переводит через Gemini, DeepL, Google Translate или локальную NLLB-200 и синтезирует синхронную речь через Edge TTS, gTTS, Google Cloud TTS, Chatterbox или Piper.","Один флажок создаёт в выбранном языке структурированный PDF A4 со схемой, карточками шагов и автономную HTML-анимацию с карточками и тестом.","Ёмкий PDF с фактами, тайм-кодами, определениями, цифрами, правилами и вопросами самопроверки. С ключом Gemini работает строгий промпт фактов, без API-ключа — локальный анализ.","Работайте офлайн и с максимальной приватностью в настольном приложении — или запускайте без установки в Google Colab и Video Studio."],"chips":["Мастер установки (.exe) · Python 3.11 + FFmpeg · Автообновление ✓","SRT 00:00:04 · Как хорошо, что ты здесь.","Целевой Русский · «Как хорошо, что ты здесь.»","Целевой RU · summary.pdf + summary.html","PDF фактов · Суть, определения и самопроверка","ПК (рекомендуется) · Google Colab · Video Studio"],"huds":["1-клик установка и апдейтер","Whisper · Parakeet v3 · Пакетно","RU · Аудиосинхронизация","Схемы и HTML-анимация","Конспект фактов · Офлайн-резерв","Windows и Linux · Облачные опции"]},"uk":{"name":"Українська","tabs":["01 · Pro-інсталятор і оновлення","02 · Мовлення і SRT","03 · Переклад і озвучення","04 · Графічний конспект","05 · PDF-факти (текст)","06 · ПК, Colab і Студія"],"kickers":["01 · Pro-інсталятор і автооновлення","02 · Розпізнавання мовлення і теки","03 · ШІ-переклад і озвучення","04 · Із графікою та анімацією","05 · Лише текстовий конспект","06 · ПК, Colab і Video Studio"],"titles":["Інсталятор в 1 клік і автооновлення","Імпорт SRT або локальне розпізнавання","Переклад і точне озвучення","PDF A4 зі схемами й інтерактивною анімацією","Лише головні факти без зайвого","Працюйте локально на ПК — або просто в браузері"],"descs":["Інсталятор Windows Pro автоматично встановлює Python 3.11, FFmpeg, модулі ШІ, ключі API та ярлики. Під час запуску через start.bat система сама перевіряє оновлення.","Точно бере наявні субтитри SRT або локально транскрибує окремі відео й цілі теки за допомогою Whisper, Parakeet v3 (CPU, 25 європейських мов) чи primeline.","Перекладає через Gemini, DeepL, Google Translate чи локальну NLLB-200 і створює синхронну озвучку за допомогою Edge TTS, gTTS, Google Cloud TTS, Chatterbox або Piper.","Один прапорець створює цільовою мовою структурований PDF A4 зі схемою процесу, картками кроків та автономну HTML-анімацію з флеш-картками і тестом.","Стислий PDF з фактами, часовими мітками, визначеннями, цифрами, правилами та питаннями для самоперевірки. Із Gemini діє суворий промпт фактів, без API-ключа — локальний розбір.","Працюйте офлайн із повною приватністю в настільному застосунку — або без встановлення в Google Colab чи Video Studio."],"chips":["Інсталятор (.exe) · Python 3.11 + FFmpeg · Автооновлення ✓","SRT 00:00:04 · Добре, що ти тут.","Цільова Українська · «Добре, що ти тут.»","Цільова UK · summary.pdf + summary.html","PDF фактів · Ключові факти, визначення й тест","ПК (рекомендовано) · Google Colab · Video Studio"],"huds":["1-клік інсталятор і оновлювач","Whisper · Parakeet v3 · Пакетно","UK · Аудіосинхронізація","Графіка й HTML-анімація","Конспект фактів · Офлайн-резерв","Windows і Linux · Хмарні опції"]},"tr":{"name":"Türkçe","tabs":["01 · Pro Kurulum ve Güncelleme","02 · Konuşma ve SRT","03 · Çeviri ve Seslendirme","04 · Görsel Çalışma Özeti","05 · Gerçekler PDF (Metin)","06 · Masaüstü, Colab ve Studio"],"kickers":["01 · Pro Kurulum ve Otomatik Güncelleme","02 · Konuşma Tanıma ve Toplu Klasörler","03 · Yapay Zekâ Çevirisi ve Seslendirme","04 · Grafik ve Animasyonlu","05 · Yalnızca Metin Özeti","06 · Masaüstü, Colab ve Video Studio"],"titles":["Tek Tıkla Kurulum ve Otomatik Güncellemeler","SRT içe aktar veya yerelde metne dök","Çevir ve senkronize seslendir","Diyagramlı ve etkileşimli animasyonlu A4 PDF","Gereksiz ayrıntılar olmadan yalnızca temel gerçekler","Bilgisayarınızda yerel çalışın — veya doğrudan tarayıcıda kullanın"],"descs":["Windows Pro Kurulumu Python 3.11, FFmpeg, seçilebilir yapay zekâ modüllerini, API anahtarlarını ve kısayolları otomatik kurar. start.bat açılışında güncellemeler doğrulanır.","Mevcut SRT altyazılarını tam zamanlamasıyla kullanır veya videoları ve klasörleri Whisper, Parakeet v3 (CPU, 25 Avrupa dili) ya da primeline ile yerel olarak metne döker.","Gemini, DeepL, Google Translate veya yerel NLLB-200 ile çevirir; Edge TTS, gTTS, Google Cloud TTS, Chatterbox ya da Piper ile zaman uyumlu ses oluşturur.","Tek onayla hedef dilinizde akış diyagramlı ve adım kartlı yapılandırılmış A4 PDF ile bilgi kartları ve test içeren çevrimdışı HTML animasyonu oluşturulur.","Zaman damgaları, tanımlar, temel veriler, ana kurallar ve test soruları içeren yoğun gerçekler PDF’i. Gemini ile katı gerçek istemini, API anahtarı olmadan yerel analizi kullanır.","Masaüstü uygulamasıyla çevrimdışı ve gizlilik odaklı çalışın — veya kurulum olmadan Google Colab ya da Video Studio ile tarayıcıda çalıştırın."],"chips":["Pro Kurulum (.exe) · Python 3.11 + FFmpeg · Otomatik Güncelleme ✓","SRT 00:00:04 · Burada olman çok güzel.","Hedef Türkçe · “Burada olman çok güzel.”","Hedef TR · summary.pdf + summary.html","Gerçekler PDF · Temel Gerçekler, Tanımlar ve Test","Masaüstü (Önerilen) · Google Colab · Video Studio"],"huds":["Tek Tık Kurulum ve Güncelleyici","Whisper · Parakeet v3 · Toplu","TR · Ses Senkronu","Grafik ve HTML Animasyon","Gerçek Özeti · Çevrimdışı Yedek","Windows ve Linux · Bulut seçenekleri"]},"es":{"name":"Español","tabs":["01 · Instalador Pro y Updates","02 · Voz y SRT","03 · Traducir y doblar","04 · Resumen visual","05 · PDF de hechos (Texto)","06 · Escritorio, Colab y Studio"],"kickers":["01 · Instalador Pro y actualizaciones automáticas","02 · Reconocimiento de voz y carpetas por lotes","03 · Traducción con IA y doblaje","04 · Con gráficos y animación","05 · Resumen solo texto","06 · Escritorio, Colab y Video Studio"],"titles":["Instalador en 1 clic y actualizaciones automáticas","Importar SRT o transcribir localmente","Traduce y dobla sincronizado","PDF A4 con diagramas y animación interactiva","Solo los hechos clave sin relleno","Trabaja en tu PC local — o directamente en el navegador"],"descs":["El instalador Windows Pro configura Python 3.11, FFmpeg, módulos de IA opcionales, claves API y accesos directos automáticamente. Al abrir start.bat comprueba nuevas versiones.","Usa subtítulos SRT existentes con marcas exactas o transcribe vídeos y carpetas enteras localmente con Whisper, Parakeet v3 (CPU, 25 idiomas europeos) o primeline.","Traduce con Gemini, DeepL, Google Translate o NLLB-200 local y genera una pista de voz sincronizada mediante Edge TTS, gTTS, Google Cloud TTS, Chatterbox o Piper.","Con una casilla genera en tu idioma destino un PDF A4 estructurado con diagrama de flujo y tarjetas de pasos, además de una animación HTML sin conexión con fichas y test.","PDF denso de hechos con marcas de tiempo, definiciones, cifras clave, reglas y autoevaluación. Usa el prompt estricto con Gemini o extracción local sin clave API.","Trabaja sin conexión y con privacidad total en la app de escritorio — o sin instalar nada en Google Colab o Video Studio."],"chips":["Instalador Pro (.exe) · Python 3.11 + FFmpeg · Auto-Update ✓","SRT 00:00:04 · Qué bien que estés aquí.","Destino Español · «Qué bien que estés aquí.»","Destino ES · summary.pdf + summary.html","PDF de hechos · Claves, definiciones y autoevaluación","Escritorio (Recomendado) · Google Colab · Video Studio"],"huds":["Setup en 1 clic y actualizador","Whisper · Parakeet v3 · Lotes","ES · Sincronización","Gráficos y animación HTML","Destilado de hechos · Respaldo offline","Windows y Linux · Opciones en la nube"]},"it":{"name":"Italiano","tabs":["01 · Setup Pro e aggiornamenti","02 · Voce e SRT","03 · Traduci e doppia","04 · Guida visiva allo studio","05 · PDF fatti (Testo)","06 · Desktop, Colab e Studio"],"kickers":["01 · Setup Pro e aggiornamenti automatici","02 · Riconoscimento vocale e cartelle batch","03 · Traduzione IA e doppiaggio","04 · Con grafici e animazione","05 · Riepilogo solo testo","06 · Desktop, Colab e Video Studio"],"titles":["Installer con 1 clic e aggiornamenti automatici","Importa SRT o trascrivi in locale","Traduci e doppia in sincrono","PDF A4 con diagrammi e animazione interattiva","Solo i fatti essenziali senza fronzoli","Lavora localmente sul tuo PC — oppure direttamente nel browser"],"descs":["Il Setup Pro per Windows installa Python 3.11, FFmpeg, moduli IA opzionali, chiavi API e collegamenti in automatico. All’avvio tramite start.bat verifica e scarica gli aggiornamenti.","Usa i sottotitoli SRT esistenti al millisecondo o trascrive video singoli e intere cartelle in locale con Whisper, Parakeet v3 (CPU, 25 lingue europee) o primeline.","Traduce con Gemini, DeepL, Google Translate o NLLB-200 locale e genera una traccia vocale sincronizzata tramite Edge TTS, gTTS, Google Cloud TTS, Chatterbox o Piper.","Con una spunta crea nella lingua di destinazione un PDF A4 strutturato con diagramma di flusso e schede passo-passo, più un’animazione HTML offline con flashcard e quiz.","PDF sintetico di fatti con timestamp, definizioni, numeri chiave, regole e domande di autoverifica. Usa il prompt rigoroso con Gemini o analisi locale offline senza chiave API.","Lavora offline in totale privacy nell’app desktop — oppure senza installazione nel browser con Google Colab o Video Studio."],"chips":["Setup Pro (.exe) · Python 3.11 + FFmpeg · Auto-Update ✓","SRT 00:00:04 · È bello averti qui.","Destinazione Italiano · «È bello averti qui.»","Destinazione IT · summary.pdf + summary.html","PDF fatti · Fatti chiave, definizioni e quiz","Desktop (Consigliato) · Google Colab · Video Studio"],"huds":["Setup 1-clic e updater","Whisper · Parakeet v3 · Batch","IT · Sync Audio","Grafici e animazione HTML","Distillato di fatti · Fallback offline","Windows e Linux · Opzioni cloud"]},"fr":{"name":"Français","tabs":["01 · Setup Pro & mises à jour","02 · Voix et SRT","03 · Traduire et doubler","04 · Fiche visuelle","05 · PDF factuel (Texte)","06 · Bureau, Colab et Studio"],"kickers":["01 · Installateur Pro et mises à jour auto","02 · Reconnaissance vocale et dossiers batch","03 · Traduction IA et doublage vocal","04 · Avec graphiques et animation","05 · Résumé texte seul","06 · Bureau, Colab et Video Studio"],"titles":["Installateur en 1 clic et mises à jour automatiques","Importer SRT ou transcrire en local","Traduire et doubler en synchro","PDF A4 avec diagrammes et animation interactive","Uniquement les faits essentiels sans superflu","Travaillez en local sur votre PC — ou directement dans le navigateur"],"descs":["L’installateur Windows Pro installe Python 3.11, FFmpeg, modules IA, clés API et raccourcis automatiquement. Au lancement via start.bat, les mises à jour sont vérifiées et téléchargées.","Reprend vos sous-titres SRT existants avec minutage exact ou transcrit des vidéos et dossiers complets en local via Whisper, Parakeet v3 (CPU, 25 langues européennes) ou primeline.","Traduit via Gemini, DeepL, Google Translate ou NLLB-200 local et génère une piste vocale synchronisée avec Edge TTS, gTTS, Google Cloud TTS, Chatterbox ou Piper.","Une case à cocher génère dans la langue cible un PDF A4 structuré avec schéma de flux et cartes d’étapes, plus une animation HTML hors ligne avec fiches et quiz.","PDF factuel condensé avec repères temporels, définitions, chiffres clés, règles et questions d’auto-évaluation. Utilise le prompt strict avec Gemini ou l’extraction hors ligne sans clé API.","Travaillez hors ligne en toute confidentialité dans l’app bureau — ou sans installation dans Google Colab et Video Studio."],"chips":["Installateur Pro (.exe) · Python 3.11 + FFmpeg · Mise à jour ✓","SRT 00:00:04 · Ça fait plaisir de te voir.","Cible Français · « Ça fait plaisir de te voir. »","Cible FR · summary.pdf + summary.html","PDF factuel · Faits clés, définitions et quiz","Bureau (Recommandé) · Google Colab · Video Studio"],"huds":["Setup 1 clic et mise à jour","Whisper · Parakeet v3 · Batch","FR · Synchro audio","Graphiques et animation HTML","Condensé factuel · Mode hors ligne","Windows et Linux · Options cloud"]},"pt":{"name":"Português","tabs":["01 · Setup Pro e atualizações","02 · Voz e SRT","03 · Traduzir e dobrar","04 · Resumo visual","05 · PDF factos (Texto)","06 · Desktop, Colab e Studio"],"kickers":["01 · Setup Pro e atualizações automáticas","02 · Reconhecimento de voz e pastas em lote","03 · Tradução IA e dobragem","04 · Com gráficos e animação","05 · Resumo apenas texto","06 · Desktop, Colab e Video Studio"],"titles":["Instalador em 1 clique e atualizações automáticas","Importar SRT ou transcrever localmente","Traduzir e dobrar em sincronia","PDF A4 com diagramas e animação interativa","Apenas os factos essenciais sem enchimento","Trabalhe localmente no PC — ou diretamente no navegador"],"descs":["O Setup Pro para Windows instala Python 3.11, FFmpeg, módulos de IA, chaves API e atalhos automaticamente. Ao abrir via start.bat, o atualizador verifica novas versões.","Usa ficheiros SRT existentes com temporização exata ou transcreve vídeos e pastas inteiras localmente com Whisper, Parakeet v3 (CPU, 25 idiomas europeus) ou primeline.","Traduz com Gemini, DeepL, Google Translate ou NLLB-200 local e gera faixa de voz sincronizada através do Edge TTS, gTTS, Google Cloud TTS, Chatterbox ou Piper.","Uma caixa de seleção cria no seu idioma de destino um PDF A4 estruturado com fluxograma e cartões de passos, além de uma animação HTML offline com cartões e questionário.","PDF condensado de factos com marcas temporais, definições, métricas, regras e questões de autoteste. Usa o prompt rigoroso com Gemini ou análise offline sem chave API.","Trabalhe offline com total privacidade na app de ambiente de trabalho — ou sem instalação no Google Colab ou Video Studio."],"chips":["Setup Pro (.exe) · Python 3.11 + FFmpeg · Atualização auto ✓","SRT 00:00:04 · Que bom ter você aqui.","Destino Português · “Que bom ter você aqui.”","Destino PT · summary.pdf + summary.html","PDF de factos · Factos-chave, definições e teste","Desktop (Recomendado) · Google Colab · Video Studio"],"huds":["Setup 1 clique e atualizador","Whisper · Parakeet v3 · Lote","PT · Sincronia Áudio","Gráficos e animação HTML","Destilado de factos · Offline automático","Windows e Linux · Opções na nuvem"]},"pl":{"name":"Polski","tabs":["01 · Instalator Pro i aktualizacje","02 · Mowa i SRT","03 · Tłumacz i dubbinguj","04 · Pomoc graficzna","05 · Fakty PDF (Tekst)","06 · Komputer, Colab i Studio"],"kickers":["01 · Instalator Pro i autoaktualizacje","02 · Rozpoznawanie mowy i foldery wsadowe","03 · Tłumaczenie AI i dubbing","04 · Z grafiką i animacją","05 · Tylko tekstowe podsumowanie","06 · Komputer, Colab i Video Studio"],"titles":["Instalator 1 kliknięciem i automatyczne aktualizacje","Importuj SRT lub transkrybuj lokalnie","Tłumacz i dubbinguj w synchronii","PDF A4 z diagramami i interaktywną animacją","Tylko najważniejsze fakty bez lania wody","Pracuj lokalnie na PC — lub bezpośrednio w przeglądarce"],"descs":["Instalator Windows Pro automatycznie konfiguruje Python 3.11, FFmpeg, moduły AI, klucze API i skróty. Przy starcie przez start.bat program sam sprawdza i pobiera aktualizacje.","Wykorzystuje istniejące napisy SRT co do sekundy lub lokalnie transkrybuje filmy i całe foldery przez Whisper, Parakeet v3 (CPU, 25 języków europejskich) albo primeline.","Tłumaczy przez Gemini, DeepL, Google Translate lub lokalny NLLB-200 i generuje zsynchronizowaną ścieżkę głosową przez Edge TTS, gTTS, Google Cloud TTS, Chatterbox albo Piper.","Jedno pole wyboru generuje w języku docelowym uporządkowany PDF A4 z diagramem i kartami kroków oraz klikalną animację HTML offline z fiszkami i quizem.","Zwięzły PDF z faktami, znacznikami czasu, definicjami, liczbami, regułami i testem. Z Gemini używa ścisłego promptu faktów, a bez klucza API działa analiza offline.","Pracuj offline z pełną prywatnością w aplikacji desktopowej — lub bez instalacji w przeglądarce przez Google Colab albo Video Studio."],"chips":["Instalator Pro (.exe) · Python 3.11 + FFmpeg · Auto-Update ✓","SRT 00:00:04 · Dobrze, że tu jesteś.","Cel Polski · „Dobrze, że tu jesteś.”","Język docelowy PL · summary.pdf + summary.html","PDF faktów · Kluczowe fakty, definicje i test","Komputer (Zalecane) · Google Colab · Video Studio"],"huds":["Setup 1-klik i aktualizator","Whisper · Parakeet v3 · Wsadowo","PL · Synchro audio","Grafika i animacja HTML","Destylat faktów · Tryb offline","Windows i Linux · Opcje chmurowe"]},"nl":{"name":"Nederlands","tabs":["01 · Pro Setup en updates","02 · Spraak en SRT","03 · Vertalen en inspreken","04 · Visuele studiehulp","05 · Feiten-PDF (Tekst)","06 · Desktop, Colab en Studio"],"kickers":["01 · Pro Setup en auto-updates","02 · Spraakherkenning en batchmappen","03 · AI-vertaling en nasynchronisatie","04 · Met grafieken en animatie","05 · Alleen tekstsamenvatting","06 · Desktop, Colab en Video Studio"],"titles":["1-klik-installer en automatische updates","SRT importeren of lokaal transcriberen","Vertalen en synchroon inspreken","A4-PDF met diagrammen en interactieve animatie","Alleen de belangrijkste feiten zonder ballast","Werk lokaal op je pc — of direct in de browser"],"descs":["De Windows Pro Setup installeert automatisch Python 3.11, FFmpeg, AI-modules, API-sleutels en snelkoppelingen. Bij starten via start.bat haalt de updater nieuwe versies gecontroleerd binnen.","Gebruikt bestaande SRT-ondertiteling exact op tijdscode of transcribeert video’s en hele mappen lokaal met Whisper, Parakeet v3 (CPU, 25 Europese talen) of primeline.","Vertaalt via Gemini, DeepL, Google Translate of lokaal NLLB-200 en maakt een getimede spraaktrack met Edge TTS, gTTS, Google Cloud TTS, Chatterbox of Piper.","Eén vinkje maakt in jouw doeltaal een gestructureerde A4-PDF met stroomdiagram en stappenkaarten én een offline HTML-animatie met flitskaarten en quiz.","Compact feiten-PDF met tijdstempels, definities, kerngetallen, regels en zelftestvragen. Gebruikt de strikte feitenprompt met Gemini of lokale offline-analyse zonder API-sleutel.","Werk bij voorkeur offline en privacyvriendelijk in de desktop-app — of zonder installatie via Google Colab of de Video Studio in je browser."],"chips":["Pro Setup (.exe) · Python 3.11 + FFmpeg · Auto-Update ✓","SRT 00:00:04 · Fijn dat je er bent.","Doeltaal Nederlands · ‘Fijn dat je er bent.’","Doeltaal NL · summary.pdf + summary.html","Feiten-PDF · Kernfeiten, definities & zelftest","Desktop (Aanbevolen) · Google Colab · Video Studio"],"huds":["1-klik setup en updater","Whisper · Parakeet v3 · Batch","NL · Audiosync","Grafieken en HTML-animatie","Feitendestillaat · Offline-fallback","Windows & Linux · Cloudopties"]}};
  /* LINGUOAI-SLIDER-LOCALES-END */

  // Interactive 6-feature homepage showcase slider aligned to target language.
  const slider = document.querySelector("[data-showcase-slider]");
  if (slider) {
    const slides = [...slider.querySelectorAll("[data-slide]")];
    const tabs = [...slider.querySelectorAll("[data-slide-tab]")];
    const langButtons = [...slider.querySelectorAll("[data-slider-lang]")];
    const langBadge = slider.querySelector("[data-slider-lang-name]");
    const prevBtn = slider.querySelector("[data-slide-prev]");
    const nextBtn = slider.querySelector("[data-slide-next]");
    const toggleBtn = slider.querySelector("[data-slide-toggle]");
    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    let activeIndex = 0;
    let manualPaused = reducedMotion.matches;
    let hovering = false;
    let timer = 0;
    let startX = null;

    const setField = (attr, idx, value, lang) => {
      const node = slider.querySelector(`[${attr}="${idx}"]`);
      if (!node || typeof value !== "string") return;
      node.textContent = value;
      if (lang) node.lang = lang;
    };

    const applySliderLanguage = (lang, alsoSyncHero = true) => {
      const pack = SLIDER_LOCALES[lang];
      langButtons.forEach((button) => {
        const isCurrent = button.dataset.sliderLang === lang;
        button.setAttribute("aria-pressed", isCurrent ? "true" : "false");
      });
      if (langBadge && pack?.name) {
        langBadge.textContent = pack.name;
      }
      if (pack) {
        for (let i = 0; i < slides.length; i += 1) {
          setField("data-slide-tab-label", i, pack.tabs?.[i], lang);
          setField("data-slide-kicker", i, pack.kickers?.[i], lang);
          setField("data-slide-title", i, pack.titles?.[i], lang);
          setField("data-slide-desc", i, pack.descs?.[i], lang);
          setField("data-slide-chip", i, pack.chips?.[i], lang);
          setField("data-slide-hud", i, pack.huds?.[i], lang);
        }
      }
      if (alsoSyncHero) syncHeroLanguage?.(lang);
    };

    syncShowcaseLanguage = applySliderLanguage;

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

    langButtons.forEach((button) => {
      button.addEventListener("click", () => {
        applySliderLanguage(button.dataset.sliderLang, true);
        syncTimer();
      });
    });

    tabs.forEach((tab, index) => {
      tab.addEventListener("click", () => { showSlide(index); syncTimer(); });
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

    applySliderLanguage(SLIDER_LOCALES[locale] ? locale : "de", false);
    showSlide(0);
    syncTimer();
  }
})();
