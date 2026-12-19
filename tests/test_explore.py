"""Step 2 of the December 2026 upgrade, part B (5 Dec 2026): results live at /stays (old links follow them); Explore
shows the three countries, each with a page of its places, types of stay and practical facts, counting real places
only; Connect shows the hosts who chose to be seen, each with a page, never on a demo place. Destinations are offered
by country, never by city (the founder's call, the same day), and a place's card and page say its country, not its town;
the street address and the map stay where a guest needs them."""
import re
from contextlib import contextmanager
from datetime import date, timedelta

from fastapi.testclient import TestClient

from fichua import web
from fichua.db import db
from fichua.main import app
from fichua.services import catalog, destinations

guest = TestClient(app)
HOST_COLS = ("is_demo", "host_name", "host_role", "host_languages", "host_welcome", "host_consent_at",
             "why_chosen", "why_by", "why_on")


def _client() -> TestClient:
    return TestClient(app)  # its own cookies: following the language links sets one


def _place(country: str = "Rwanda") -> dict:
    with db.connect() as conn:
        return dict(conn.one("SELECT id, name, city, country FROM hotels WHERE is_active = TRUE AND status = 'live' "
                             "AND country = :c ORDER BY name", {"c": country}))


def _real_count(country: str) -> int:
    with db.connect() as conn:
        return sum(1 for h in catalog.live_hotels(conn) if h["country"] == country and not h["demo"])


@contextmanager
def _demo(country: str):
    """Every place in the country as a demo place for the test, then each exactly as it was."""
    with db.connect() as conn:
        rows = conn.all("SELECT id, is_demo FROM hotels WHERE country = :c", {"c": country})
        conn.run("UPDATE hotels SET is_demo = TRUE WHERE country = :c", {"c": country})
    try:
        yield
    finally:
        with db.connect() as conn:
            for r in rows:
                conn.run("UPDATE hotels SET is_demo = :d WHERE id = :id", {"d": r["is_demo"], "id": r["id"]})


@contextmanager
def _host(hotel_id: str, demo: bool = False):
    """Divine, who ticked the box to show her profile on the place (or on a demo place), then the place as it was."""
    with db.connect() as conn:
        row = dict(conn.one(f"SELECT {', '.join(HOST_COLS)} FROM hotels WHERE id = :id", {"id": hotel_id}))
        conn.run("UPDATE hotels SET is_demo = :demo, host_name = 'Divine', host_role = 'Owner', "
                 "host_languages = 'English, French', host_welcome = 'The art in the lobby changes every month.', "
                 "host_consent_at = CURRENT_TIMESTAMP WHERE id = :id", {"demo": demo, "id": hotel_id})
    web.forget_rates()  # the Connect pillar's count is kept for a minute
    try:
        yield destinations.host_path({"id": hotel_id, "host": {"name": "Divine"}})
    finally:
        with db.connect() as conn:
            conn.run(f"UPDATE hotels SET {', '.join(f'{c} = :{c}' for c in HOST_COLS)} WHERE id = :id",
                     {**row, "id": hotel_id})
        web.forget_rates()


def _pillars(page: str) -> list[str]:
    return re.findall(r'href="([^"]+)"', page.split('<nav class="pillars"', 1)[1].split("</nav>", 1)[0])


def test_results_live_at_stays_and_old_links_follow():
    r = guest.get("/search", params={"where": "city:Kigali", "dates": "any"}, follow_redirects=False)
    assert r.status_code == 301 and r.headers["location"].startswith("/stays?")
    assert "Kigali" in r.headers["location"] and "dates=any" in r.headers["location"]
    assert guest.get("/search", follow_redirects=False).headers["location"] == "/stays"
    results = guest.get(r.headers["location"])
    assert results.status_code == 200 and 'href="/stays/rwanda/' in results.text  # Kigali's country, Rwanda
    title = results.text.split('class="results-title"', 1)[1].split("</h1>", 1)[0]
    assert "Rwanda" in title and "Kigali" not in title
    main = results.text.split("<main", 1)[1]
    assert "where=country%3ARwanda" in main and "where=city%3A" not in main
    for page in (results.text, guest.get("/").text, guest.get("/where").text):
        assert 'href="/search' not in page and 'action="/search"' not in page


