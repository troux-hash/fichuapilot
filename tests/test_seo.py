"""Search engines and AI assistants (9 Dec 2026): each language has its own address, the home page says who Fichua is,
and the sitemap and robots.txt agree. Since 10 Dec: robots.txt reads the same to every reader, a page names the address
of the language it shows, the language menu links straight to each language's address, addresses end without a slash,
and pages carry breadcrumbs, their lists and Help's answers as schema.org data."""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET
from urllib.robotparser import RobotFileParser

from fastapi.testclient import TestClient

from fichua import i18n
from fichua.main import app

BASE = "http://testserver"
LANG_TAGS = ("en", "fr", "zh-Hans", "pt-BR", "x-default")


def links(page: str) -> tuple[list[str], dict[str, str]]:
    """The canonical addresses and the hreflang alternates in a page's head (the language switch's links aren't these)."""
    canonical = re.findall(r'<link rel="canonical" href="([^"]+)">', page)
    return canonical, dict(re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">', page))


def data(page: str, kind: str) -> dict:
    """The page's one schema.org block of this @type."""
    found = [d for d in (json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.+?)</script>', page, re.S))
             if d.get("@type") == kind]
    assert len(found) == 1, (kind, len(found))
    return found[0]


def test_each_language_has_its_own_address():
    page = TestClient(app).get("/destinations/rwanda?lang=fr").text
    canonical, alternates = links(page)
    assert 'lang="fr"' in page and canonical == [f"{BASE}/destinations/rwanda?lang=fr"]
    assert alternates == {"en": f"{BASE}/destinations/rwanda", "fr": f"{BASE}/destinations/rwanda?lang=fr",
                          "zh-Hans": f"{BASE}/destinations/rwanda?lang=zh", "pt-BR": f"{BASE}/destinations/rwanda?lang=pt",
                          "x-default": f"{BASE}/destinations/rwanda"}
    canonical, alternates = links(TestClient(app).get("/").text)
    assert canonical == [f"{BASE}/"] and tuple(alternates) == LANG_TAGS and alternates["zh-Hans"] == f"{BASE}/?lang=zh"
    # A filtered list is the one page. A crawler, which sends no language, gets English at the plain address.
    crawler = TestClient(app).get("/stays?where=all")
    assert links(crawler.text)[0] == [f"{BASE}/stays"] and crawler.headers["content-language"] == "en"


def test_a_page_names_the_address_of_the_language_it_shows():
    """The plain address follows the visitor's cookie or browser, so it says which language it shows, names that
    language's address as canonical, and tells caches it differs by visitor. An address with ?lang= is the same for all."""
    french = TestClient(app, headers={"Accept-Language": "fr-FR,fr;q=0.9"}).get("/stays?where=all")
    assert '<html lang="fr"' in french.text and links(french.text)[0] == [f"{BASE}/stays?lang=fr"]
    assert french.headers["content-language"] == "fr" and french.headers["vary"] == "Accept-Language, Cookie"
    chinese = TestClient(app, cookies={"lang": "zh"}).get("/")
    assert links(chinese.text)[0] == [f"{BASE}/?lang=zh"] and chinese.headers["content-language"] == "zh-Hans"
    english = TestClient(app, cookies={"lang": "fr"}).get("/destinations?lang=en")
    assert links(english.text)[0] == [f"{BASE}/destinations"] and english.headers["content-language"] == "en"
    assert "vary" not in english.headers and "vary" not in TestClient(app).get("/partners").headers


def test_english_only_private_and_missing_pages_name_no_languages():
    canonical, alternates = links(TestClient(app).get("/terms?lang=fr").text)
    assert canonical == [f"{BASE}/terms"] and alternates == {}
    assert links(TestClient(app).get("/partners").text) == ([f"{BASE}/partners"], {})
    for path in ("/manage", "/where", "/destinations/nowhere"):
        assert links(TestClient(app).get(path).text) == ([], {}), path
    # The legal texts are in English inside a page whose menus may not be, and say so.
    terms = TestClient(app, cookies={"lang": "fr"}).get("/terms").text
    assert '<html lang="fr"' in terms and '<article class="container legal" lang="en">' in terms


def test_the_language_menu_links_to_each_language_address():
    """Straight to the page's own address in each language (no redirect), keeping its search; the English-only
    portal's menu still goes through /lang/, which remembers the choice for the pages that have it."""
    page = TestClient(app).get("/stays?where=all&kind=water&lang=pt").text
    menu = re.findall(r'<a href="([^"]+)" hreflang="[^"]+" lang="[^"]+"', page)
    assert menu == [f"/stays?where=all&amp;kind=water&amp;lang={code}" for code in i18n.LANGS]
    assert "/lang/" not in page
    portal = re.findall(r'<a href="([^"]+)" hreflang="[^"]+" lang="[^"]+"', TestClient(app).get("/partners/terms").text)
    assert portal[1] == "/lang/fr?next=%2Fpartners%2Fterms"


def test_an_address_ending_in_a_slash_moves_for_good():
    guest = TestClient(app)
    r = guest.get("/destinations/rwanda/?lang=fr", follow_redirects=False)
    assert r.status_code == 308 and r.headers["location"] == f"{BASE}/destinations/rwanda?lang=fr"
    assert guest.get("/", follow_redirects=False).status_code == 200
    r = guest.get(f"{BASE}//elsewhere.example/", follow_redirects=False)  # never off the site
    assert r.status_code == 308 and r.headers["location"] == f"{BASE}/elsewhere.example"


def test_a_language_in_the_address_carries_on():
    guest = TestClient(app)
    first = guest.get("/stays?lang=pt")
    assert 'lang="pt-BR"' in first.text and "lang=pt" in first.headers.get("set-cookie", "")
    assert "lang=" not in guest.get("/stays?lang=pt").headers.get("set-cookie", "")  # already remembered
    assert 'lang="pt-BR"' in guest.get("/help").text
    assert "lang=" not in TestClient(app).get("/partners?lang=fr").headers.get("set-cookie", "")  # stays English


def test_the_sitemap_lists_each_language_and_the_taxes_page():
    root = ET.fromstring(TestClient(app).get("/sitemap.xml").text)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9", "x": "http://www.w3.org/1999/xhtml"}
    entries = {u.findtext("s:loc", namespaces=ns): u for u in root.findall("s:url", ns)}
    assert {f"{BASE}/taxes", f"{BASE}/taxes?lang=fr", f"{BASE}/?lang=zh", f"{BASE}/terms"} <= set(entries)
    assert f"{BASE}/terms?lang=fr" not in entries and f"{BASE}/partners?lang=pt" not in entries
    home = {link.get("hreflang"): link.get("href") for link in entries[f"{BASE}/?lang=pt"].findall("x:link", ns)}
    assert home == {"en": f"{BASE}/", "fr": f"{BASE}/?lang=fr", "zh-Hans": f"{BASE}/?lang=zh",
                    "pt-BR": f"{BASE}/?lang=pt", "x-default": f"{BASE}/"}
    assert not entries[f"{BASE}/terms"].findall("x:link", ns)


def test_robots_reads_the_same_to_every_crawler():
    """Google, Bing and the standard take the longest matching rule; Python's robotparser, which many small agents
    use, takes the first. Both must keep bookings, payments and the portals out, and let the partner terms in."""
    robots = TestClient(app).get("/robots.txt").text
    assert "Allow: /partners/terms" in robots and "Disallow: /partners/" in robots
    first = RobotFileParser()
    first.parse(robots.splitlines())
    rules = [(kind.lower() == "allow", rule.strip()) for kind, rule in
             (line.split(":", 1) for line in robots.splitlines() if line.lower().startswith(("allow:", "disallow:")))]

    def longest(path: str) -> bool:
        return max(((len(rule), allow) for allow, rule in rules if path.startswith(rule)), default=(0, True))[1]

    expected = {"/": True, "/stays": True, "/destinations/rwanda": True, "/partners": True, "/partners/terms": True,
                "/partners/dashboard": False, "/admin": False, "/book/x": False, "/pay/x": False,
                "/bookings/FCH123": False, "/manage": False, "/my-bookings": False, "/api/health": False}
    for path, allowed in expected.items():
        assert first.can_fetch("GPTBot", f"{BASE}{path}") is allowed and longest(path) is allowed, path


def test_the_home_page_says_who_fichua_is():
    page = TestClient(app).get("/?lang=fr").text
    org, site = json.loads(re.search(r'<script type="application/ld\+json">(.+?)</script>', page, re.S)[1])["@graph"]
    i18n.use("fr")
    motto = i18n.t("Our currency is trust.")
    i18n.use("en")
    assert org["@type"] == "Organization" and org["name"] == "Fichua" and org["url"] == f"{BASE}/"
    assert org["logo"] == f"{BASE}/static/img/brand/icon-512.png" and org["slogan"] == motto != "Our currency is trust."
    assert site["@type"] == "WebSite" and site["inLanguage"] == ["en", "fr", "zh-Hans", "pt-BR"]
    assert site["publisher"] == {"@id": org["@id"]}
    # Private and missing pages: none. The English-only pages have their breadcrumbs since 14 Dec 2026 (the SEO brief:
    # breadcrumbs on every page; test_discoverability), and nothing more.
    for path in ("/manage", "/destinations/nowhere"):
        assert "application/ld+json" not in TestClient(app).get(path).text, path
    terms = re.findall(r'<script type="application/ld\+json">(.+?)</script>', TestClient(app).get("/terms").text, re.S)
    assert [json.loads(d)["@type"] for d in terms] == ["BreadcrumbList"]


def test_breadcrumbs_lead_down_by_country_in_the_page_language():
    page = TestClient(app).get("/destinations/rwanda?lang=fr").text
    crumbs = data(page, "BreadcrumbList")["itemListElement"]
    assert [(c["position"], c["name"], c["item"]) for c in crumbs] == [
        (1, "Fichua", f"{BASE}/?lang=fr"), (2, "Destinations", f"{BASE}/destinations?lang=fr"),
        (3, "Rwanda", f"{BASE}/destinations/rwanda?lang=fr")]
    # The country's places, in the page's order: each is its own step under the country, never under its town.
    places = data(page, "ItemList")
    assert places["numberOfItems"] == len(places["itemListElement"]) > 0
    first = places["itemListElement"][0]
    assert first["position"] == 1 and first["url"].startswith(f"{BASE}/stays/rwanda/") and first["url"].endswith("?lang=fr")
    place = TestClient(app).get(first["url"].removeprefix(BASE)).text
    assert [c["name"] for c in data(place, "BreadcrumbList")["itemListElement"]] == ["Fichua", "Destinations", "Rwanda",
                                                                                    first["name"]]
    assert data(place, "BreadcrumbList")["itemListElement"][3]["item"] == first["url"]
    # A page one step down has its own step; Destinations lists the countries that are open.
    help_crumbs = data(TestClient(app).get("/help").text, "BreadcrumbList")["itemListElement"]
    assert [(c["name"], c["item"]) for c in help_crumbs] == [("Fichua", f"{BASE}/"), ("Help & contact", f"{BASE}/help")]
    countries = data(TestClient(app).get("/destinations").text, "ItemList")["itemListElement"]
    assert [(c["name"], c["url"]) for c in countries] == [("Rwanda", f"{BASE}/destinations/rwanda")]  # the others: soon


def test_a_search_lists_the_places_it_shows():
    page = TestClient(app).get("/stays?where=all&dates=any").text
    shown = list(dict.fromkeys(re.findall(r'href="(/stays/[a-z-]+/[a-z0-9-]+/[a-z0-9-]+)', page)))
    listed = [i["url"].removeprefix(BASE) for i in data(page, "ItemList")["itemListElement"]]
    assert listed and set(listed) <= set(shown)


def test_help_gives_its_answers_as_questions_and_answers():
    page = TestClient(app).get("/help").text
    faq = data(page, "FAQPage")["mainEntity"]
    assert len(faq) == page.count('<details class="faq__item" data-faq-item>') >= 15
    assert faq[0]["name"] == "What is Fichua?"  # questions about Fichua itself come first (14 Dec 2026)
    assert faq[6] == {"@type": "Question", "name": "Do I need an account to book?", "acceptedAnswer": {
        "@type": "Answer", "text": "No. You book with your name, email and WhatsApp number, and you get your booking "
                                   "page and your Fichua reference straight away."}}
    found = next(q["acceptedAnswer"]["text"] for q in faq if q["name"] == "How do I find my booking again?")
    assert found.startswith("Open Manage booking") and found.endswith("Find your booking") and "<" not in found
    french = data(TestClient(app).get("/help?lang=fr").text, "FAQPage")["mainEntity"]
    i18n.use("fr")
    question = i18n.t("Do I need an account to book?")
    i18n.use("en")
    assert french[6]["name"] == question != "Do I need an account to book?"
