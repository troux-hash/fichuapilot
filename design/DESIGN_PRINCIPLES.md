# Fichua Design Principles

The single source of truth for **look and feel** is one file:
[`public/static/css/tokens.css`](../public/static/css/tokens.css). Change a token there and the product follows;
no component contains a raw colour, font or radius.

The direction comes from the December 2026 brief (*Fichua Website Strategy & Brand Experience*, V2), the earlier
experience briefs and the premium-tier personas: a page that reads like a well-edited travel magazine, where the place
and the people come before the price. *Fichua* is Swahili for "to reveal". The home page says **Find your reason to
go.**; the story says **Our currency is trust.** (the founder's words, 15 Dec 2026). The words follow [docs/VOICE.md](../docs/VOICE.md).

**V3, editorial (14 Dec 2026).** Feedback said the site looked like a standard AI-made template and did not speak to
the travellers it is for. The founder's own photographs now lead, full width and square-cut; the type does the rest:
a classic serif set large and close, small capitals for labels, numbers and hairlines where there were icons in tinted
circles, rounded cards and soft shadows. Same pages, same features, same order. The layer is
[`public/static/css/editorial.css`](../public/static/css/editorial.css), loaded after the component styles, on tokens.

## The identity (since 5 Dec 2026)

The logo: "fic" in forest and "hua" in sand, a soft, chunky serif; the icon is the sand "f" and its dot on forest.
Files, sizes and rules: [docs/BRAND_ASSETS.md](../docs/BRAND_ASSETS.md#the-fichua-logo).

| | Guest site | Partners + Admin ("Pro") |
|---|---|---|
| Mood | Editorial, calm, photo-led: a well-edited travel magazine | Quiet and practical; the owner's page is the hero |
| Ground | Paper `#F6F3ED` pages, `#ECE6DB` bands, hairlines rather than boxes | Paper page, white cards, ink sidebar |
| Text | Ink `#262D29` (12.7:1 on paper); muted `#5C655F` (5.4:1); labels in sand ink `#6E5B3E` (5.9:1) | Same |
| Brand and trust | Forest `#305749`: links, seals, quiet buttons (7.3:1 on paper) | Forest for the one main action |
| Booking step | Accent deep `#A9552B` with white text (5.2:1), a rectangle in spaced capitals: the one booking step per screen (search, book, pay) | — |
| Accent | Burnt orange `#C86D3E` for small marks only, never text (white on it is 3.7:1) | Same |
| Sand | `#B29A75`: the logo's "hua" and decoration on light grounds (2.4:1). On ink, small text uses sand-light `#D9C7A7` (8.5:1) | Same |
| Dark grounds | The footer and Our story on ink; the tokens are re-scoped inside them | Ink sidebar |
| WhatsApp | WhatsApp green `#1F7A4D`, always labelled (4.8:1 on paper) | Same |

Corners: 2 to 3 px, near-square (the partner and admin screens 3 to 6 px); the pill only for what is round by nature.
Hairlines instead of shadows; only floating panels (menus, the cookie card) keep one. Focus: a double ring, linen then
forest, that shows on every ground, plus a transparent outline for Windows high-contrast mode.

Rhythm (V3): one idea per section and generous space; a small-capital label over a large serif title; lists numbered
01, 02, 03 on hairlines; the countries as an index; text sits on a photograph only where the photograph is calm (a pale
sky, the ink of an evening fade), never on leaves or crowds.

Space (V3.1, 15 Dec 2026, after the founder asked for less unneeded space): one measure between the home page's
sections (`--section-y`, 40 to 72 px), photo bands only as tall as their subject needs (`--band-*`), a section's title
inside a page at `--text-section`, and no box where a hairline does. On laptops a page uses its width (a country's
introduction beside its facts) rather than running down one narrow column.

Theme switch: the guest pages use `:root` tokens; partner and admin pages add `class="theme-pro"` to `<body>`.

## Principles

1. **Face before price.** The place, its story and (once collected) its host come before the price.
2. **One honest number.** The total for the stay, in US dollars with local currency beside it; no booking fees.
3. **Plain rules beside the price.** Cancellation is drawn as a bar with dates and dollar amounts, from one rule
   (`services/policies.py`) shared by the badge, checkout, the Cancel button and the terms.
4. **A person is one tap away.** "Ask the hotel on WhatsApp" with the dates and a reference code, before booking.
5. **No dark patterns.** No generated ratings, no "only N left", no countdowns, no claims we cannot show. Counts
   come from real places only, never demo ones.
6. **Thumb-first and accessible.** Designed at 375 px first; touch targets ≥ 44 px; WCAG AA contrast; works without JavaScript.
7. **Nothing leads nowhere.** A section or a header pillar appears once it has real content and a page behind it.

## Typography

- **EB Garamond** (serif), regular weight and italic, set large and close: place names, headings, stories.
- **Onest** (sans): interface, labels, forms, prices and terms; labels in spaced small capitals.
- Both carry French and Portuguese accents and the Fon and Baoulé letters ɛ ɔ ɖ, upper and lower case (checked in the
  browser on 14 Dec 2026; Fraunces and Plus Jakarta Sans, the fonts before V3, had none of them).
- Chinese: both families fall back to one Chinese typeface (`--font-cjk-sans`). Google Fonts never holds the page
  back (it is blocked in mainland China).
- The hotel class is written as words ("4-star"): the star symbol is kept for Fichua's own mark.
- Swap fonts in `templates/base.html` (Google Fonts link) and the `--font-*` tokens.

## Photography

Real photos of the place, captioned with what they show; a host portrait at the property; no stock images
presented as real places. A free photo (a type of stay's picture) is credited where it shows and never captioned as a
place it may not be. Overlays on photos stay light enough for the photo to lead.

The founder's own photographs (V3, `services/photos.py`) open the home page, About, How it works and the owners' page,
and carry Our story, Why Fichua? and the hosts' band. They show kinds of places (a lake shore, a thatched pavilion, a
small hotel among palms, a dhow, a mangrove walk, a lake at evening), so they are described in the four languages and
never named as a place. Where each was taken, and who took it, is the founder's to confirm before any credit shows
[TODO: confirm]. They are saved as WebP at 640 to 1920 px with a 1280 px JPEG for older browsers.

A stay's own photos (V3.1, `static/js/gallery.js`): on a stay's page, a mosaic on wider screens (the first photo large,
up to four beside it, "See all n photos") and one photo at a time edge to edge on phones, with a count; every photo opens
full screen on a deep ground (arrows, swipe, Esc), at the full size the owner uploaded. A place card shows one photo at a
time with a count and, under a mouse, two arrows. Without the script the photos stay a swipeable strip.

## Experiments

Open any guest page with `?theme=aurora` to compare with the earlier dark glass look. Add more variants as
`[data-theme="name"] { … }` blocks in `tokens.css`.
