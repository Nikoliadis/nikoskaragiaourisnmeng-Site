// Interactive behaviour for the public site.
//
// One file, no framework, no inline code — the Content-Security-Policy forbids
// inline scripts. Everything here degrades gracefully: without JavaScript the
// pages still work, they are just less lively.

// ---------------------------------------------------------------------------
// Navbar: mobile menu + dropdowns
// ---------------------------------------------------------------------------
document.addEventListener("click", (e) => {
  const toggle = e.target.closest("[data-toggle]");
  const target = toggle && document.getElementById(toggle.dataset.toggle);
  if (target) {
    e.preventDefault();
    target.classList.toggle("hidden");
  }

  const openDropdown = e.target.closest("[data-dropdown]");

  // Close whatever is open elsewhere.
  document.querySelectorAll("[data-dropdown]").forEach((dd) => {
    if (dd !== openDropdown) {
      dd.classList.remove("is-open");
      const menu = dd.querySelector("[data-dropdown-menu]");
      if (menu) menu.classList.add("hidden");
    }
  });

  if (openDropdown) {
    const menu = openDropdown.querySelector("[data-dropdown-menu]");
    if (menu && !e.target.closest("[data-dropdown-menu]")) {
      menu.classList.toggle("hidden");
      // Drives the chevron flip in CSS.
      openDropdown.classList.toggle("is-open", !menu.classList.contains("hidden"));
    }
  }
});

// Escape closes whatever is open.
document.addEventListener("keydown", (e) => {
  if (e.key !== "Escape") return;
  document.querySelectorAll("[data-dropdown]").forEach((dd) => {
    dd.classList.remove("is-open");
    const menu = dd.querySelector("[data-dropdown-menu]");
    if (menu) menu.classList.add("hidden");
  });
  const mobile = document.getElementById("mobile-menu");
  if (mobile) mobile.classList.add("hidden");
});

// ---------------------------------------------------------------------------
// Filter the material on a category or section page as the visitor types
// ---------------------------------------------------------------------------
function setUpFilter() {
  const box = document.querySelector("[data-filter-input]");
  const list = document.querySelector("[data-filter-list]");
  if (!box || !list) return;

  const wrapper = document.querySelector("[data-filter]");
  if (wrapper) wrapper.classList.remove("hidden"); // only useful with JS running

  const items = [...list.querySelectorAll("[data-filter-item]")];
  const count = document.querySelector("[data-filter-count]");
  const empty = document.querySelector("[data-filter-empty]");
  const total = items.length;
  // Collapsible groups inside the list: open while searching, so a match is
  // never left out of sight, and back to how they were afterwards.
  const groups = [...list.querySelectorAll("[data-filter-group]")];
  const wasOpen = new Map();

  // Accent-insensitive: typing "μηχανολογια" should still find «Μηχανολογία».
  // NFD splits an accented letter into letter + accent, and the range below is
  // the combining accents, so stripping them leaves the bare letters.
  const normalise = (text) =>
    text.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "");

  const haystacks = items.map((item) => normalise(item.textContent));

  // Name the things for what they are: most categories here hold links, and
  // calling a link a file is how the counts ended up lying in the first place.
  const kinds = new Set(items.map((item) => item.dataset.kind));
  const noun = (n) => {
    if (kinds.size === 1 && kinds.has("link")) return n === 1 ? "σύνδεσμος" : "σύνδεσμοι";
    if (kinds.size === 1 && kinds.has("school")) return n === 1 ? "σχολή" : "σχολές";
    if (kinds.size === 1 && kinds.has("file")) return n === 1 ? "αρχείο" : "αρχεία";
    return n === 1 ? "στοιχείο" : "στοιχεία";
  };

  function apply() {
    const needle = normalise(box.value.trim());
    let shown = 0;
    items.forEach((item, index) => {
      const match = !needle || haystacks[index].includes(needle);
      item.classList.toggle("hidden", !match);
      if (match) shown += 1;
    });
    groups.forEach((group) => {
      const hasMatch = group.querySelector("[data-filter-item]:not(.hidden)");
      group.classList.toggle("hidden", !hasMatch);
      if (needle) {
        if (!wasOpen.has(group)) wasOpen.set(group, group.open);
        group.open = true;
      } else if (wasOpen.has(group)) {
        group.open = wasOpen.get(group);
        wasOpen.delete(group);
      }
    });
    if (count) {
      count.textContent = needle
        ? `${shown} από ${total} ${noun(total)}`
        : `${total} ${noun(total)}`;
    }
    if (empty) empty.classList.toggle("hidden", shown !== 0);
  }

  box.addEventListener("input", apply);
  box.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      box.value = "";
      apply();
    }
  });
  apply();
}