def test_destinations_are_offered_by_country_never_by_city():
    city = _place()["city"]
    home = guest.get("/", params={"where": f"city:{city}"}).text  # an old link to a city: its country is chosen
    picker = home.split('id="where"', 1)[1].split('id="types"', 1)[0]  # the search's first step (19 Dec 2026)
    values = re.findall(r'name="where" value="([^"]*)"', picker)
    assert len(values) == 4 and all(v.startswith("country:") for v in values)  # Anywhere waits for a second country
    assert re.search(r'value="country:Rwanda"\s+checked', picker) and city not in picker
    unknown = guest.get("/", params={"where": "city:Atlantis"}).text.split('id="where"', 1)[1]
    assert re.search(r'value="country:Rwanda"\s+checked', unknown.split('id="types"', 1)[0])  # the one open country
    where = guest.get("/where", params={"where": f"city:{city}"}).text
    radios = re.findall(r'name="where" value="([^"]*)"', where)
    assert len(radios) == 4 and all(v.startswith("country:") for v in radios)
    assert re.search(r'value="country:Rwanda"\s+checked', where) and city not in where.split("<main", 1)[1]
    # A place's card and page say its country too, never its town (the founder's call, the same evening). The street
    # address and the map stay under "Where you'll stay", where a guest needs them.
    with db.connect() as conn:
        towns = {h["city"] for h in catalog.live_hotels(conn) if h["country"] == "Rwanda" and h.get("city")}
    results = guest.get("/stays", params={"where": "country:Rwanda", "dates": "any"}).text
    lines = re.findall(r'class="small place-card__where">(.*?)</p>', results, re.S)
    assert lines and all("Rwanda" in x and not any(town in x for town in towns) for x in lines)
    place = _place()
    with db.connect() as conn:
        hotel = catalog.get_hotel(conn, place["id"])
    page = guest.get(hotel["path"]).text
    title = page.split("<title>", 1)[1].split("</title>", 1)[0]
    head = page.split('class="place-head__where"', 1)[1].split("</p>", 1)[0]
    assert title.endswith(", Rwanda · Fichua") and city not in title and "Rwanda" in head and city not in head
    meta = re.search(r'<meta name="description" content="([^"]*)"', page).group(1)
    assert "in Rwanda, reviewed by the Fichua team." in meta and city not in meta
    if hotel.get("full_address"):
        assert city in page.split('id="location"', 1)[1].split("</section>", 1)[0]


def test_the_search_asks_the_country_then_the_type_of_stay_then_the_dates():
    """The founder's call (19 Dec 2026): the search asks the country first, then the question and the five types of stay
    (each with a large photo and its short line, as since 5 Dec), then the dates and the guests. The types appear nowhere
    else on the page. Where and when, and the results' heading and chips, read in the same order."""
    home = guest.get("/", params={"kind": "water"}).text
    form = home.split('id="find"', 1)[1].split("</form>", 1)[0]
    assert form.index("Where would you like to go?") < form.index('name="where"') < form.index(
        "What kind of stay are you looking for?") < form.index('name="kind"')
    assert form.count('class="type-pick__line"') == 5 and home.split("</form>", 1)[1].count("type-pick") == 0
    assert len(re.findall(r'name="kind" value="[^"]+"', form)) == 5 and re.search(r'value="water"\s+checked', form)
    assert form.count('class="type-pick__media"') == 5 and "<details" not in form
    spots = [form.index(m) for m in ('name="where"', 'name="kind"', 'id="find-in"', 'id="find-out"', 'name="guests"',
                                     'type="submit"')]
    assert spots == sorted(spots)
    assert "<select" not in form and 'id="find-where"' not in form  # Where left the bar for the first step
    where = guest.get("/where").text
    assert "<title>Where and when" in where
    order = [where.index(f'id="{i}-label"') for i in ("where", "kind", "when", "who")]
    assert order == sorted(order)
    stay = {"kind": "eco", "where": "country:Rwanda", "guests": 2,
            "check_in": (date.today() + timedelta(days=30)).isoformat(),
            "check_out": (date.today() + timedelta(days=33)).isoformat()}
    results = guest.get("/stays", params=stay).text
    title = results.split('class="results-title"', 1)[1].split("</h1>", 1)[0].split(" · ")
    assert len(title) == 4 and title[1] == "Rwanda" and "Rwanda" not in title[2] + title[3]
    chips = results.split('aria-label="Your search"', 1)[1].split("</div>", 1)[0]
    labels = [re.sub(r"<[^>]+>", "", c).strip() for c in re.findall(r'<a class="chip"[^>]*>(.*?)</a>', chips, re.S)]
    assert len(labels) == 4 and labels[0] == "Rwanda" and labels[1].lower() == title[2].strip() and "2 guests" in labels[3]


