"""The countries in the founder's order, and Botswana introduced while it is still coming soon (19 Dec 2026).

The founder asked for Rwanda, Botswana, Benin, Côte d'Ivoire wherever the site lists the countries, and for a
description of Botswana written for the travellers Fichua serves and the words they search for
(docs/research/botswana.md). Botswana still can't be chosen in the search, and hosts there can't sign up yet."""
import html
import json
import re
from pathlib import Path

from fastapi.testclient import TestClient

from fichua import i18n
from fichua.fr import FR
from fichua.main import app
from fichua.pt import PT
from fichua.services import about, currency, destinations, seo
from fichua.zh import ZH

LANGS = ("en", "fr", "zh", "pt")
ORDER = ["Rwanda", "Botswana", "Benin", "Côte d'Ivoire"]


def guest() -> TestClient:
    return TestClient(app)  # its own cookies: a language in the address is remembered


def say(lang: str, en: str) -> str:
    return {"en": en, "fr": FR.get(en), "zh": ZH.get(en), "pt": PT.get(en)}[lang]


def names(lang: str) -> list[str]:
    """The countries as the pages show them in that language ("Côte d’Ivoire", "Bénin", "博茨瓦纳")."""
    return [say(lang, n).replace("'", "’") for n in ORDER]


def in_order(text: str, words: list[str]) -> bool:
    spots = [text.find(w) for w in words]
    return -1 not in spots and spots == sorted(spots)


def test_the_countries_come_in_the_founders_order_everywhere():
    assert [c["name"] for c in destinations.COUNTRIES] == ORDER
    for lang in LANGS:
        c = guest()
        home = html.unescape(c.get("/", params={"lang": lang}).text)
        step = home.split('id="where"', 1)[1].split('id="types"', 1)[0]  # the search's first step
        assert re.findall(r'name="where" value="country:([^"]+)"', step) == ORDER, lang
        band = home.split('id="destinations"', 1)[1].split("</section>", 1)[0]  # the countries under the promises
        assert in_order(band, [f'country-card__name">{n}<' for n in names(lang)]), lang
        page = html.unescape(c.get("/destinations", params={"lang": lang}).text)
        assert in_order(page.split("<main", 1)[1], [f'country-card__name">{n}<' for n in names(lang)]), lang
        assert in_order(page.split("<title>", 1)[1].split("</title>", 1)[0], names(lang)), lang
        where = html.unescape(c.get("/where", params={"lang": lang}).text)
        assert in_order(where, [f'value="country:{n}"' for n in ORDER]), lang
        rwanda = html.unescape(c.get("/destinations/rwanda", params={"lang": lang}).text)
        assert in_order(rwanda.split("country-others", 1)[1], names(lang)[1:]), lang  # "Other destinations"
    # The founder's definition already named them in this order; the installed app's description does too.
    assert in_order(about.WHERE["en"], ["Rwanda", "Botswana", "Benin", "Côte d’Ivoire"])
    manifest = json.loads(Path("public/static/manifest.json").read_text(encoding="utf-8"))
    assert manifest["description"] == "Independent hotels & lodges in Rwanda, Botswana, Benin and Côte d’Ivoire"


def test_botswana_introduces_itself_in_four_languages_while_coming_soon():
    b = destinations.country("botswana")
    assert b["soon"] and b["intro"] and b["meta"]
    for lang in LANGS:
        page = html.unescape(guest().get("/destinations/botswana", params={"lang": lang}).text)
        intro = page.split('class="place-section country-intro"', 1)[1].split("</section>", 1)[0]
        assert b["intro"]["title"][lang] in intro, lang
        for paragraph in b["intro"]["text"]:
            assert paragraph[lang] in intro, lang
        assert say(lang, "Our team reviews every place before it can take bookings.") in intro, lang
        hero = page.split('class="country-hero', 1)[1].split("</section>", 1)[0]
        assert say(lang, "Coming soon") in hero and "btn-book" not in hero, lang  # nothing to book there yet
        description = html.unescape(re.search(r'<meta name="description" content="([^"]*)">', page).group(1))
        assert description == b["meta"][lang] and len(description) <= 160, (lang, len(description))
    # Benin and Côte d'Ivoire have no introduction yet, and keep the description every country page had.
    for slug in ("benin", "cote-d-ivoire"):
        page = guest().get(f"/destinations/{slug}").text
        description = re.search(r'<meta name="description" content="([^"]*)">', page).group(1)
        assert "country-intro" not in page and "checked by our team" in description, slug


