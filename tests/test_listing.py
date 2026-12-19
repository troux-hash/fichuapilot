"""What travellers see (8 Dec 2026): only places the team approved, never a demo place; Benin (and Botswana since
9 Dec, Côte d'Ivoire since 14 Dec) greyed out as "Coming soon" while Rwanda onboards its first hosts; the motto under
the logo on every page."""
from __future__ import annotations

import re

from fastapi.testclient import TestClient

from fichua.db import db
from fichua.main import app
from fichua.services import catalog, currency, search

MOTTO = {"en": "Our currency is trust.", "fr": "Notre monnaie, c’est la confiance.", "zh": "信任，是我们的货币。",
         "pt": "Nossa moeda é a confiança."}


def _client() -> TestClient:
    return TestClient(app)


def _listed() -> list[dict]:
    with db.connect() as conn:
        return catalog.live_hotels(conn)


def test_only_places_the_team_approved_are_listed():
    guest = _client()
    hotel = _listed()[0]
    assert hotel["name"] in guest.get("/stays").text
    with db.connect() as conn:  # sent back for changes, but still switched on: not approved, so not listed
        conn.run("UPDATE hotels SET status = 'changes' WHERE id = :id", {"id": hotel["id"]})
    try:
        assert hotel["id"] not in {h["id"] for h in _listed()}
        assert hotel["name"] not in guest.get("/stays").text
        assert guest.get(f"/hotels/{hotel['id']}").status_code == 404
        with db.connect() as conn:  # the team and the host still see it
            assert catalog.get_hotel(conn, hotel["id"], include_inactive=True)
    finally:
        with db.connect() as conn:
            conn.run("UPDATE hotels SET status = 'live' WHERE id = :id", {"id": hotel["id"]})


def test_the_admin_counts_the_places_travellers_see(admin):
    def live() -> int:
        return int(re.search(r"<span>Live hotels</span><strong>(\d+)</strong>", admin.get("/admin").text).group(1))

    before, hotel = live(), _listed()[0]
    assert before == len(_listed())
    with db.connect() as conn:
        conn.run("UPDATE hotels SET is_demo = TRUE WHERE id = :id", {"id": hotel["id"]})
    try:
        assert live() == before - 1
    finally:
        with db.connect() as conn:
            conn.run("UPDATE hotels SET is_demo = FALSE WHERE id = :id", {"id": hotel["id"]})


def _country_step(page: str) -> str:
    """The home search's first step since 19 Dec 2026: the countries, before the types of stay."""
    return page.split('id="where"', 1)[1].split('id="types"', 1)[0]


def _soon(step: str, value: str, name: str) -> bool:
    """A country shown greyed out: its box can't be picked and says it is coming soon."""
    return bool(re.search(rf'<input type="radio" name="where" value="{value}" disabled>\s*'
                          rf'<span class="country-pick__name">{name}</span>\s*'
                          r'<span class="country-pick__status">Coming soon</span>', step))


def test_benin_is_coming_soon_in_the_search():
    guest = _client()
    step = _country_step(guest.get("/").text)
    assert _soon(step, "country:Benin", "Benin")
    names = re.findall(r'name="where" value="country:([^"]+)"', step)  # the founder's order (19 Dec 2026), all shown
    assert names == ["Rwanda", "Botswana", "Benin", "Côte d&#39;Ivoire"]
    # A link that asks for Benin keeps the open country chosen; Benin can't be picked until it opens.
    step = _country_step(guest.get("/", params={"where": "country:Benin"}).text)
    assert re.search(r'value="country:Rwanda"\s+checked', step) and not re.search(r'value="country:Benin"\s+checked', step)
    where = guest.get("/where").text
    labels = [o.split("</label>", 1)[0] for o in where.split('option--soon">')[1:]]
    benin = next(o for o in labels if 'value="country:Benin"' in o)  # after Botswana since 19 Dec 2026
    assert 'value="country:Benin" disabled' in benin and "Coming soon" in benin
    assert "Each destination, with how many places match." in where
    with db.connect() as conn:
        options = search.where_options(conn, [])
        assert search.where_choice(conn, "country:Benin", options) == "all"
        assert search.where_choice(conn, "country:Rwanda", options) == "country:Rwanda"


def test_botswana_is_coming_soon_too():
    """Botswana joins as coming soon (9 Dec 2026): greyed out, never a choice in the search, not open to hosts yet.
    Since 19 Dec 2026 its card leads to its page, which introduces the country (the founder's request)."""
    guest = _client()
    for path in ("/", "/destinations"):
        page = guest.get(path).text
        card = page.split('country-card--soon" href="/destinations/botswana">', 1)[1].split("</a>", 1)[0]
        assert "Coming soon" in card and "Let the wild set the pace." in card, path
        assert "About the country" in card and "Explore" not in card and "See the places" not in card, path
    assert _soon(_country_step(guest.get("/").text), "country:Botswana", "Botswana")
    assert 'value="country:Botswana" disabled' in guest.get("/where").text
    with db.connect() as conn:
        assert search.where_choice(conn, "country:Botswana", search.where_options(conn, [])) == "all"
    page = guest.get("/destinations/botswana").text
    hero = page.split('class="country-hero', 1)[1].split("</section>", 1)[0]
    assert "Coming soon" in hero and "btn-book" not in hero
    facts = page.split('class="facts"', 1)[1].split("</dl>", 1)[0]
    for fact in ("Botswana pula (BWP)", "UTC+2, all year round", "+267", "Official language<", "English"):
        assert fact in facts, fact
    assert currency.MARKETS == ["Rwanda", "Benin", "Côte d'Ivoire"]  # hosts can't sign up there yet
    words = {"fr": ("au Botswana", "Vivez au rythme de la nature sauvage."), "zh": ("博茨瓦纳", "让荒野定下您的节奏。"),
             "pt": ("em Botsuana", "Deixe a natureza selvagem ditar o ritmo.")}
    for lang, (within, line) in words.items():
        page = guest.get("/destinations/botswana", params={"lang": lang}).text
        assert within in page and line in page, lang


def test_the_countries_status_reads_in_four_languages():
    guest = _client()
    words = {"fr": ("Ouverture en cours", "Bientôt"), "zh": ("房东入驻中", "即将推出"),
             "pt": ("Em fase de abertura", "Em breve")}
    for lang, (onboarding, soon) in words.items():
        page = guest.get("/destinations", params={"lang": lang}).text
        cards = page.split('class="country-grid', 1)[1].split("<footer", 1)[0]  # Rwanda open, the others soon
        assert cards.count(onboarding) == 1 and soon in page.split('country-card--soon">', 1)[1].split("</div>", 1)[0]


def test_the_motto_sits_under_the_logo_on_every_page(admin):
    guest = _client()
    for lang, motto in MOTTO.items():
        home = guest.get("/", params={"lang": lang}).text
        header = home.split('<header class="site-header">', 1)[1].split("</header>", 1)[0]
        footer = home.split('<footer class="site-footer">', 1)[1]
        assert f'<span class="logo__motto">{motto}</span>' in header and f'<span class="logo__motto">{motto}</span>' in footer
    hotel = _listed()[0]
    for path in ("/stays", "/destinations", "/destinations/benin", "/taxes", "/terms", hotel["path"], "/partners",
                 "/admin/login"):
        assert '<span class="logo__motto">Our currency is trust.</span>' in guest.get(path, params={"lang": "en"}).text, path
    sidebar = admin.get("/admin").text.split('class="sidebar__brand"', 1)[1].split("</div>", 1)[0]
    assert '<span class="logo__motto">Our currency is trust.</span>' in sidebar