def test_explore_shows_every_country_with_real_counts_only():
    page = guest.get("/destinations").text
    assert "Four countries. Endless reasons to go." in page and 'aria-current="page"' in page
    for c in destinations.COUNTRIES:  # coming soon: greyed out, and a link only to a page that introduces the country
        linked = not c.get("soon") or bool(c.get("intro"))  # Rwanda, open; Botswana, coming soon with its introduction
        assert c["line"] in page and (f'href="/destinations/{c["slug"]}"' in page) is linked, c["name"]
    benin = page.split('country-card--soon">', 1)[1].split("</div>", 1)[0]
    assert "Benin" in benin and "Coming soon" in benin and "Explore" not in benin and "See the places" not in benin
    soon = [c.split("</div>", 1)[0] for c in page.split('country-card--soon">')[1:]]
    ivory = next(c for c in soon if "Ivoire" in c)  # coming soon since 14 Dec 2026 (the founder's definition)
    assert len(soon) == 2 and "Coming soon" in ivory and "Currently onboarding" not in ivory  # Botswana's is a link
    rwanda = page.split('href="/destinations/rwanda"', 1)[1].split("</a>", 1)[0]
    assert "Currently onboarding" in rwanda
    n = _real_count("Rwanda")
    assert n and ("Explore 1 place" if n == 1 else f"Explore {n} places") in rwanda
    with _demo("Rwanda"):  # demo places are never counted
        rwanda = guest.get("/destinations").text.split('href="/destinations/rwanda"', 1)[1].split("</a>", 1)[0]
        assert "See the places" in rwanda and "Explore" not in rwanda


def test_a_country_has_its_line_places_and_the_facts_we_can_stand_behind():
    page = guest.get("/destinations/rwanda").text
    assert "<title>Independent hotels and lodges in Rwanda · " in page and "Reconnect with what matters." in page
    assert re.search(r'rel="canonical" href="https?://[^"]+/destinations/rwanda"', page)
    assert "Where to stay in Rwanda" in page and "Good to know before you go" in page
    facts = page.split('class="facts"', 1)[1].split("</dl>", 1)[0]
    for fact in ("Rwandan franc (RWF)", "You pay in US dollars.", "UTC+2, all year round", "+250",
                 "Official languages", "Kinyarwanda, English, French and Swahili"):
        assert fact in facts, fact
    stays = set(re.findall(r'href="(/stays/[a-z-]+)/', page))
    assert stays == {"/stays/rwanda"}  # its places, and only its places
    assert "where=city%3A" not in page and ">Cities<" not in page  # one destination, not a list of cities
    assert 'href="/stays?where=country%3ARwanda&amp;kind=' in page  # its types of stay
    n = _real_count("Rwanda")
    assert f'<span class="chip__count">' in page and ("Explore 1 place" if n == 1 else f"Explore {n} places") in page
    with _demo("Rwanda"):
        demo = guest.get("/destinations/rwanda").text
        assert "chip__count" not in demo and "See the places" in demo and "Explore" not in demo.split("<main", 1)[1]
    benin = guest.get("/destinations/benin").text
    for fact in ("West African CFA franc (FCFA)", "UTC+1, all year round", "+229", "Official language<", "French"):
        assert fact in benin, fact
    ivory = guest.get("/destinations/cote-d-ivoire").text
    assert "Côte d’Ivoire" in ivory and "UTC+0, all year round" in ivory and "+225" in ivory
    ivory_hero = ivory.split('class="country-hero', 1)[1].split("</section>", 1)[0]  # coming soon since 14 Dec 2026
    assert "Coming soon" in ivory_hero and "Currently onboarding" not in ivory_hero and "btn-book" not in ivory_hero
    others = ivory.split('class="place-section country-others"', 1)[1]  # Rwanda open, Botswana and Benin greyed out
    assert 'href="/destinations/rwanda"' in others and 'href="/destinations/benin"' not in others
    assert '<a class="option option--soon" href="/destinations/botswana">' in others  # it introduces itself
    assert others.count('class="option option--soon"') == 2
    hero = benin.split('class="country-hero', 1)[1].split("</section>", 1)[0]  # coming soon: nothing to explore yet
    assert "Coming soon" in hero and "Currently onboarding" not in hero and "btn-book" not in hero
    assert "Currently onboarding" in page.split('class="country-hero', 1)[1].split("</section>", 1)[0]
    # One address per country; nothing for a country Fichua doesn't cover.
    r = guest.get("/destinations/Rwanda", follow_redirects=False)
    assert r.status_code == 301 and r.headers["location"] == "/destinations/rwanda"
    assert guest.get("/destinations/kenya").status_code == 404


