/* A stay's photos (V3.1, 15 Dec 2026). On a stay's page they become a gallery: a mosaic on wider screens and one
   photo at a time on phones, every photo opening full screen in a viewer (arrows, swipe, Esc). On a place card, a
   count and two arrows, so a mouse reaches the second and third photos too. The words come from #viewer-text
   (services/photos.py VIEWER, in the page's language). Without this script the photos stay a swipeable strip. */
(() => {
  "use strict";

  let words = {};
  try { words = JSON.parse(document.getElementById("viewer-text").textContent); } catch (e) { /* English fallbacks below */ }
  const say = (key, vars = {}) => (words[key] || key).replace(/\{(\w+)\}/g, (m, k) => (k in vars ? String(vars[k]) : m));
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const motion = calm ? "instant" : "smooth";

  const SVG = (path) => `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${path}</svg>`;
  const ICON = {
    prev: SVG('<path d="M15 5l-7 7 7 7"/>'),
    next: SVG('<path d="M9 5l7 7-7 7"/>'),
    close: SVG('<path d="M6 6l12 12M18 6L6 18"/>'),
    grid: SVG('<rect x="4" y="4" width="7" height="7"/><rect x="13" y="4" width="7" height="7"/><rect x="4" y="13" width="7" height="7"/><rect x="13" y="13" width="7" height="7"/>'),
  };
  const el = (tag, cls) => { const node = document.createElement(tag); if (cls) node.className = cls; return node; };
  const button = (cls, label, icon, text) => {
    const b = el("button", cls);
    b.type = "button";
    b.innerHTML = icon || "";
    if (text) { const span = el("span"); span.textContent = text; b.append(span); } else { b.setAttribute("aria-label", label); }
    return b;
  };
  const onScroll = (node, fn) => {
    let queued = false;
    node.addEventListener("scroll", () => {
      if (queued) return;
      queued = true;
      requestAnimationFrame(() => { queued = false; fn(); });
    }, { passive: true });
  };
  // Which photo a strip shows: the one whose left edge is nearest the strip's.
  const shown = (strip, n) => Math.max(0, Math.min(n - 1, Math.round(strip.scrollLeft / (strip.scrollWidth / n))));

  // The largest copy of a photo: the full upload behind a card-size one, or a larger Unsplash rendition.
  const large = (img) => {
    const raw = img.getAttribute("src") || "";
    try {
      const url = new URL(raw, window.location.href);
      if (url.origin === window.location.origin && url.pathname.startsWith("/media/")) { url.searchParams.delete("size"); return url.href; }
      if (url.hostname === "images.unsplash.com") { url.searchParams.set("w", "1800"); return url.href; }
    } catch (e) { /* keep the address as it is */ }
    return img.currentSrc || raw;
  };

  /* --- The viewer: every photo of the stay, full screen ------------------------------------------------------ */
  function viewer(imgs, title) {
    const n = imgs.length;
    const dialog = el("dialog", "viewer");
    if (typeof dialog.showModal !== "function") return null;
    dialog.setAttribute("aria-label", title);
    const bar = el("div", "viewer__bar");
    const heading = el("p", "viewer__title");
    heading.textContent = title;
    const count = el("p", "viewer__count");
    count.setAttribute("aria-live", "polite");
    const close = button("viewer__btn viewer__close", say("close"), ICON.close);
    bar.append(heading, count, close);
    const track = el("div", "viewer__track");
    const slides = imgs.map((img) => {
      const slide = el("figure", "viewer__slide");
      const big = el("img");
      big.alt = img.alt;
      big.decoding = "async";
      big.dataset.src = large(img);
      slide.append(big);
      track.append(slide);
      return big;
    });
    const prev = button("viewer__btn viewer__prev", say("prev"), ICON.prev);
    const next = button("viewer__btn viewer__next", say("next"), ICON.next);
    dialog.append(bar, track);
    if (n > 1) dialog.append(prev, next); else count.hidden = true;
    document.body.append(dialog);

    let index = 0;
    let opener = null;
    const load = (i) => { const img = slides[i]; if (img && !img.getAttribute("src")) img.src = img.dataset.src; };
    const mark = (i) => {
      index = i;
      count.textContent = say("count", { i: i + 1, n });
      prev.disabled = i === 0;
      next.disabled = i === n - 1;
      load(i); load(i + 1); load(i - 1);
    };
    const go = (i, how = motion) => {
      const to = Math.max(0, Math.min(n - 1, i));
      track.scrollTo({ left: to * track.clientWidth, behavior: how });
      mark(to);
    };
    onScroll(track, () => { const i = shown(track, n); if (i !== index) mark(i); });
    prev.addEventListener("click", () => go(index - 1));
    next.addEventListener("click", () => go(index + 1));
    close.addEventListener("click", () => dialog.close());
    dialog.addEventListener("keydown", (e) => {
      if (e.key === "ArrowLeft") { e.preventDefault(); go(index - 1); }
      else if (e.key === "ArrowRight") { e.preventDefault(); go(index + 1); }
      else if (e.key === "Home") { e.preventDefault(); go(0); }
      else if (e.key === "End") { e.preventDefault(); go(n - 1); }
    });
    // A click on the dark space round a photo closes the viewer, as it does on most sites.
    track.addEventListener("click", (e) => { if (e.target === track || e.target.classList.contains("viewer__slide")) dialog.close(); });
    window.addEventListener("resize", () => { if (dialog.open) track.scrollTo({ left: index * track.clientWidth, behavior: "instant" }); });
    dialog.addEventListener("close", () => {
      document.documentElement.classList.remove("viewer-open");
      if (opener) opener.focus();
    });
    return {
      open(i, from) {
        opener = from;
        document.documentElement.classList.add("viewer-open");
        dialog.showModal();
        close.focus();
        mark(i);
        requestAnimationFrame(() => go(i, "instant"));
      },
    };
  }

  /* --- A stay's page: the photos as a gallery --------------------------------------------------------------- */
  const hero = document.querySelector(".place-hero");
  const strip = hero && hero.querySelector(".photo-strip--hero");
  const imgs = strip ? [...strip.querySelectorAll("img")] : [];
  if (imgs.length) {
    const n = imgs.length;
    const name = (document.querySelector(".place-head h1") || {}).textContent || say("photos");
    const view = viewer(imgs, name.trim());
    if (view) {
      imgs.forEach((img, i) => {
        const item = button("gallery__item", say("open", { i: i + 1, n }));
        img.replaceWith(item);
        item.append(img);
        item.addEventListener("click", () => view.open(i, item));
      });
      hero.classList.add("is-gallery", `is-gallery--${Math.min(n, 5)}`);
      if (n > 1) {
        const all = button("gallery__all", "", ICON.grid, say("all", { n }));
        all.addEventListener("click", () => view.open(0, all));
        const count = el("span", "gallery__count");
        count.setAttribute("aria-hidden", "true");
        count.textContent = say("count", { i: 1, n });
        hero.append(all, count);
        onScroll(strip, () => { count.textContent = say("count", { i: shown(strip, n) + 1, n }); });
      }
    }
  }

  /* --- A place card: a count and two arrows over its photos ------------------------------------------------- */
  document.querySelectorAll(".place-card .photo-strip").forEach((photos) => {
    const n = photos.querySelectorAll("img").length;
    const media = photos.closest(".place-card__media");
    if (n < 2 || !media) return;
    const name = ((media.closest(".place-card") || media).querySelector(".place-card__name") || {}).textContent || "";
    const label = (key) => (name.trim() ? `${say(key)} · ${name.trim()}` : say(key));
    const count = el("span", "photo-count");
    count.setAttribute("aria-hidden", "true");
    const prev = button("photo-step photo-step--prev", label("prev"), ICON.prev);
    const next = button("photo-step photo-step--next", label("next"), ICON.next);
    media.append(count, prev, next);
    const update = () => {
      const i = shown(photos, n);
      count.textContent = say("count", { i: i + 1, n });
      prev.disabled = i === 0;
      next.disabled = i === n - 1;
    };
    prev.addEventListener("click", () => photos.scrollBy({ left: -photos.clientWidth, behavior: motion }));
    next.addEventListener("click", () => photos.scrollBy({ left: photos.clientWidth, behavior: motion }));
    onScroll(photos, update);
    update();
  });
})();
