"""Search engines and AI assistants (9 Dec 2026): each language has its own address, the home page says who Fichua is,
and the sitemap and robots.txt agree."""
from __future__ import annotations

import json
import re
import xml.etree.ElementTree as ET

from fastapi.testclient import TestClient

from fichua import i18n
from fichua.main import app

BASE = "http://testserver"
LANG_TAGS = ("en", "fr", "zh-Hans", "pt-BR", "x-default")


def links(page: str) -> tuple[list[str], dict[str, str]]:
    """The canonical addresses and the hreflang alternates in a page's head (the language switch's links aren't these)."""
    canonical = re.findall(r'<link rel="canonical" href="([^"]+)">', page)
    return canonical, dict(re.findall(r'<link rel="alternate" hreflang="([^"]+)" href="([^"]+)">', page))


def test_each_language_has_its_own_address():
    page = TestClient(app).get("/destinations/rwanda?lang=fr").text
    canonical, alternates = links(page)
    assert 'lang="fr"' in page and canonical == [f"{BASE}/destinations/rwanda?lang=fr"]
    assert alternates == {"en": f"{BASE}/destinations/rwanda", "fr": f"{BASE}/destinations/rwanda?lang=fr",
                          "zh-Hans": f"{BASE}/destinations/rwanda?lang=zh", "pt-BR": f"{BASE}/destinations/rwanda?lang=pt",
                          "x-default": f"{BASE}/destinations/rwanda"}
    canonical, alternates = links(TestClient(app).get("/").text)
    assert canonical == [f"{BASE}/"] and tuple(alternates) == LANG_TAGS and alternates["zh-Hans"] == f"{BASE}/?lang=zh"
    # A filtered list is the one page; a browser's language doesn't change the address.
    french_browser = TestClient(app, headers={"Accept-Language": "fr"})
    assert links(french_browser.get("/stays?where=all").text)[0] == [f"{BASE}/stays"]


def test_english_only_private_and_missing_pages_name_no_languages():
    canonical, alternates = links(TestClient(app).get("/terms?lang=fr").text)
    assert canonical == [f"{BASE}/terms"] and alternates == {}
    assert links(TestClient(app).get("/partners").text) == ([f"{BASE}/partners"], {})
    for path in ("/manage", "/where", "/destinations/nowhere"):
        assert links(TestClient(app).get(path).text) == ([], {}), path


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


def test_robots_lets_crawlers_read_the_partner_terms_only():
    robots = TestClient(app).get("/robots.txt").text
    assert "Allow: /partners/terms" in robots and "Disallow: /partners/" in robots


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
    assert "application/ld+json" not in TestClient(app).get("/help").text
