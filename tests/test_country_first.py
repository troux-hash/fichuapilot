"""The search asks the country first (the founder's call, 19 Dec 2026): where, then the type of stay, then the dates
and guests, on the home page, on Where and when, in the results' heading and chips, and from a country's page, in all
four languages. Rwanda is the one country with places; Botswana, Benin and Côte d'Ivoire show greyed out as coming
soon, in the founder's order (19 Dec 2026). Search links from before keep working."""
import html
import re
from pathlib import Path

from fastapi.testclient import TestClient

from fichua.fr import FR
from fichua.main import app
from fichua.pt import PT
from fichua.services import destinations, search
from fichua.zh import ZH

LANGS = ("en", "fr", "zh", "pt")
STAY = {"where": "country:Rwanda", "check_in": "2027-01-15", "check_out": "2027-01-17", "guests": 2, "rooms": 1}


def guest() -> TestClient:
    return TestClient(app)  # its own cookies: a language in the address is remembered (9 Dec 2026)


def say(lang: str, en: str) -> str:
    return {"en": en, "fr": FR.get(en), "zh": ZH.get(en), "pt": PT.get(en)}[lang]


def _form(page: str) -> str:
    return page.split('id="find"', 1)[1].split("</form>", 1)[0]


def _boxes(form: str) -> list[dict]:
    """The countries in the search's first step, each with its value, state, name and status line."""
    step = form.split('id="where"', 1)[1].split('id="types"', 1)[0]
    found = re.findall(r'<label class="country-pick( country-pick--soon)?">\s*<input type="radio" name="where" '
                       r'value="([^"]+)"([^>]*)>\s*<span class="country-pick__name">([^<]+)</span>\s*'
                       r'<span class="country-pick__status">([^<]*)</span>', step)
    return [{"soon": bool(s), "value": html.unescape(v), "disabled": "disabled" in a, "checked": "checked" in a,
             "name": n, "status": st} for s, v, a, n, st in found]


def _results(page: str) -> tuple[list[str], list[tuple[str, str]]]:
    """The results' heading, split at its dots, and the chips as (address, words)."""
    head = page.split('class="results-title">', 1)[1].split("</h1>", 1)[0].split(" · ")
    group = page.split('class="chips" role="group"', 1)[1].split("</div>", 1)[0]
    chips = [(html.unescape(h), re.sub(r"<[^>]+>", "", w).strip())
             for h, w in re.findall(r'<a class="chip" href="([^"]+)">(.*?)</a>', group, re.S)]
    return head, chips


def test_the_home_search_asks_the_country_then_the_type_then_the_dates_in_every_language():
    for lang in LANGS:
        form = _form(guest().get("/", params={"lang": lang}).text)
        marks = (say(lang, "Where would you like to go?"), 'name="where"', say(lang, "What kind of stay are you looking for?"),
                 'name="kind"', 'name="check_in"', 'name="check_out"', 'name="guests"', 'type="submit"')
        spots = [form.index(m) for m in marks]
        assert spots == sorted(spots), lang
        assert form.count('name="where"') == len(destinations.COUNTRIES) and "<select" not in form, lang


def test_every_country_shows_and_only_rwanda_can_be_picked():
    for lang in LANGS:
        boxes = _boxes(_form(guest().get("/", params={"lang": lang}).text))
        assert [b["value"] for b in boxes] == [f"country:{c['name']}" for c in destinations.COUNTRIES], lang
        for b, c in zip(boxes, destinations.COUNTRIES):
            assert b["name"] == say(lang, c["name"]).replace("'", "’"), (lang, b)
            if c.get("soon"):  # Botswana, Benin, Côte d'Ivoire: greyed out, not a choice
                assert b["soon"] and b["disabled"] and not b["checked"] and b["status"] == say(lang, "Coming soon"), (lang, b)
            else:  # Rwanda, the one open country: chosen, with its places counted
                assert not b["soon"] and not b["disabled"] and b["checked"] and b["status"], (lang, b)
                assert b["status"] != say(lang, "Coming soon"), lang


def _options(open_now: set) -> list[dict]:
    rows = [{"value": "all", "country": None, "level": 0, "soon": False, "count": 9}]
    return rows + [{"value": f"country:{c}", "country": c, "level": 1, "soon": c not in open_now, "count": 3}
                   for c in ("Rwanda", "Botswana", "Benin", "Côte d'Ivoire")]


def test_anywhere_joins_the_countries_once_a_second_one_opens():
    picks, chosen = search.country_step(_options({"Rwanda"}), "all")
    assert [o["value"] for o in picks] == ["country:Rwanda", "country:Botswana", "country:Benin", "country:Côte d'Ivoire"]
    assert chosen == "country:Rwanda"  # Anywhere and Rwanda are the same search today
    picks, chosen = search.country_step(_options({"Rwanda", "Benin"}), "all")
    assert picks[0]["value"] == "all" and len(picks) == 5 and chosen == "all"
    assert search.country_step(_options({"Rwanda", "Benin"}), "country:Benin")[1] == "country:Benin"
    picks, chosen = search.country_step(_options(set()), "all")  # none open: nothing to choose for the traveller
    assert len(picks) == 4 and chosen == "all"


