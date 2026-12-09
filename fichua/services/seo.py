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
PUBLIC_PAGES = ["/", "/stays", "/destinations", *(destinations.path(c) for c in destinations.COUNTRIES), "/help",
                "/taxes", "/partners", "/terms", "/privacy", "/partners/terms"]
PRIVATE_PATHS = ["/admin", "/partners/", "/book", "/pay/", "/bookings/", "/manage", "/my-bookings", "/api/"]
# What search engines and AI assistants index (9 Dec 2026): every page here is written in all four languages, except
# the legal texts and the partner page, which are in English only. Places live under /stays/, hosts under /hosts/.
ENGLISH_ONLY = ("/partners", "/terms", "/privacy", "/partners/terms")
INDEXED = ("/", "/stays", "/destinations", "/help", "/taxes", "/hosts", *ENGLISH_ONLY)
INDEXED_SECTIONS = ("/stays/", "/destinations/", "/hosts/")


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


def head_links(request, base: str, canonical: str | None = None) -> list[dict]:
    """The page's canonical address (its own language's) and, on translated pages, the same page in each language with
    hreflang. A page that sets its canonical address (places, hosts, countries) keeps its path; any other page is its
    own path without the query, so filtered lists count as the one page."""
    path = urlsplit(canonical).path if canonical else request.url.path
    if not indexed(path):
        return []
    url = base + path
    if not translated(path):
        return [{"rel": "canonical", "href": url}]
    asked = request.query_params.get("lang")
    links = [{"rel": "canonical", "href": in_language(url, asked if asked in i18n.LANGS else "en")}]
    links += [{"rel": "alternate", "hreflang": i18n.HTML_LANG[c], "href": in_language(url, c)} for c in i18n.LANGS]
    return links + [{"rel": "alternate", "hreflang": "x-default", "href": url}]


def site(base: str, description: str, slogan: str) -> dict:
    """Who Fichua is, for search engines and AI assistants (on the home page): only facts anyone can check."""
    return {"@context": "https://schema.org", "@graph": [
        {"@type": "Organization", "@id": f"{base}/#organization", "name": settings.app_name, "url": f"{base}/",
         "logo": f"{base}/static/img/brand/icon-512.png", "slogan": slogan, "description": description},
        {"@type": "WebSite", "@id": f"{base}/#website", "name": settings.app_name, "url": f"{base}/",
         "inLanguage": [i18n.HTML_LANG[c] for c in i18n.LANGS], "publisher": {"@id": f"{base}/#organization"}}]}


def _attr(text: str) -> str:
    return escape(text, {'"': "&quot;"})


def sitemap(conn: Connection, base: str) -> str:
    """Every public page, place and host who chose to be seen. A translated page is listed in each language, each entry
    naming all four (and English as the default), as search engines ask."""
    rows = conn.all(f"SELECT id, name, city, country, updated_at FROM hotels h WHERE {catalog.LISTED} ORDER BY id")
    urls = [(path, None) for path in PUBLIC_PAGES]
    urls += [(catalog.hotel_path(r), str(r.get("updated_at") or "")[:10] or None) for r in rows]
    hosts = conn.all(f"SELECT id, host_name FROM hotels h WHERE {catalog.LISTED} "
                     "AND host_consent_at IS NOT NULL AND TRIM(COALESCE(host_name, '')) <> '' ORDER BY id")
    if hosts:  # Meet the hosts and each host's page, only once a host has chosen to be seen
        urls.append(("/hosts", None))
        urls += [(destinations.host_path({"id": r["id"], "host": {"name": r["host_name"]}}), None) for r in hosts]
    items = []
    for path, modified in urls:
        lastmod = f"<lastmod>{modified}</lastmod>" if modified else ""
        if not translated(path):
            items.append(f"<url><loc>{escape(base + path)}</loc>{lastmod}</url>")
            continue
        alternates = "".join(f'<xhtml:link rel="alternate" hreflang="{i18n.HTML_LANG[c]}" '
                             f'href="{_attr(in_language(base + path, c))}"/>' for c in i18n.LANGS)
        alternates += f'<xhtml:link rel="alternate" hreflang="x-default" href="{_attr(base + path)}"/>'
        items += [f"<url><loc>{escape(in_language(base + path, c))}</loc>{lastmod}{alternates}</url>"
                  for c in i18n.LANGS]
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">'
            + "".join(items) + "</urlset>\n")


def robots(base: str) -> str:
    """Crawlers and assistants welcome on public pages; bookings, payments and the portals stay out. The partner terms
    are public, so they're allowed inside /partners/ (the longest matching rule wins)."""
    lines = ["User-agent: *", "Allow: /", "Allow: /partners/terms"] + [f"Disallow: {p}" for p in PRIVATE_PATHS]
    return "\n".join(lines + [f"Sitemap: {base}/sitemap.xml", ""])
