"""What search engines, AI assistants and link previews read (Brief 2 §10).

Facts only: no ratings (Fichua shows only reviews from verified stays, and none exist yet) and no offer
markup, since a bookable price depends on the dates someone picks.
"""
from __future__ import annotations

from urllib.parse import urlsplit
from xml.sax.saxutils import escape

from .. import i18n
from ..config import settings
from ..db import Connection
from . import catalog, currency, destinations

LODGING_TYPES = {"Hotel": "Hotel", "Boutique": "Hotel", "Resort": "Resort"}  # everything else: LodgingBusiness
PUBLIC_PAGES = ["/", "/about", "/how-it-works", "/stays", "/destinations",
                *(destinations.path(c) for c in destinations.COUNTRIES), "/help", "/taxes", "/partners", "/terms",
                "/privacy", "/partners/terms", "/facts"]
PRIVATE_PATHS = ["/admin", "/partners/", "/book", "/pay/", "/bookings/", "/manage", "/my-bookings", "/api/"]
# What search engines and AI assistants index (9 Dec 2026): every page here is written in all four languages, except
# the legal texts, the partner page and the plain-text facts (14 Dec 2026), which are in English only. Places live under
# /stays/, hosts under /hosts/.
ENGLISH_ONLY = ("/partners", "/terms", "/privacy", "/partners/terms", "/facts")
INDEXED = ("/", "/about", "/how-it-works", "/stays", "/destinations", "/help", "/taxes", "/hosts", *ENGLISH_ONLY)
INDEXED_SECTIONS = ("/stays/", "/destinations/", "/hosts/")
# The pages one step below the home page, by the name the header or the footer gives them (10 Dec 2026). The page for
# hotels and lodges and the legal pages joined on 14 Dec 2026, so every page below the home page has its breadcrumbs;
# the partner terms sit under the page for hotels and lodges.
SECTIONS = {"/stays": "Hotels & stays", "/destinations": "Destinations", "/hosts": "Meet the hosts",
            "/help": "Help & contact", "/taxes": "Taxes by country", "/partners": "List your place",
            "/partners/terms": "Partner terms", "/terms": "Terms", "/privacy": "Privacy"}
# When each public page last changed what it says, for the sitemap's lastmod (14 Dec 2026). IndexNow sends a page again
# when its date moves (services/indexnow.py), so set a page's date whenever you change its words, and only then: search
# engines stop trusting dates that move without a change. Places carry their own (hotels.updated_at).
UPDATED = dict.fromkeys(PUBLIC_PAGES, "2026-12-14")
# V3, the editorial design (15 Dec 2026): the founder's photographs, described in four languages, open these pages; the
# home page's countries gained their "Destinations" label and its opening lost the free photo's credit.
UPDATED.update(dict.fromkeys(("/", "/about", "/how-it-works", "/partners"), "2026-12-15"))
# V3.1 (15 Dec 2026): a search that finds nothing, with nothing wider to offer, no longer ends on "Try:".
UPDATED["/stays"] = "2026-12-15"
# The search asks the country first (19 Dec 2026): the home page's new question, and the results' heading in that order.
UPDATED.update(dict.fromkeys(("/", "/stays"), "2026-12-19"))
# The countries in the founder's order, Rwanda, Botswana, Benin, Côte d'Ivoire (19 Dec 2026): the home page,
# Destinations and each country's "Other destinations"; Botswana's own page gained its introduction and description.
UPDATED.update(dict.fromkeys(("/destinations", *(destinations.path(c) for c in destinations.COUNTRIES)), "2026-12-19"))
# Search engines and AI assistants, named so it is plain that they are welcome (14 Dec 2026): search, answers and
# training. They share the one group of rules with every other crawler, so the private paths stay private for them too.
CRAWLERS = ["Googlebot", "Bingbot", "Google-Extended", "GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot",
            "Claude-SearchBot", "Claude-User", "PerplexityBot", "Perplexity-User", "Applebot", "Applebot-Extended"]


def absolute(url: str | None, base: str) -> str | None:
    if not url:
        return None
    return url if url.startswith(("http://", "https://")) else base.rstrip("/") + "/" + url.lstrip("/")


def summary(hotel: dict) -> str:
    """One quotable sentence: what the place is and where, in the words a search result or assistant shows. Where
    is the country: places are presented by country, never by town (5 Dec 2026)."""
    kind = (hotel.get("property_type") or "hotel").lower()
    stars = f"{hotel['star_rating']}-star " if hotel.get("star_rating") else ""
    where = f" in {hotel['country']}" if hotel.get("country") else ""
    return f"{hotel['name']} is a {stars}{kind}{where}, reviewed by the Fichua team. Book at one all-in price."