def test_where_and_when_and_the_results_read_in_the_same_order():
    for lang in LANGS:
        where = guest().get("/where", params={**STAY, "kind": "wild", "lang": lang}).text
        assert f"<title>{say(lang, 'Where and when')} · " in where, lang
        order = [where.index(f'id="{i}-label"') for i in ("where", "kind", "when", "who")]
        assert order == sorted(order), lang
        # Edit beside the type of stay goes back to the types on the home page, the rest of the search kept.
        edit = html.unescape(re.search(r'href="(/\?[^"]*#types)"', where).group(1))
        for part in ("kind=wild", "where=country%3ARwanda", "check_in=2027-01-15", "check_out=2027-01-17", "guests=2"):
            assert part in edit, (lang, part)
        head, chips = _results(guest().get("/stays", params={**STAY, "kind": "wild", "lang": lang}).text)
        rwanda = say(lang, "Rwanda")
        assert len(head) == 4 and head[1] == rwanda and rwanda not in head[2] + head[3], (lang, head)
        assert [c[1] for c in chips][0] == rwanda and chips[0][0].startswith("/where?"), (lang, chips)
        assert chips[1][0].startswith("/?") and chips[1][0].endswith("#types") and "kind=wild" in chips[1][0], lang
        assert chips[1][1].lower() == head[2].lower(), lang  # the type, then the dates, then the guests
        assert chips[2][0].startswith("/where?") and chips[3][0].startswith("/where?"), lang
        assert re.search(r"\d", chips[2][1]) and "2" in chips[3][1], (lang, chips)


def test_search_links_from_before_keep_working():
    head, chips = _results(guest().get("/stays?where=country:Rwanda&check_in=2027-01-15&check_out=2027-01-17&guests=2&rooms=1").text)
    assert head[1] == "Rwanda" and head[2] == "all types of stay" and head[3] == "15–17 Jan"
    assert [w for _, w in chips] == ["Rwanda", "All types of stay", "15–17 Jan", "2 guests"]
    old = guest().get("/search?where=country:Rwanda&check_in=2027-01-15&check_out=2027-01-17&guests=2", follow_redirects=False)
    assert old.status_code == 301 and old.headers["location"].startswith("/stays?where=country")
    for query in ("", "?where=all", "?destination=Kigali", "?where=city:Kigali&dates=any", "?kind=water&kind=eco&guests=3"):
        r = guest().get("/stays" + query)
        assert r.status_code == 200 and 'class="results-title"' in r.text, query
    head, chips = _results(guest().get("/stays").text)  # no country in the link: Anywhere, first
    assert head[1] == "Anywhere" and chips[0][1] == "Anywhere"
    # The home search opens with everything a link carries chosen (the type chip and Edit go there).
    form = _form(guest().get("/", params={**STAY, "guests": 3, "kind": "water"}).text)
    assert re.search(r'value="country:Rwanda"\s+checked', form) and re.search(r'value="water"\s+checked', form)
    assert 'value="2027-01-15"' in form and 'value="2027-01-17"' in form and 'name="guests" value="3"' in form
    for where in ("all", "country:Benin", "city:Atlantis"):  # nothing to pick there: the open country is chosen
        assert [b["value"] for b in _boxes(_form(guest().get("/", params={"where": where}).text)) if b["checked"]] == \
            ["country:Rwanda"], where


def test_a_countrys_page_leads_on_to_its_types_then_results_in_the_same_order():
    page = guest().get("/destinations/rwanda").text
    links = re.findall(r'href="(/stays\?where=country%3ARwanda&amp;kind=[a-z]+)"', page)
    assert links  # the country is chosen there; its types of stay come next
    head, chips = _results(guest().get(html.unescape(links[0])).text)
    assert head[1] == "Rwanda" and chips[0][1] == "Rwanda" and chips[1][0].endswith("#types")


def test_the_countries_coming_soon_stay_disabled_once_the_page_shows():
    """Before 19 Dec 2026 the home search woke every disabled field when the page showed, so Benin, Côte d'Ivoire and
    Botswana could be picked from its list. Only what the last submit left out comes back now."""
    js = Path("public/static/js/app.js").read_text(encoding="utf-8")
    find = js.split('const findForm = $("[data-find]");', 1)[1].split("// Google Analytics", 1)[0]
    assert '$$("[disabled]", findForm)' not in find and "skipped.forEach((el) => { el.disabled = false; })" in find
