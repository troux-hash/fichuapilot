"""Search and AI discoverability (14 Dec 2026): the founder's definition everywhere it should be and in step with the
countries, titles and descriptions that fit search results, About, How it works, the questions about Fichua on Help,
plain facts for AI assistants, the crawlers named in robots.txt, and a date on every page in the sitemap."""
import json
import re
from html import unescape
from urllib import robotparser

from fastapi.testclient import TestClient

from fichua import i18n
from fichua.main import app
from fichua.services import about, destinations, kinds, seo

BASE = "http://testserver"
LANGS = ("en", "fr", "zh", "pt")


def get(path: str, lang: str = "en", **kw):
    return TestClient(app).get(path, params={"lang": lang}, **kw)


def head(page: str) -> dict:
    title = unescape(re.search(r"<title>(.*?)</title>", page, re.S).group(1).strip())
    description = unescape(re.search(r'<meta name="description" content="([^"]*)"', page).group(1))
    return {"title": title, "description": description, "h1": len(re.findall(r"<h1\b", page))}


def data(page: str) -> list[dict]:
    return [json.loads(unescape(m)) for m in re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)]


def texts(value):
    """Every {'en': …} in a structure, for the four-language check."""
    if isinstance(value, dict):
        if "en" in value and all(isinstance(v, str) for v in value.values()):
            yield value
        else:
            for v in value.values():
                yield from texts(v)
    elif isinstance(value, list):
        for v in value:
            yield from texts(v)


def test_the_definition_names_the_countries_as_they_stand():
    where = about.WHERE["en"]
    onboarding, soon = where.split(". ", 1)
    for c in destinations.COUNTRIES:
        name = c["name"].replace("'", "’")
        assert name in (soon if c.get("soon") else onboarding), name
    assert about.DEFINITION["en"] == ("Fichua is a safe, secure and transparent booking platform for small, independent "
                                      "hotels and lodges. Currently onboarding in Rwanda. Botswana, Benin and Côte "
                                      "d’Ivoire coming soon.")


def test_new_words_come_in_four_languages():
    found = list(texts({k: v for k, v in vars(about).items() if k.isupper()}))
    found += list(texts([k.get("photo_alt") for k in kinds.KINDS]))
    found += list(texts([c.get("intro") for c in destinations.COUNTRIES]))
    assert len(found) > 40
    for item in found:
        assert set(item) == set(LANGS) and all(v.strip() for v in item.values()), item["en"]


def test_the_home_page_says_what_fichua_is_in_each_language():
    for lang in LANGS:
        page = get("/", lang).text
        h = head(page)
        assert h["title"] == about.HOME_TITLE[lang] and h["title"].startswith("Fichua – ") and len(h["title"]) < 60
        assert h["description"] == about.SHORT[lang] and len(h["description"]) < 160 and h["h1"] == 1
        body = page.split('<main id="main">', 1)[1]
        assert about.DEFINITION[lang] in unescape(body), lang  # visible near the top, above the promises
        assert body.index("promise-strip__about") < body.index("promise-strip__list")
        organization = next(d for d in data(page) if "@graph" in d)["@graph"][0]
        assert organization["description"] == about.DEFINITION[lang] and "sameAs" not in organization
    # Every photo says what it shows (Bing, 13 Dec 2026); the tiles stay hidden from screen readers.
    page = get("/").text
    alts = re.findall(r'<img src="[^"]+"[^>]*? alt="([^"]*)"', page.split('class="type-picks"', 1)[1].split("</form>")[0])
    assert len(alts) == len(kinds.KINDS) and all(alts)
    # The opening photograph is the founder's own (V3, 14 Dec 2026), described and never named as a place.
    from fichua.services import photos
    assert f'alt="{photos.PHOTOS["lake-shore"]["alt"]["en"]}"' in page.split('class="lead"', 1)[1].split("</section>", 1)[0]


def test_about_and_how_it_works_in_four_languages():
    seen = set()
    for path, h1, needles in (
            ("/about", about.ABOUT_NAME, ["Fichua is built at the Massachusetts Institute of Technology (MIT)",
                                          "No one can pay to rank higher.", "7% commission", "Business licence",
                                          about.STORY_LEDE["en"]]),
            ("/how-it-works", about.HOW_H1, ["Book and pay in full", "Join with an invitation", "Fichua adds each tax",
                                             "Ask your host on WhatsApp before you book."])):
        for lang in LANGS:
            r = get(path, lang)
            assert r.status_code == 200, (path, lang)
            h = head(r.text)
            assert h["h1"] == 1 and unescape(re.search(r"<h1[^>]*>(.*?)</h1>", r.text).group(1)) == h1[lang]
            assert len(h["description"]) < 160 and (h["title"], h["description"]) not in seen
            seen.add((h["title"], h["description"]))
            assert f'rel="canonical" href="{seo.in_language(BASE + path, lang)}"' in r.text
            crumbs = next(d for d in data(r.text) if d.get("@type") == "BreadcrumbList")["itemListElement"]
            assert [c["name"] for c in crumbs] == ["Fichua", about.ABOUT_NAME[lang] if path == "/about" else about.HOW_NAME[lang]]
        page = get(path).text
        for needle in needles:
            assert needle in unescape(page), (path, needle)
    assert about.DEFINITION["en"] in unescape(get("/about").text)
    r = TestClient(app).get("/faq", params={"lang": "fr"}, follow_redirects=False)  # the address people guess
    assert r.status_code == 301 and r.headers["location"] == "/help?lang=fr"


