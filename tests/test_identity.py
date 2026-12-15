"""Step 1 of the upgrade (5 Dec 2026), the new face: the Fichua logo, palette and type on every page, a header that
shows a pillar only once its page exists, the home page in the December brief's order, honest counts, and icons for
browsers, phones and link previews. Booking itself is unchanged (test_flow)."""
import html
import json
import re
from pathlib import Path

from fastapi.testclient import TestClient

from fichua import web
from fichua.db import db
from fichua.main import app

BRAND = Path("public/static/img/brand")


def _client() -> TestClient:
    return TestClient(app)  # its own cookies: following the language links sets one


def _png_size(path: Path) -> tuple[int, int]:
    head = path.read_bytes()[:24]
    assert head[:8] == b"\x89PNG\r\n\x1a\n", path
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


def test_every_page_wears_the_new_identity():
    guest = _client()
    with db.connect() as conn:
        hotel = conn.scalar("SELECT id FROM hotels WHERE is_active = TRUE AND status = 'live' ORDER BY id")
    for path in ("/", "/stays", "/search", "/where", "/manage", f"/hotels/{hotel}", "/terms", "/privacy"):
        page = guest.get(path).text
        # The two-colour logo in the header, the reversed one on the ink footer.
        assert "/static/img/brand/wordmark.png" in page and "/static/img/brand/wordmark-reverse.png" in page, path
        # V3 (14 Dec 2026): EB Garamond and Onest, which carry the Fon and Baoulé letters; then the editorial layer.
        assert "family=EB+Garamond" in page and "family=Onest" in page and "Fraunces" not in page, path
        assert "/static/css/editorial.css" in page, path
        assert "/static/img/brand/favicon.ico" in page and "/static/manifest.json" in page, path
    # The owners' door and the team's door.
    assert "/static/img/brand/wordmark-reverse.png" in guest.get("/partners").text
    assert "/static/img/brand/wordmark.png" in guest.get("/admin/login").text
    # Colours come from tokens.css only, and the old ones are gone from it.
    tokens = Path("public/static/css/tokens.css").read_text(encoding="utf-8")
    for token in ("--forest: #305749;", "--sand: #B29A75;", "--linen: #F6F3ED;", "--ink: #262D29;", "--accent: #C86D3E;"):
        assert token in tokens, token
    # V3: near-square corners and hairlines; the pill stays only for things round by nature.
    assert "--radius-btn: 2px;" in tokens and "--shadow-md: none;" in tokens and "--radius-tag: 2px;" in tokens


def test_the_header_shows_only_pillars_that_lead_somewhere():
    web.forget_rates()  # Connect's host count is kept for a minute
    guest = _client()
    home = guest.get("/").text
    pillars = home.split('<nav class="pillars"', 1)[1].split("</nav>", 1)[0]
    # Book, and Explore since step 2. Connect waits for a host who chose to be seen (test_explore covers it).
    assert re.findall(r'href="([^"]+)"', pillars) == ["/stays", "/destinations"]
    assert "Hotels &amp; stays" in pillars and "Destinations" in pillars
    stays = guest.get("/stays")
    assert stays.status_code == 200 and 'href="/stays" aria-current="page"' in stays.text
    assert "List your place" in home.split('<details class="menu">', 1)[1].split("</details>", 1)[0]
    # Help & contact and Explore have their pages since step 2; offers, True Connections and accounts arrive with
    # steps 3 and 4, and Meet the hosts with the first host who chooses to be seen: nothing points at them yet.
    assert home.count('href="/help"') >= 3  # header, menu, footer
    assert home.count('href="/destinations"') >= 3  # header, menu, footer
    for later in ("/offers", "/hosts", "/connections", "/account"):
        assert f'href="{later}' not in home, later


def test_every_link_on_the_home_page_leads_somewhere():
    guest = _client()
    home = guest.get("/").text
    links = {html.unescape(h).split("#", 1)[0] or "/" for h in re.findall(r'href="(/(?!/)[^"]*)"', home)}
    assert {"/stays", "/manage", "/partners", "/terms", "/privacy"} <= links
    for link in sorted(links):
        r = guest.get(link, follow_redirects=False)
        assert r.status_code < 400, (link, r.status_code)


def test_icons_and_the_link_preview_picture():
    guest = _client()
    r = guest.get("/favicon.ico", follow_redirects=False)
    assert r.status_code == 301 and r.headers["location"] == "/static/img/brand/favicon.ico"
    ico = (BRAND / "favicon.ico").read_bytes()
    assert ico[:4] == b"\x00\x00\x01\x00" and int.from_bytes(ico[4:6], "little") == 3  # 16, 32 and 48 px
    assert _png_size(BRAND / "share.png") == (1200, 630)
    assert _png_size(BRAND / "icon-512.png") == (512, 512) and _png_size(BRAND / "apple-touch-icon.png") == (180, 180)
    w, h = _png_size(BRAND / "wordmark.png")
    assert h == 144 and w * 34 / h >= 96  # the two-colour logo never shows under 96 px wide
    manifest = json.loads(Path("public/static/manifest.json").read_text(encoding="utf-8"))
    assert manifest["name"] == "Fichua" and all(Path("public" + i["src"]).is_file() for i in manifest["icons"])
    home = guest.get("/").text
    assert re.search(r'<meta property="og:image" content="https?://[^"]+/static/img/brand/share\.png">', home)
    assert '<meta name="twitter:card" content="summary_large_image">' in home


def test_counts_leave_out_demo_places():
    guest = _client()
    assert 'class="type-pick__count"' in guest.get("/").text  # the test data has real places
    with db.connect() as conn:
        live = conn.all("SELECT id, is_demo FROM hotels WHERE is_active = TRUE AND status = 'live'")
        conn.run("UPDATE hotels SET is_demo = TRUE WHERE is_active = TRUE AND status = 'live'")
    try:
        home = guest.get("/").text
        # Every place a demo: no number at all. Rwanda still opens its page; the other three are coming soon.
        assert 'class="type-pick__count"' not in home and "Explore 1 place" not in home
        cards = home.split('class="country-grid"', 1)[1].split("</section>", 1)[0]
        assert cards.count("See the places") == 1 and cards.count("Currently onboarding") == 1
    finally:
        with db.connect() as conn:
            for h in live:
                conn.run("UPDATE hotels SET is_demo = :d WHERE id = :id", {"d": h["is_demo"], "id": h["id"]})