def test_a_country_reads_in_french_chinese_and_portuguese():
    words = {
        "fr": {"cote-d-ivoire": ["Hôtels et lodges indépendants en Côte d’Ivoire", "Où séjourner en Côte d’Ivoire",
                                 "Fuseau horaire", "Franc CFA d’Afrique de l’Ouest (FCFA)", "Langue officielle"],
               "benin": ["Où séjourner au Bénin"]},
        "zh": {"rwanda": ["卢旺达的独立酒店与民宿", "在卢旺达住哪里", "卢旺达法郎（RWF）", "卢旺达语、英语、法语和斯瓦希里语"]},
        "pt": {"cote-d-ivoire": ["Onde ficar na Costa do Marfim", "Franco CFA da África Ocidental (FCFA)"],
               "rwanda": ["Onde ficar em Ruanda", "kinyarwanda, inglês, francês e suaíli"]},
    }
    for lang, pages in words.items():
        client = _client()
        client.get(f"/lang/{lang}?next=/destinations")
        assert ("Destinos" if lang == "pt" else "目的地" if lang == "zh" else "Destinations") in client.get("/").text
        for slug, lines in pages.items():
            page = client.get(f"/destinations/{slug}").text
            for line in lines:
                assert line in page, (lang, slug, line)


def test_connect_waits_for_a_host_who_chose_to_be_seen():
    web.forget_rates()
    place = _place()
    empty = guest.get("/hosts").text
    assert "Hosts appear here once they choose to share their profile." in empty and 'content="noindex"' in empty
    home = guest.get("/").text
    assert _pillars(home) == ["/stays", "/destinations"] and 'href="/hosts' not in home
    with _host(place["id"]) as path:
        home = guest.get("/").text
        assert _pillars(home) == ["/stays", "/destinations", "/hosts"] and "Meet the hosts" in home
        hosts = guest.get("/hosts").text
        assert f'href="{path}"' in hosts and "Divine" in hosts and "The art in the lobby changes every month." in hosts
        assert "noindex" not in hosts and "Owner · " + place["name"] in hosts
        assert '<span class="host-tile__where">Rwanda</span>' in hosts  # her country, not her town
        assert f'href="{path}"' in guest.get("/destinations/rwanda").text  # and on her country's page
        assert f'href="{path}"' not in guest.get("/destinations/benin").text
    with _host(place["id"], demo=True) as path:  # a demo place has no real host to meet
        assert _pillars(guest.get("/").text) == ["/stays", "/destinations"]
        assert "Divine" not in guest.get("/hosts").text and guest.get(path).status_code == 404


def test_a_host_page_leads_to_the_stay_and_has_one_address():
    place = _place()
    with db.connect() as conn:
        hotel = catalog.get_hotel(conn, place["id"])
    with _host(place["id"]) as path:
        with db.connect() as conn:
            conn.run("UPDATE hotels SET why_chosen = :w, why_by = 'Grace', why_on = '2026-11-28' WHERE id = :id",
                     {"w": "The owner knows every artist on the walls.\nQuiet rooms on a busy street.", "id": place["id"]})
        assert path == f"/hosts/divine-{catalog.slugify(place['id'])}"
        page = guest.get(path).text
        assert "Meet the host" in page and '<h1 id="host-title" class="host-hero__name">Divine</h1>' in page
        assert '<span class="muted"> · Rwanda</span></p>' in page.split('class="host-hero__place"', 1)[1]
        assert "The art in the lobby changes every month." in page and "Speaks English and French" in page
        assert f"<title>Divine, your host at {place['name']} · " in page
        assert re.search(rf'rel="canonical" href="https?://[^"]+{re.escape(path)}"', page)
        assert "Stay with Divine" in page and f'href="{hotel["path"]}#rooms"' in page and "See rooms and book" in page
        assert "Here is why we chose this place" in page and "The owner knows every artist on the walls." in page
        assert "Grace, Fichua, after the visit of" in page
        assert 'href="/destinations/rwanda"' in page and "More places in Rwanda" in page
        # Another name, or capitals, in the link: on to the one address, keeping the dates.
        r = guest.get(f"/hosts/someone-{place['id']}?guests=3", follow_redirects=False)
        assert r.status_code == 301 and r.headers["location"] == path + "?guests=3"
    assert guest.get(path).status_code == 404  # consent withdrawn: no page
    assert guest.get("/hosts/nobody-xx-0000").status_code == 404


def test_the_sitemap_lists_explore_and_the_hosts_who_chose_to_be_seen():
    xml = guest.get("/sitemap.xml").text
    for path in ("/stays", "/destinations", "/destinations/rwanda", "/destinations/benin",
                 "/destinations/cote-d-ivoire", "/help"):
        assert f"{path}</loc>" in xml, path
    assert "/hosts" not in xml
    with _host(_place()["id"]) as path:
        xml = guest.get("/sitemap.xml").text
        assert "/hosts</loc>" in xml and f"{path}</loc>" in xml
