# Fichua Design Principles

The single source of truth for **look and feel** is one file:
[`public/static/css/tokens.css`](../public/static/css/tokens.css). Change a token there and the product follows;
no component contains a raw colour, font or radius.

The direction comes from the December 2026 brief (*Fichua Website Strategy & Brand Experience*, V2), the earlier
experience briefs and the premium-tier personas: a page that reads like a well-edited travel magazine, where the place
and the people come before the price. *Fichua* is Swahili for "to reveal". The home page says **Find your reason to
go.**; the story says **Good should travel.** The words follow [docs/VOICE.md](../docs/VOICE.md).

## The identity (since 5 Dec 2026)

The logo: "fic" in forest and "hua" in sand, a soft, chunky serif; the icon is the sand "f" and its dot on forest.
Files, sizes and rules: [docs/BRAND_ASSETS.md](../docs/BRAND_ASSETS.md#the-fichua-logo).

| | Guest site | Partners + Admin ("Pro") |
|---|---|---|
| Mood | Warm, calm, photo-led | Quiet and practical; the owner's page is the hero |
| Ground | Linen `#F5F0E7` pages, linen-deep `#EDE4D3` bands, white cards | Linen page, white cards, ink sidebar |
| Text | Ink `#262D29` (12.4:1 on linen); muted `#5C655F` (5.3:1) | Same |
| Brand and trust | Forest `#305749`: links, seals, quiet buttons (7.2:1 on linen) | Forest for the one main action |
| Booking step | Accent deep `#A9552B` with white text (5.2:1), a pill: the one booking step per screen (search, book, pay) | — |
| Accent | Burnt orange `#C86D3E` for small marks only, never text (white on it is 3.7:1) | Same |
| Sand | `#B29A75`: the logo's "hua" and decoration on light grounds (2.4:1). On forest, small text uses sand-light `#D9C7A7` (4.9:1) | Same |
| Dark grounds | The footer on ink, Our story on forest; the tokens are re-scoped inside them | Ink sidebar |
| WhatsApp | WhatsApp green `#1F7A4D`, always labelled (4.7:1 on linen) | Same |

Corners: 12, 16 and 24 px; buttons are pills. Focus: a double ring, linen then forest, that shows on every ground,
plus a transparent outline for Windows high-contrast mode.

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

- **Fraunces** (serif), set soft (SOFT 100, WONK 0, regular weight): place names, headings, stories.
- **Plus Jakarta Sans** (sans): interface, labels, forms, prices and terms.
- Chinese: both families fall back to one Chinese typeface (`--font-cjk-sans`). Google Fonts never holds the page
  back (it is blocked in mainland China).
- The hotel class is written as words ("4-star"): the star symbol is kept for Fichua's own mark.
- Before launch, test the Fon and Baoulé letters (ɛ, ɔ, ɖ) with real names in both families.
- Swap fonts in `templates/base.html` (Google Fonts link) and the `--font-*` tokens.

## Photography

Real photos of the place, captioned with what they show; a host portrait at the property; no stock images
presented as real places. A free photo (the home page's hero, a type of stay's picture) is credited where it shows
and never captioned as a place it may not be. Overlays on photos stay light enough for the photo to lead.

## Experiments

Open any guest page with `?theme=aurora` to compare with the earlier dark glass look. Add more variants as
`[data-theme="name"] { … }` blocks in `tokens.css`.