def lodging(hotel: dict, rooms: list[dict], url: str, base: str) -> dict:
    """schema.org data for a hotel page."""
    prices = sorted(r["base_price"] for r in rooms if r.get("base_price"))
    data = {
        "@context": "https://schema.org",
        "@type": LODGING_TYPES.get(hotel.get("property_type") or "Hotel", "LodgingBusiness"),
        "name": hotel["name"],
        "url": url,
        "description": hotel.get("description") or None,
        "image": [absolute(i, base) for i in (hotel.get("images") or [])[:5]] or None,
        "address": {"@type": "PostalAddress", "streetAddress": hotel.get("address") or None,
                    "addressLocality": hotel.get("city"), "addressCountry": hotel.get("country")},
        "checkinTime": hotel.get("check_in_time") or None,
        "checkoutTime": hotel.get("check_out_time") or None,
        "petsAllowed": bool(hotel.get("pets_allowed")),
        "smokingAllowed": bool(hotel.get("smoking_allowed")),
        "amenityFeature": [{"@type": "LocationFeatureSpecification", "name": a, "value": True}
                           for a in hotel.get("amenities") or []] or None,
    }
    if hotel.get("lat") is not None and hotel.get("lng") is not None:
        data["geo"] = {"@type": "GeoCoordinates", "latitude": hotel["lat"], "longitude": hotel["lng"]}
    if hotel.get("star_rating"):
        data["starRating"] = {"@type": "Rating", "ratingValue": hotel["star_rating"]}
    if prices:
        low, high = currency.usd(prices[0]), currency.usd(prices[-1])
        data["priceRange"] = f"{low}–{high} a night" if low != high else f"{low} a night"
    return {k: v for k, v in data.items() if v is not None}


def indexed(path: str) -> bool:
    return path in INDEXED or path.startswith(INDEXED_SECTIONS)


def translated(path: str) -> bool:
    return indexed(path) and path not in ENGLISH_ONLY


def in_language(url: str, code: str) -> str:
    """A page's address in one language: English plain, the others with ?lang=, which i18n.lang_of reads before the
    cookie and the browser's languages. So each language has an address of its own that search engines can index."""
    return url if code == "en" else f"{url}?lang={code}"


def address(base: str, path: str, lang: str) -> str:
    """A page's address in the language it is shown in: its own in that language if the page is translated, else its
    only one."""
    return in_language(base + path, lang) if translated(path) else base + path


def head_links(request, base: str, lang: str, canonical: str | None = None) -> list[dict]:
    """The page's canonical address and, on translated pages, the same page in each language with hreflang. The
    canonical is the address of the language the page is shown in: the plain address follows the visitor's choice or
    browser, so French shown there names the French address (10 Dec 2026), while search engines, which send neither,
    get English. A page that sets its canonical address (places, hosts, countries) keeps its path; any other page is
    its own path without the query, so filtered lists count as the one page."""
    path = urlsplit(canonical).path if canonical else request.url.path
    if not indexed(path):
        return []
    url = base + path
    if not translated(path):
        return [{"rel": "canonical", "href": url}]
    links = [{"rel": "canonical", "href": in_language(url, lang)}]
    links += [{"rel": "alternate", "hreflang": i18n.HTML_LANG[c], "href": in_language(url, c)} for c in i18n.LANGS]
    return links + [{"rel": "alternate", "hreflang": "x-default", "href": url}]


def section(path: str) -> list[tuple[str, str]]:
    """Where a page below the home page sits, for breadcrumbs: its name, in the page's language. A page inside another
    one listed here (the partner terms, inside the page for hotels and lodges) gets that page's step first."""
    if path not in SECTIONS:
        return []
    parent = path.rsplit("/", 1)[0]
    return (section(parent) if parent in SECTIONS else []) + [(i18n.t(SECTIONS[path]), path)]


def breadcrumbs(base: str, lang: str, trail: list[tuple[str, str]]) -> dict:
    """The way down to a page from the home page (BreadcrumbList), as search results show it, each step at its address
    in the page's language. `trail` is the steps after the home page: (name, path)."""
    steps = [(settings.app_name, "/"), *trail]
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": n, "name": name, "item": address(base, path, lang)}
        for n, (name, path) in enumerate(steps, 1)]}