// ---------------------------------------------------------------------------
// Points calculator: show the subjects of the chosen field
// ---------------------------------------------------------------------------
function setUpMoria() {
  const form = document.querySelector("[data-moria]");
  // A property, not an attribute: htmx keeps the markup of a page for the Back
  // button but not its listeners, so a restored form must be set up again.
  if (!form || form.moriaReady) return;
  form.moriaReady = true;

  const select = form.querySelector("select");
  const buttons = [...form.querySelectorAll("[data-moria-kind]")];
  const grades = [...form.querySelectorAll("[data-moria-grade]")];
  const specials = [...form.querySelectorAll("[data-moria-special]")];
  const current = () => select.selectedOptions[0];

  function showSubjects() {
    const { subjects, specials: offered } = current().dataset;
    subjects.split("|").forEach((name, index) => {
      const label = grades[index].querySelector("[data-moria-label]");
      if (label.textContent === name) return;
      // A grade must not end up under a different subject.
      label.textContent = name;
      grades[index].querySelector("input").value = "";
    });
    specials.forEach((field) => {
      const wanted = offered.split(" ").includes(field.dataset.moriaSpecial);
      field.classList.toggle("hidden", !wanted);
      field.querySelector("input").disabled = !wanted;
    });
  }

  function showKind(kind) {
    [...select.querySelectorAll("optgroup")].forEach((group) => {
      const wanted = group.dataset.kind === kind;
      group.hidden = !wanted;
      group.disabled = !wanted; // Safari lists hidden options; at least grey them
      if (wanted && current().dataset.kind !== kind) {
        select.value = group.querySelector("option").value;
      }
    });
    buttons.forEach((b) =>
      b.setAttribute("aria-pressed", String(b.dataset.moriaKind === kind)));
    showSubjects();
  }

  buttons.forEach((b) => b.addEventListener("click", () => {
    if (b.getAttribute("aria-pressed") !== "true") showKind(b.dataset.moriaKind);
  }));
  select.addEventListener("change", showSubjects);
  form.querySelector("[data-moria-kinds]").classList.remove("hidden");
  showKind(current().dataset.kind);
}

// ---------------------------------------------------------------------------
// Reveal cards as they scroll into view
// ---------------------------------------------------------------------------
function setUpReveal() {
  const targets = document.querySelectorAll("[data-reveal]:not(.is-visible)");
  if (!targets.length) return;

  const wantsLessMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (wantsLessMotion || !("IntersectionObserver" in window)) {
    targets.forEach((el) => el.classList.add("is-visible"));
    return;
  }

  // Anything the visitor can already see is shown immediately, unanimated.
  // Fading in content that is on screen the moment the page opens just delays
  // it — the effect belongs to what arrives later, as you scroll.
  targets.forEach((el) => {
    if (el.getBoundingClientRect().top < window.innerHeight * 0.9) {
      el.classList.add("is-visible", "reveal-instant");
    }
  });

  const STAGGER = 110; // ms between neighbours arriving together
  const MAX_CHAIN = 440; // …but the whole group must not take longer than this

  const observer = new IntersectionObserver(
    (entries) => {
      // Everything that came into view in this pass, in document order, so a
      // row of cards arrives one after another instead of all at once.
      const arriving = entries.filter((entry) => entry.isIntersecting);
      // A long list entering at once would otherwise leave the last card
      // waiting the better part of two seconds, which reads as a stall rather
      // than a sequence. Tighten the gap instead of dropping it.
      const step = arriving.length > 1
        ? Math.min(STAGGER, MAX_CHAIN / (arriving.length - 1))
        : 0;

      arriving.forEach((entry, index) => {
        const explicit = entry.target.dataset.revealDelay;
        const delay = explicit !== undefined ? Number(explicit) : index * step;
        // Warn the compositor a transform is coming, so the first frame does
        // not hitch; drop the hint once it has played.
        entry.target.style.willChange = "opacity, translate";
        setTimeout(() => {
          entry.target.classList.add("is-visible");
          entry.target.addEventListener(
            "animationend", () => { entry.target.style.willChange = ""; },
            { once: true }
          );
        }, delay);
        observer.unobserve(entry.target);
      });
    },
    // Wait until the element is properly on screen. A tiny threshold fires
    // while it is still peeking in at the bottom edge, so the whole animation
    // plays out of sight and the element looks like it was simply always
    // there. 15% of it, and 50px clear of the bottom, means the movement
    // happens where the visitor is actually looking.
    { rootMargin: "0px 0px -50px 0px", threshold: 0.15 }
  );

  // Only what is still hidden needs watching.
  targets.forEach((el) => {
    if (!el.classList.contains("is-visible")) observer.observe(el);
  });

  // Safety net, for content that is on screen yet somehow still hidden — a
  // layout the observer misjudged, a page restored from the back/forward
  // cache. It deliberately looks only at what is *actually* in the viewport:
  // an earlier version swept everything within 1.5 screens, which revealed
  // the next section before the visitor ever scrolled to it and made the
  // effect invisible.
  setTimeout(() => {
    document.querySelectorAll("[data-reveal]:not(.is-visible)").forEach((el) => {
      const box = el.getBoundingClientRect();
      const onScreen = box.top < window.innerHeight && box.bottom > 0;
      if (onScreen) el.classList.add("is-visible");
    });
  }, 1500);
}