def test_botswana_speaks_the_words_travellers_search_with_lasting_facts_only():
    b = destinations.country("botswana")
    text = {lang: " ".join(p[lang] for p in b["intro"]["text"]) for lang in LANGS}
    for word in ("Okavango Delta", "Chobe National Park", "Chobe River", "Kalahari", "Makgadikgadi Pans", "Maun",
                 "Kasane", "Gaborone", "mokoro", "safari lodges", "community-owned camps", "guest houses",
                 "Tsodilo Hills", "World Heritage", "botho"):
        assert word in text["en"], word
    for lang in ("fr", "pt"):
        for word in ("Okavango", "Chobe", "Kalahari", "Makgadikgadi", "Maun", "Kasane", "Gaborone", "Tsodilo", "mokoro",
                     "UNESCO", "botho"):
            assert word in text[lang], (lang, word)
    for word in ("奥卡万戈三角洲", "乔贝国家公园", "卡拉哈里", "马卡迪卡迪盐沼", "马翁", "卡萨内", "哈博罗内", "措迪洛山", "mokoro",
                 "safari", "民宿", "botho"):
        assert word in text["zh"], word
    assert "lodges communautaires" in text["fr"] and "nature" in text["fr"] and "déconnecter" in text["fr"]  # VOICE.md
    assert "hôtel de charme" not in text["fr"]
    # Lasting geography and what Fichua will look for (the 14 Dec 2026 rule): no seasons, months, prices, visas or
    # advice, and no bare green label (EU rules since 27 Sep 2026).
    banned = (r"\$|\bprice|cheap|afford|visa|season|best time|\bmonths?\b|January|February|\bMarch\b|April|\bMay\b|June|"
              r"July|August|September|October|November|December|\bsafe\b|malaria|vaccin|\bmust\b|\bshould\b|\beco|green|"
              r"sustainab|luxury")
    found = re.search(banned, text["en"] + " " + " ".join(b["meta"]["en"].split()), re.I)
    assert not found, found
    # French typography, as in the French table: a thin no-break space before : and ; (Rwanda's too).
    for slug in ("botswana", "rwanda"):
        fr = " ".join(p["fr"] for p in destinations.country(slug)["intro"]["text"])
        assert " :" not in fr and " ;" not in fr and i18n.NBSP + ":" in fr, slug


def test_botswanas_card_leads_to_its_page_but_it_cant_be_searched_or_joined_yet():
    for lang in LANGS:
        for path in ("/", "/destinations"):
            page = guest().get(path, params={"lang": lang}).text
            card = page.split('country-card--soon" href="/destinations/botswana">', 1)[1].split("</a>", 1)[0]
            assert say(lang, "Coming soon") in card and say(lang, "About the country") in card, (lang, path)
            for slug in ("benin", "cote-d-ivoire"):  # no introduction yet: greyed out and leading nowhere
                assert f'href="/destinations/{slug}"' not in page, (lang, path, slug)
        step = html.unescape(guest().get("/", params={"lang": lang}).text).split('id="where"', 1)[1]
        assert re.search(r'value="country:Botswana" disabled', step), lang
    assert "Botswana" not in currency.MARKETS  # hosts there can't sign up until its taxes, payouts and legal review
    assert {seo.UPDATED[p] for p in ("/", "/destinations", "/destinations/botswana")} == {"2026-12-19"}
