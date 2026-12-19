/* Fichua progressive enhancement. Every page works without this file; JS makes it instant. */
(() => {
  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];
  const iso = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10);
  const addDays = (s, n) => { const d = new Date(s + "T12:00:00"); d.setDate(d.getDate() + n); return iso(d); };
  const store = {
    get(k, fallback) { try { const v = JSON.parse(localStorage.getItem(k)); return v === null || v === undefined ? fallback : v; } catch { return fallback; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* private mode */ } },
  };

  // Older phones without CSS :has() (iPhones before iOS 15.4) can't show which chip, card or tile is chosen:
  // there, the label of each checked box or radio gets .is-checked, which the stylesheets style the same way.
  if (!(window.CSS && CSS.supports && CSS.supports("selector(:has(*))"))) {
    const markChecked = () => $$("label input[type=checkbox], label input[type=radio]").forEach((input) => {
      const label = input.closest("label");
      if (!label) return;
      label.classList.toggle("is-checked", input.checked);
      label.classList.toggle("is-disabled", input.disabled);
    });
    document.addEventListener("change", markChecked);
    window.addEventListener("pageshow", markChecked);
    markChecked();
  }

  // Broken image → placeholder (works for images added later too).
  document.addEventListener("error", (e) => {
    const img = e.target;
    if (img.tagName === "IMG" && !img.dataset.fallback) {
      img.dataset.fallback = "1";
      img.src = "/static/img/placeholder.svg";
    }
  }, true);

  // Keep check-out after check-in in every date pair.
  $$("form").forEach((form) => {
    const ci = $("[data-check-in]", form), co = $("[data-check-out]", form);
    if (!ci || !co) return;
    const sync = () => {
      if (!ci.value) return;
      co.min = addDays(ci.value, 1);
      if (!co.value || co.value <= ci.value) co.value = addDays(ci.value, 1);
    };
    ci.addEventListener("change", sync);
    sync();
  });

  // Date preset chips: one tap fills both dates.
  $$("[data-preset]").forEach((chip) => chip.addEventListener("click", () => {
    const form = chip.closest("form");
    $("[data-check-in]", form).value = chip.dataset.in;
    $("[data-check-out]", form).value = chip.dataset.out;
    $$("[data-preset]", form).forEach((c) => c.classList.toggle("is-active", c === chip));
  }));

  // Guest stepper.
  $$("[data-stepper]").forEach((s) => {
    const input = $("input", s);
    $$("[data-step]", s).forEach((b) => b.addEventListener("click", () => {
      const v = Math.min(+input.max || 12, Math.max(+input.min || 1, (+input.value || 1) + +b.dataset.step));
      input.value = v;
    }));
  });

  // Recent searches: saved on submit, shown as one-tap chips on the home page.
  const RECENT = "fichua.recent";
  $$("[data-search]").forEach((form) => form.addEventListener("submit", () => {
    const data = Object.fromEntries(new FormData(form));
    if (!data.destination) return;
    const list = store.get(RECENT, []).filter((r) => r.destination.toLowerCase() !== data.destination.toLowerCase());
    store.set(RECENT, [data, ...list].slice(0, 4));
  }));
  const recentBox = $("[data-recent]");
  if (recentBox) {
    const today = iso(new Date());
    const items = store.get(RECENT, []).filter((r) => r.check_in >= today);
    if (items.length) {
      const list = $("[data-recent-list]", recentBox);
      items.forEach((r) => {
        const a = document.createElement("a");
        a.className = "chip";
        a.href = "/stays?" + new URLSearchParams(r);
        const fmt = (s) => new Date(s + "T12:00:00").toLocaleDateString(undefined, { day: "numeric", month: "short" });
        a.textContent = `${r.destination} · ${fmt(r.check_in)}–${fmt(r.check_out)} · ${r.guests}`;
        list.appendChild(a);
      });
      recentBox.classList.add("is-visible");
    }
  }

  // Phone results: tap the summary pill to edit the search.
  $$("[data-toggle-search]").forEach((btn) => btn.addEventListener("click", () => {
    const panel = $("[data-search-panel]");
    const open = panel.classList.toggle("is-open");
    btn.setAttribute("aria-expanded", open);
    const dest = $("input[name=destination]", panel);
    if (open && dest) dest.focus();
  }));

  // Filters: instant on laptop, bottom sheet on phone/tablet.
  const filterForm = $("[data-filter-form]");
  if (filterForm) {
    const panel = $("[data-filters]"), scrim = $("[data-scrim]");
    const wide = window.matchMedia("(min-width: 1080px)");
    const range = $("[data-range]", filterForm), rangeLabel = $("[data-range-label]");
    const open = (on) => { panel.classList.toggle("is-open", on); scrim.classList.toggle("is-open", on); document.body.style.overflow = on ? "hidden" : ""; };
    const submit = () => filterForm.requestSubmit();

    filterForm.addEventListener("submit", () => {
      // An untouched price slider isn't a filter — don't put it in the URL.
      if (range && range.value === range.max) range.disabled = true;
    });
    if (range) range.addEventListener("input", () => { rangeLabel.textContent = "$" + Number(range.value).toLocaleString(); });
    filterForm.addEventListener("change", () => { if (wide.matches) submit(); });
    const on = (el, type, fn) => { if (el) el.addEventListener(type, fn); };
    on($("[data-sort]"), "change", submit);
    on($("[data-open-filters]"), "click", () => open(true));
    on($("[data-close-filters]"), "click", () => open(false));
    on(scrim, "click", () => open(false));
  }

  // After a failed form post: show the error even if it sits below the fold, and put the cursor in
  // the field to fix (the partner sign-up form sits under the pitch on small phones).
  const toFix = $("[data-error-focus]");
  if (toFix) {
    const host = toFix.closest("form");
    const alert = (host && host.querySelector(".alert-error")) || toFix;
    const show = () => { alert.scrollIntoView({ block: "start" }); toFix.focus({ preventScroll: true }); };
    // After load: fonts and images can still move the page while it loads.
    if (document.readyState === "complete") show(); else window.addEventListener("load", show, { once: true });
  }

  // A field's error goes away as soon as the guest starts fixing it; its hint comes back.
  $$(".field.has-error").forEach((field) => {
    const input = $("input, textarea, select", field);
    if (input) input.addEventListener("input", () => {
      field.classList.remove("has-error");
      const shown = $(".error", field);
      if (shown) shown.remove();
      const hint = $(".hint", field);
      if (hint) { hint.hidden = false; input.setAttribute("aria-describedby", hint.id); }
      else input.removeAttribute("aria-describedby");
      input.removeAttribute("aria-invalid");
    }, { once: true });
  });

  // The phone menu and the language list close when you tap outside them or press Escape.
  document.addEventListener("click", (e) => {
    $$("details.menu[open], details.lang-menu[open]").forEach((d) => { if (!d.contains(e.target)) d.open = false; });
  });
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") $$("details.menu[open], details.lang-menu[open]").forEach((d) => { d.open = false; });
  });

  // Confirm destructive actions; prevent double submits.
  $$("form[data-confirm]").forEach((f) => f.addEventListener("submit", (e) => { if (!confirm(f.dataset.confirm)) e.preventDefault(); }));
  $$("[data-checkout]").forEach((f) => f.addEventListener("submit", () => {
    const btn = $("[data-submit]", f);
    if (btn) setTimeout(() => { btn.disabled = true; btn.textContent = btn.dataset.busy || "Opening secure payment…"; }, 0);
  }));

  // Checkout: card or mobile money. The button names the amount in the currency that will be paid, and the note under
  // it says how (the page renders the choice that was ticked, so this only follows a change).
  $$("[data-pay-methods]").forEach((group) => {
    const form = group.closest("form"), btn = form && $("[data-submit]", form);
    group.addEventListener("change", (e) => {
      const method = e.target.name === "pay_method" ? e.target.value : "";
      if (!method) return;
      const label = btn && btn.getAttribute("data-label-" + method);
      if (label && !btn.disabled) btn.textContent = label;
      $$("[data-pay-note]", form).forEach((note) => { note.hidden = note.dataset.payNote !== method; });
    });
  });

  // A page waiting on a mobile money payment asks the server again every few seconds (data-refresh, in seconds).
  const waiting = $("[data-refresh]");
  if (waiting) setTimeout(() => window.location.reload(), (parseFloat(waiting.dataset.refresh) || 6) * 1000);

  // Filter dropdowns (admin finance) apply as soon as they change.
  $$("select[data-autosubmit]").forEach((s) => s.addEventListener("change", () => s.form.requestSubmit()));

  // Tap reference to copy.
  $$("[data-copy]").forEach((el) => {
    el.style.cursor = "copy";
    el.title = "Tap to copy";
    el.addEventListener("click", () => {
      if (!navigator.clipboard) return;  // older phones: the reference stays selectable
      navigator.clipboard.writeText(el.dataset.copy).then(() => {
        const t = el.textContent; el.textContent = "Copied ✓"; setTimeout(() => (el.textContent = t), 1200);
      });
    });
  });

  // Admin upload drop zone label.
  $$("[data-dropzone]").forEach((z) => {
    const input = $("input[type=file]", z), label = $("[data-file-label]", z);
    input.addEventListener("change", () => {
      const n = input.files.length;
      if (n) label.textContent = n > 1 ? n + " photos chosen" : input.files[0].name;
    });
    ["dragenter", "dragover"].forEach((ev) => z.addEventListener(ev, () => z.classList.add("is-drag")));
    ["dragleave", "drop"].forEach((ev) => z.addEventListener(ev, () => z.classList.remove("is-drag")));
  });

  // Home (Brief 3 v3): one or two kinds of place. A third tap replaces the first one picked;
  // the button waits for at least one. Without JS, the form still submits whatever is ticked.
  const kindForm = $("[data-kind-form]");
  if (kindForm) {
    const boxes = $$("[data-kind]", kindForm), submit = $("[data-kind-submit]", kindForm), hint = $("[data-kind-hint]", kindForm);
    let order = boxes.filter((b) => b.checked);
    const sync = () => {
      const any = boxes.some((b) => b.checked);
      if (submit) submit.disabled = !any;
      if (hint) hint.hidden = any;
    };
    boxes.forEach((b) => b.addEventListener("change", () => {
      order = order.filter((x) => x !== b);
      if (b.checked) {
        order.push(b);
        if (order.length > 2) { order[0].checked = false; order = order.slice(1); }
      }
      sync();
    }));
    sync();
  }

  // Where and when: "I don’t have dates yet" greys out the dates (disabled fields are not sent).
  const noDates = $("[data-no-dates]");
  if (noDates) {
    const dateInputs = $$("[data-dates] input");
    const syncDates = () => dateInputs.forEach((input) => { input.disabled = noDates.checked; });
    noDates.addEventListener("change", syncDates);
    syncDates();
  }

  // Results: tick up to three places to compare. The bar shows the count; a fourth tick is not possible.
  // Without JS the "Compare the places you ticked" button submits the same form (the page keeps the first three).
  const compareForm = $("[data-compare-form]");
  if (compareForm) {
    const ticks = $$("[data-compare]", compareForm), bar = $("[data-compare-bar]", compareForm);
    const count = $("[data-compare-count]", compareForm), barButton = bar && $("button", bar);
    const sync = () => {
      const n = ticks.filter((b) => b.checked).length;
      ticks.forEach((b) => { b.disabled = !b.checked && n >= 3; });
      if (count) count.textContent = n;
      if (bar) bar.hidden = n === 0;
      if (barButton) barButton.disabled = n < 2;
    };
    ticks.forEach((b) => b.addEventListener("change", sync));
    sync();
  }

  // Help: a search box filters the answers as you type, and opens the ones that match. Without JavaScript the box
  // stays hidden and every answer is there, folded. Accents don't count, so "remboursement" finds "Remboursement".
  const faqSearch = $("[data-faq-search]");
  if (faqSearch) {
    faqSearch.hidden = false;
    const input = $("input", faqSearch), none = $("[data-faq-none]", faqSearch);
    const fold = (s) => s.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    const items = $$("[data-faq-item]").map((el) => ({ el, text: fold(el.textContent) }));
    input.addEventListener("input", () => {
      const words = fold(input.value).split(/\s+/).filter(Boolean);
      let shown = 0;
      items.forEach(({ el, text }) => {
        const hit = words.every((w) => text.includes(w));
        el.hidden = !hit;
        if (el.tagName === "DETAILS") el.open = hit && words.length > 0;
        if (hit) shown += 1;
      });
      $$("[data-faq-group]").forEach((g) => { g.hidden = !$$("[data-faq-item]", g).some((el) => !el.hidden); });
      none.hidden = shown > 0;
    });
  }

  // Place page: hide the bottom bar while the rooms are on screen, so it never covers a Book button.
  const cta = $(".sticky-cta"), roomList = document.getElementById("rooms");
  if (cta && roomList && "IntersectionObserver" in window) {
    new IntersectionObserver(([entry]) => cta.classList.toggle("is-hidden", entry.isIntersecting)).observe(roomList);
  }

  // Home search (December 2026 brief): leave out what wasn't chosen, so the results link stays short ("Anywhere",
  // no dates). Those fields come back on when the page is shown again from the browser's back button; the countries
  // still coming soon stay disabled (before 19 Dec 2026 this woke them up too, so they could be picked).
  const findForm = $("[data-find]");
  if (findForm) {
    let skipped = [];
    findForm.addEventListener("submit", () => {
      skipped = $$("input[type=date]", findForm).filter((d) => !d.value)
        .concat($$("input[name=where]:checked", findForm).filter((w) => w.value === "all"));
      skipped.forEach((el) => { el.disabled = true; });
    });
    window.addEventListener("pageshow", () => { skipped.forEach((el) => { el.disabled = false; }); skipped = []; });
    // Phones and tablets: a type of stay picked earlier (back from the results) is brought into the tile row's view.
    const typeRow = $(".type-picks", findForm), picked = $(".type-picks input:checked", findForm);
    if (typeRow && picked && typeRow.scrollWidth > typeRow.clientWidth) {
      const row = typeRow.getBoundingClientRect(), tile = picked.closest("label").getBoundingClientRect();
      if (tile.left < row.left || tile.right > row.right) {
        typeRow.scrollLeft += tile.left - row.left - (parseFloat(getComputedStyle(typeRow).paddingLeft) || 0);
      }
    }
    // Phones: the "Find your stay" bar shows only once the search card has scrolled up out of sight.
    const findBar = $("[data-find-sticky]");
    if (findBar && "IntersectionObserver" in window) {
      new IntersectionObserver(([entry]) => findBar.classList.toggle("is-shown", !entry.isIntersecting && entry.boundingClientRect.top < 0))
        .observe(findForm);
    } else if (findBar) findBar.classList.add("is-shown");
  }

  // Google Analytics (9 Dec 2026): only where the page carries an ID (public pages), and only after "Accept". Google
  // gets each address cut to its path and campaign tags, since booking links carry private keys, and its ad features
  // stay off. "Decline" is remembered as long as "Accept"; "Cookie settings" in the footer asks again.
  const gaMeta = $('meta[name="fichua-analytics"]');
  const consent = $("#consent");
  if (gaMeta && consent) {
    const id = gaMeta.content;
    const choice = () => (document.cookie.match(/(?:^|;\s*)fichua_analytics=(yes|no)/) || [])[1];
    const remember = (v) => {
      document.cookie = `fichua_analytics=${v}; Max-Age=${180 * 86400}; Path=/; SameSite=Lax${location.protocol === "https:" ? "; Secure" : ""}`;
    };
    const PRIVATE = /^\/(bookings|book|pay|my-bookings|manage|partners|admin|api)(\/|$)/;
    const clean = (url, referrer) => {
      let u;
      try { u = new URL(url); } catch { return ""; }
      if (referrer && u.origin === location.origin && PRIVATE.test(u.pathname)) return `${u.origin}/`;
      const keep = new URLSearchParams();
      if (!referrer) u.searchParams.forEach((v, k) => { if (k.startsWith("utm_")) keep.append(k, v); });
      const q = keep.toString();
      return u.origin + u.pathname + (q ? `?${q}` : "");
    };
    const start = () => {
      window[`ga-disable-${id}`] = false;
      if (window.gtag) return;
      window.dataLayer = window.dataLayer || [];
      const gtag = (window.gtag = function gtag() { window.dataLayer.push(arguments); });
      gtag("consent", "default", { ad_storage: "denied", ad_user_data: "denied", ad_personalization: "denied", analytics_storage: "granted" });
      // Google's tag for our property starts by itself as it loads: its page view takes only what was "set" before "js",
      // and the "config" after it is ignored as a duplicate (seen on fichua.co, 9 Dec 2026; a made-up test ID doesn't do
      // this). So the trimmed address goes first. Either way there is one page view, and every event carries that address.
      const fields = { page_location: clean(location.href), page_referrer: document.referrer ? clean(document.referrer, true) : "",
        allow_google_signals: false, allow_ad_personalization_signals: false };
      gtag("set", fields);
      gtag("js", new Date());
      gtag("config", id, fields);
      const tag = document.createElement("script");
      tag.async = true;
      tag.src = `https://www.googletagmanager.com/gtag/js?id=${encodeURIComponent(id)}`;
      document.head.append(tag);
    };
    const stop = () => {  // switch it off on this page and remove Google's cookies
      window[`ga-disable-${id}`] = true;
      const root = location.hostname.split(".").slice(-2).join(".");
      document.cookie.split(";").map((c) => c.split("=")[0].trim()).filter((n) => n.startsWith("_ga")).forEach((n) => {
        ["", location.hostname, `.${root}`].forEach((d) => { document.cookie = `${n}=; Max-Age=0; Path=/${d ? `; Domain=${d}` : ""}`; });
      });
    };
    if (choice() === "yes") start();
    else if (!choice()) consent.hidden = false;
    $$("[data-consent]", consent).forEach((b) => b.addEventListener("click", () => {
      const yes = b.dataset.consent === "yes";
      remember(yes ? "yes" : "no");
      consent.hidden = true;
      if (yes) start(); else stop();
    }));
    $$("[data-consent-open]").forEach((b) => b.addEventListener("click", () => {
      consent.hidden = false;
      $("button", consent).focus();
    }));
  }
})();