// ---------------------------------------------------------------------------
// Toast — confirmation for actions the browser performs silently
// ---------------------------------------------------------------------------
function toast(message, icon = "check_circle") {
  const area = document.getElementById("toast-area");
  if (!area) return;

  const node = document.createElement("div");
  node.className = "toast";
  node.setAttribute("role", "status");
  const symbol = document.createElement("span");
  symbol.className = "material-symbols-outlined text-base text-brand-600 dark:text-brand-400";
  symbol.textContent = icon;
  node.append(symbol, document.createTextNode(message));
  area.append(node);

  setTimeout(() => {
    node.classList.add("is-leaving");
    node.addEventListener("animationend", () => node.remove(), { once: true });
  }, 2600);
}

// ---------------------------------------------------------------------------
// Downloads: confirm the click, and remember what has already been taken
// ---------------------------------------------------------------------------
const DOWNLOADED_KEY = "downloaded";

function readDownloaded() {
  try {
    return new Set(JSON.parse(localStorage.getItem(DOWNLOADED_KEY) || "[]"));
  } catch (e) {
    return new Set();
  }
}

function markDownloaded(href, card) {
  if (card) card.classList.add("is-downloaded");
  try {
    const seen = readDownloaded();
    seen.add(href);
    localStorage.setItem(DOWNLOADED_KEY, JSON.stringify([...seen]));
  } catch (e) {
    /* private mode — the badge just won't survive a reload */
  }
}

function setUpDownloads() {
  const seen = readDownloaded();
  document.querySelectorAll('a[href^="/lipsi/"]').forEach((link) => {
    const card = link.closest("[data-filter-item], article");
    if (seen.has(link.getAttribute("href")) && card) card.classList.add("is-downloaded");
  });
}

document.addEventListener("click", (e) => {
  const link = e.target.closest('a[href^="/lipsi/"]');
  if (!link) return;
  // The browser downloads without changing the page, so nothing would tell the
  // visitor it worked.
  markDownloaded(link.getAttribute("href"), link.closest("[data-filter-item], article"));
  toast("Η λήψη ξεκίνησε", "download_done");
});

// ---------------------------------------------------------------------------
// Counters that tick up when they scroll into view
// ---------------------------------------------------------------------------
function setUpCounters() {
  const counters = document.querySelectorAll("[data-count]:not(.counted)");
  if (!counters.length || !("IntersectionObserver" in window)) return;

  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
    counters.forEach((el) => el.classList.add("counted"));
    return;
  }

  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      if (!entry.isIntersecting) return;
      const el = entry.target;
      observer.unobserve(el);
      el.classList.add("counted");

      const target = Number(el.dataset.count) || 0;
      if (target < 2) return; // nothing to watch tick from 0 to 1
      const duration = 600;
      const started = performance.now();
      const step = (now) => {
        const progress = Math.min((now - started) / duration, 1);
        // Ease out, so it slows as it lands on the real number.
        el.textContent = Math.round(target * (1 - Math.pow(1 - progress, 3)));
        if (progress < 1) requestAnimationFrame(step);
      };
      el.textContent = "0";
      requestAnimationFrame(step);
    });
  }, { threshold: 0.4 });

  counters.forEach((el) => observer.observe(el));
}

// ---------------------------------------------------------------------------
// Back to top
// ---------------------------------------------------------------------------
function setUpBackToTop() {
  const button = document.getElementById("back-to-top");
  if (!button) return;

  const update = () =>
    button.classList.toggle("is-visible", window.scrollY > window.innerHeight);

  window.addEventListener("scroll", update, { passive: true });
  button.addEventListener("click", () => {
    const smooth = !window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    window.scrollTo({ top: 0, behavior: smooth ? "smooth" : "auto" });
  });
  update();
}

// ---------------------------------------------------------------------------
// Progress bar for htmx-boosted navigation
// ---------------------------------------------------------------------------
function setUpProgress() {
  const bar = document.getElementById("page-progress");
  if (!bar) return;
  document.body.addEventListener("htmx:beforeRequest", () => {
    bar.classList.remove("is-done");
    bar.classList.add("is-loading");
  });
  document.body.addEventListener("htmx:afterRequest", () => {
    bar.classList.remove("is-loading");
    bar.classList.add("is-done");
  });
}

// ---------------------------------------------------------------------------
// Wiring
// ---------------------------------------------------------------------------
function initPage() {
  setUpFilter();
  setUpMoria();
  setUpReveal();
  setUpBackToTop();
  setUpDownloads();
  setUpCounters();
}

document.addEventListener("DOMContentLoaded", () => {
  document.documentElement.classList.remove("no-js");
  initPage();
  setUpProgress();
});

// htmx replaces the body on a boosted navigation, so anything bound to page
// elements has to be wired up again for the new content.
document.addEventListener("htmx:afterSwap", () => {
  initPage();
  window.initHero && window.initHero();
});

// The Back button restores a saved copy of the page, again without listeners.
document.addEventListener("htmx:historyRestore", () => {
  initPage();
  window.initHero && window.initHero();
});