def test_help_answers_the_questions_about_fichua_first():
    for lang in ("en", "fr"):
        faq = next(d for d in data(get("/help", lang).text) if d.get("@type") == "FAQPage")["mainEntity"]
        assert len(faq) >= 12
        assert [q["name"] for q in faq[:6]] == [about.FAQ[k][lang] for k in ("what", "checks", "safe", "where", "money", "list")]
        assert faq[0]["acceptedAnswer"]["text"].startswith(about.DEFINITION[lang])
        assert "<" not in json.dumps(faq)


def test_every_page_below_the_home_page_has_breadcrumbs():
    """The brief: BreadcrumbList on every page. The home page is the first step of everyone else's."""
    for path in seo.PUBLIC_PAGES:
        if path in ("/", "/facts"):
            continue
        r = get(path)
        assert r.status_code == 200, path
        crumbs = [d for d in data(r.text) if d.get("@type") == "BreadcrumbList"]
        assert len(crumbs) == 1, path
        steps = crumbs[0]["itemListElement"]
        assert steps[0]["item"] == f"{BASE}/" and steps[-1]["item"].split("?")[0] == f"{BASE}{path}", path
    steps = next(d for d in data(get("/partners/terms").text) if d.get("@type") == "BreadcrumbList")["itemListElement"]
    assert [s["name"] for s in steps] == ["Fichua", "List your place", "Partner terms"]
    assert [s["position"] for s in steps] == [1, 2, 3]


def test_plain_facts_for_ai_assistants():
    facts = get("/facts")
    assert facts.status_code == 200 and facts.headers["content-type"].startswith("text/plain")
    text = facts.text
    assert f"What Fichua is: {about.DEFINITION['en']}" in text and "7% commission" in text
    for c in kinds.CHECKS:
        assert c["name"]["en"] in text
    for k in kinds.KINDS:
        assert k["name"]["en"] in text
    assert "{" not in text and "None" not in text and f"{BASE}/about" in text
    llms = get("/llms.txt")
    assert llms.headers["content-type"].startswith("text/plain") and llms.text.startswith("# Fichua\n\n> Fichua is a safe")
    assert f"[Facts]({BASE}/facts)" in llms.text and f"[About Fichua]({BASE}/about)" in llms.text
    # No <head> in plain text: the canonical address rides in a Link header, so the vercel.app copy points home.
    assert facts.headers["link"] == f'<{BASE}/facts>; rel="canonical"'
    assert llms.headers["link"] == f'<{BASE}/llms.txt>; rel="canonical"'


def test_robots_names_the_crawlers_and_keeps_the_private_paths_private():
    text = get("/robots.txt").text
    for name in ("GPTBot", "ClaudeBot", "PerplexityBot", "Google-Extended", "Bingbot", "OAI-SearchBot"):
        assert f"User-agent: {name}\n" in text
    rules = robotparser.RobotFileParser()
    rules.parse(text.splitlines())
    for agent in ("GPTBot", "ClaudeBot", "PerplexityBot", "Google-Extended", "Bingbot", "SomeNewBot"):
        for path in ("/", "/about", "/facts", "/llms.txt", "/help", "/partners", "/partners/terms", "/stays"):
            assert rules.can_fetch(agent, BASE + path), (agent, path)
        for path in ("/book?room=1", "/admin", "/partners/home", "/bookings/FCH1", "/api/health", "/manage"):
            assert not rules.can_fetch(agent, BASE + path), (agent, path)


def test_every_page_in_the_sitemap_has_a_date():
    xml = get("/sitemap.xml").text
    entries = re.findall(r"<url>(.*?)</url>", xml)
    assert entries and all("<lastmod>" in e for e in entries)
    locs = [re.search(r"<loc>(.*?)</loc>", e).group(1) for e in entries]
    for path in ("/about", "/how-it-works"):
        assert [u for u in locs if u.split("?")[0] == BASE + path] == [seo.in_language(BASE + path, c) for c in i18n.LANGS]
    assert locs.count(f"{BASE}/facts") == 1


def test_public_pages_have_their_own_description():
    found = {}
    for path in seo.PUBLIC_PAGES:
        if path == "/facts":
            continue
        h = head(get(path).text)
        assert h["h1"] == 1 and len(h["description"]) <= 160, (path, len(h["description"]))
        found.setdefault(h["description"], []).append(path)
    assert {d: p for d, p in found.items() if len(p) > 1} == {}


def test_rwanda_and_botswana_introduce_themselves_and_the_other_soon_countries_do_not():
    """Rwanda since 14 Dec 2026; Botswana, still coming soon, since 19 Dec 2026 (the founder's request)."""
    for slug, title in (("rwanda", "Rwanda, the land of a thousand hills"),
                        ("botswana", "Botswana, where the Kalahari meets the Okavango")):
        page = unescape(get(f"/destinations/{slug}").text)
        intro = page.split('class="place-section country-intro"', 1)[1].split("</section>", 1)[0]
        words = len(re.sub(r"<[^>]+>", " ", intro).split())
        assert title in intro and 150 <= words <= 300, (slug, words)
        assert "Our team reviews every place before it can take bookings." in intro
    for slug in ("benin", "cote-d-ivoire"):
        assert "country-intro" not in get(f"/destinations/{slug}").text
    assert "Le Rwanda, pays des mille collines" in unescape(get("/destinations/rwanda", "fr").text)