def item_list(base: str, lang: str, items: list[tuple[str, str]]) -> dict:
    """What a list page shows, in its order (ItemList): the places on a search or a country, the countries open on
    Destinations. `items` are (name, path)."""
    return {"@context": "https://schema.org", "@type": "ItemList", "numberOfItems": len(items), "itemListElement": [
        {"@type": "ListItem", "position": n, "name": name, "url": address(base, path, lang)}
        for n, (name, path) in enumerate(items, 1)]}


def site(base: str, description: str, slogan: str, same_as: list[str] | None = None) -> dict:
    """Who Fichua is, for search engines and AI assistants (on the home page): only facts anyone can check. The
    description is the founder's definition (services/about.py); sameAs lists Fichua's own profiles elsewhere, once
    there are any."""
    organization = {"@type": "Organization", "@id": f"{base}/#organization", "name": settings.app_name,
                    "url": f"{base}/", "logo": f"{base}/static/img/brand/icon-512.png", "slogan": slogan,
                    "description": description}
    if same_as:
        organization["sameAs"] = same_as
    return {"@context": "https://schema.org", "@graph": [
        organization,
        {"@type": "WebSite", "@id": f"{base}/#website", "name": settings.app_name, "url": f"{base}/",
         "inLanguage": [i18n.HTML_LANG[c] for c in i18n.LANGS], "publisher": {"@id": f"{base}/#organization"}}]}


def _attr(text: str) -> str:
    return escape(text, {'"': "&quot;"})


def entries(conn: Connection) -> list[tuple[str, str | None]]:
    """Every public page, place and host who chose to be seen, with when a place last changed (for the sitemap's
    lastmod, and for IndexNow to see what changed: services/indexnow.py)."""
    rows = conn.all(f"SELECT id, name, city, country, updated_at FROM hotels h WHERE {catalog.LISTED} ORDER BY id")
    urls = [(path, UPDATED.get(path)) for path in PUBLIC_PAGES]
    urls += [(catalog.hotel_path(r), str(r.get("updated_at") or "") or None) for r in rows]
    hosts = conn.all(f"SELECT id, host_name FROM hotels h WHERE {catalog.LISTED} "
                     "AND host_consent_at IS NOT NULL AND TRIM(COALESCE(host_name, '')) <> '' ORDER BY id")
    if hosts:  # Meet the hosts and each host's page, only once a host has chosen to be seen
        urls.append(("/hosts", None))
        urls += [(destinations.host_path({"id": r["id"], "host": {"name": r["host_name"]}}), None) for r in hosts]
    return urls


def addresses(base: str, path: str) -> list[str]:
    """Where a page is read: once in each language when it's translated (English at the plain address), else once."""
    return [in_language(base + path, c) for c in i18n.LANGS] if translated(path) else [base + path]


def sitemap(conn: Connection, base: str) -> str:
    """Every public page (entries()). A translated page is listed in each language, each entry naming all four (and
    English as the default), as search engines ask."""
    items = []
    for path, modified in entries(conn):
        lastmod = f"<lastmod>{modified[:10]}</lastmod>" if modified else ""
        if not translated(path):
            items.append(f"<url><loc>{escape(base + path)}</loc>{lastmod}</url>")
            continue
        alternates = "".join(f'<xhtml:link rel="alternate" hreflang="{i18n.HTML_LANG[c]}" '
                             f'href="{_attr(in_language(base + path, c))}"/>' for c in i18n.LANGS)
        alternates += f'<xhtml:link rel="alternate" hreflang="x-default" href="{_attr(base + path)}"/>'
        items += [f"<url><loc>{escape(url)}</loc>{lastmod}{alternates}</url>" for url in addresses(base, path)]
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">'
            + "".join(items) + "</urlset>\n")


def robots(base: str) -> str:
    """Crawlers and assistants welcome on public pages; bookings, payments and the portals stay out. The partner terms
    are public, so they're allowed inside /partners/. The narrowest rules come first and "Allow: /" last (10 Dec 2026):
    readers that take the longest matching rule (Google, Bing, the standard) and those that take the first (Python's
    robotparser, which many small agents use) then read the same thing. The crawlers named in CRAWLERS head the one
    group (14 Dec 2026): a group of their own would leave the private paths open to them."""
    lines = ["# Fichua: search engines and AI assistants are welcome on every public page; bookings, payments and the",
             "# hotel portal stay private. Plain facts: /facts and /llms.txt",
             *(f"User-agent: {name}" for name in CRAWLERS), "User-agent: *", "Allow: /partners/terms",
             *(f"Disallow: {p}" for p in PRIVATE_PATHS), "Allow: /"]
    return "\n".join(lines + [f"Sitemap: {base}/sitemap.xml", ""])
