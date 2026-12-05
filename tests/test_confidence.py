"""Step 2 of the December 2026 upgrade, part A (5 Dec 2026): book with confidence. Help & contact answers from the
terms; the seal says how each check was done, with what was seen; "Here is why we chose this place", signed and dated;
the host's places nearby; and the stay page in its host-first order."""
import re
from contextlib import contextmanager
from datetime import date, timedelta

from fastapi.testclient import TestClient

from fichua import web
from fichua.db import db
from fichua.main import app
from fichua.services import app_settings, catalog, kinds, partners

guest = TestClient(app)
CI = date.today() + timedelta(days=30)
STAY = {"check_in": CI.isoformat(), "check_out": (CI + timedelta(days=2)).isoformat(), "guests": 2}
COLS = ("is_demo", "category", "category_also", "good_for", "practice_people", "practice_place", "practice_money",
        "why_chosen", "why_by", "why_on")


def _place() -> dict:
    with db.connect() as conn:
        return conn.one("SELECT id, name FROM hotels WHERE is_active = TRUE AND status = 'live' ORDER BY name")


@contextmanager
def _real(hotel_id: str):
    """The place as a real (not demo) listing for the test, then exactly as it was: its checks, reasons and tips."""
    with db.connect() as conn:
        row = dict(conn.one(f"SELECT {', '.join(COLS)} FROM hotels WHERE id = :id", {"id": hotel_id}))
        checks = conn.all("SELECT hotel_id, check_id, done_on, note, method, evidence FROM hotel_checks "
                          "WHERE hotel_id = :h", {"h": hotel_id})
        tips = conn.all("SELECT hotel_id, slot, name, why, distance FROM place_tips WHERE hotel_id = :h", {"h": hotel_id})
        conn.run("UPDATE hotels SET is_demo = FALSE WHERE id = :id", {"id": hotel_id})
        conn.run("DELETE FROM hotel_checks WHERE hotel_id = :h", {"h": hotel_id})
    try:
        yield
    finally:
        with db.connect() as conn:
            conn.run(f"UPDATE hotels SET {', '.join(f'{c} = :{c}' for c in COLS)} WHERE id = :id", {**row, "id": hotel_id})
            conn.run("DELETE FROM hotel_checks WHERE hotel_id = :h", {"h": hotel_id})
            for c in checks:
                conn.run("INSERT INTO hotel_checks (hotel_id, check_id, done_on, note, method, evidence) "
                         "VALUES (:hotel_id, :check_id, :done_on, :note, :method, :evidence)", dict(c))
            conn.run("DELETE FROM place_tips WHERE hotel_id = :h", {"h": hotel_id})
            for t in tips:
                conn.run("INSERT INTO place_tips (hotel_id, slot, name, why, distance) "
                         "VALUES (:hotel_id, :slot, :name, :why, :distance)", dict(t))


def _section(page: str, marker: str) -> str:
    return page.split(marker, 1)[1].split("</section>", 1)[0]


def test_help_answers_come_from_the_terms():
    page = guest.get("/help").text
    assert "We are here to help." in page and "<h1" in page
    with db.connect() as conn:
        hold = app_settings.get(conn, "hold_minutes")
    assert f"we hold the room for {hold} minutes" in page
    for line in ("Free cancellation until 24 hours before check-in.", "Free cancellation until 5 days before check-in.",
                 "No refund once booked.", "Banks usually take 5 to 10 working days",
                 "Fichua never sees or stores your full card number.", "No one can pay to rank higher.",
                 "Your host pays Fichua’s fee. It’s never added to your price."):
        assert line in page, line
    standard = _section(page, 'id="standard"')
    assert standard.count('class="seal seal--') == 4 and "Inspected in person" in standard
    for c in kinds.CHECKS:
        assert c["name"]["en"] in standard
    assert "data-faq-search hidden" in page  # the search box needs JavaScript; the folded answers don't
    # No team channel set yet: nothing called "Talk to our team" that leads nowhere, and no hours or reply times.
    assert "Talk to our team" not in page and "Questions about a booking?" in page
    assert not re.search(r"24/7|within \d+ (hours|minutes)|reply in", page)


def test_help_shows_our_team_once_a_channel_is_set():
    with db.connect() as conn:
        app_settings.put(conn, "admin_whatsapp", "+250788000999")
        app_settings.put(conn, "contact_email", "help@example.com")
    web.forget_rates()
    try:
        page = guest.get("/help").text
        contact = page.split('id="contact"', 1)[1]
        assert "Talk to our team" in contact and "wa.me/250788000999" in contact and "mailto:help@example.com" in contact
        assert 'href="#contact"' in page
    finally:
        with db.connect() as conn:
            app_settings.put(conn, "admin_whatsapp", "")
            app_settings.put(conn, "contact_email", "")
        web.forget_rates()


def test_help_speaks_four_languages():
    for lang, line in (("fr", "Nous sommes là pour vous aider."), ("zh", "我们在这里为您提供帮助。"),
                       ("pt", "Estamos aqui para ajudar.")):
        client = TestClient(app)
        page = client.get(f"/lang/{lang}", params={"next": "/help"}, follow_redirects=True).text
        assert line in page, lang


def test_the_seal_says_how_each_check_was_done():
    hotel = _place()
    visit, earlier = date.today() - timedelta(days=3), date.today() - timedelta(days=20)
    form = {}
    for check in kinds.CHECK_IDS:
        form[f"check_{check}"] = (visit if check in kinds.ON_SITE else earlier).isoformat()
        form[f"method_{check}"] = "remote"  # the visit and the photos stay in person whatever the form says
        form[f"evidence_{check}"] = f"Seen for {check}"
        form[f"note_{check}"] = f"Team note {check}"
    form["method_whatsapp"] = "in_person"
    with _real(hotel["id"]):
        with db.connect() as conn:
            assert kinds.save_checks(conn, hotel["id"], form) == []
        page = guest.get(f"/hotels/{hotel['id']}", params=STAY).text
        badge = page.split('class="seal seal--full"', 1)[1].split("</a>", 1)[0]
        assert "Inspected in person · " in badge and str(visit.year) in badge
        standard = _section(page, 'id="standard"')
        on_site = standard.split("seal-row--in_person", 1)[1].split("seal-row--remote", 1)[0]
        remote = standard.split("seal-row--remote", 1)[1]
        assert "Inspected in person · " in on_site and "Seen by our team on site." in on_site
        assert "Remotely · " in remote and "Verified remotely" not in remote  # the seal's name only for the seal
        for check in ("location", "photos", "whatsapp"):
            assert f"Seen for {check}" in on_site, check
        for check in ("identity", "licence"):
            assert f"Seen for {check}" in remote, check
        assert "Team note" not in page  # the team's own notes never reach travellers
        assert 'href="/help#standard"' in standard


def test_checks_done_from_a_distance_stay_partly_verified():
    assert kinds.method_of("location", "remote") == "in_person" and kinds.method_of("photos", None) == "in_person"
    assert kinds.method_of("licence", None) == "remote" and kinds.method_of("licence", "in_person") == "in_person"
    hotel = _place()
    seen = (date.today() - timedelta(days=5)).isoformat()
    with _real(hotel["id"]):
        with db.connect() as conn:
            assert kinds.save_checks(conn, hotel["id"], {f"check_{c}": seen for c in ("identity", "licence", "whatsapp")}) == []
        page = guest.get(f"/hotels/{hotel['id']}", params=STAY).text
        assert "Partly verified · 3/5" in page and "Inspected in person" not in page
        standard = _section(page, 'id="standard"')
        assert "seal-row--in_person" not in standard and "Remotely · " in standard and "Checked from a distance." in standard
        pending = standard.split("Not done yet:", 1)[1].split("</p>", 1)[0]
        assert "Location visited" in pending and "Photos taken on site" in pending


def test_why_we_chose_this_place_is_signed_and_dated():
    hotel = _place()
    visit = date.today() - timedelta(days=10)
    with _real(hotel["id"]):
        with db.connect() as conn:
            tomorrow = (date.today() + timedelta(days=1)).isoformat()
            assert kinds.save_why(conn, hotel["id"], {"why_1": "x", "why_on": tomorrow}) == [
                "Why we chose this place: the visit date can't be in the future."]
            assert kinds.save_why(conn, hotel["id"], {"why_1": "  The owner  greets every guest by name. ", "why_2": "",
                                                      "why_3": "Rooms open onto the lake.", "why_by": "Amani",
                                                      "why_on": visit.isoformat()}) == []
        page = guest.get(f"/hotels/{hotel['id']}", params=STAY).text
        why = _section(page, 'class="place-section why-place"')
        assert "Here is why we chose this place" in why and why.count("<li>") == 2
        assert "<li>The owner greets every guest by name.</li>" in why and "<li>Rooms open onto the lake.</li>" in why
        assert "Amani, Fichua, after the visit of " in why and str(visit.year) in why
        with db.connect() as conn:  # a demo place never shows it: nobody visited
            conn.run("UPDATE hotels SET is_demo = TRUE WHERE id = :id", {"id": hotel["id"]})
        assert "why-place" not in guest.get(f"/hotels/{hotel['id']}", params=STAY).text


def test_places_nearby_from_the_host():
    hotel = _place()
    with _real(hotel["id"]):
        with db.connect() as conn:
            assert partners.save_tips(conn, hotel["id"], {"tip_why_1": "Great coffee"}) == [
                "Place nearby 1: add its name, or clear the line."]
            assert partners.save_tips(conn, hotel["id"], {
                "tip_name_2": "Kimironko market", "tip_why_2": "Fabric and fruit", "tip_distance_2": "15 minutes by moto",
                "tip_name_3": "  Lake   path "}) == []
            assert [t["name"] for t in catalog.place_tips(conn, hotel["id"])] == ["Kimironko market", "Lake path"]
        page = guest.get(f"/hotels/{hotel['id']}", params=STAY).text
        tips = _section(page, 'class="place-section tips"')
        assert "Kimironko market" in tips and "Fabric and fruit · 15 minutes by moto" in tips and "Lake path" in tips


def test_the_stay_page_puts_the_host_first():
    hotel = _place()
    with _real(hotel["id"]):
        with db.connect() as conn:
            assert kinds.save_why(conn, hotel["id"], {"why_1": "A reason we saw."}) == []
            assert partners.save_tips(conn, hotel["id"], {"tip_name_1": "A café"}) == []
        page = guest.get(f"/hotels/{hotel['id']}", params=STAY).text
    main = page.split('<aside class="place-aside', 1)[0]
    marks = ["<h1>", 'class="place-section why-place"', 'id="standard"', 'id="rooms"', 'class="place-section plans"',
             'class="place-section tips"', "Good to know"]
    at = [main.index(m) for m in marks]
    assert at == sorted(at), list(zip(marks, at))
    person = [i for i in (main.find('<section class="host"'), main.find('class="box ask-box"')) if i >= 0]
    assert all(at[0] < i < at[1] for i in person)


def test_admin_records_how_what_was_seen_and_why(admin):
    hotel = _place()
    page = admin.get(f"/admin/approvals/{hotel['id']}").text
    assert 'name="method_identity"' in page and 'name="method_location"' not in page  # the visit is always in person
    assert 'name="evidence_photos"' in page and 'name="note_photos"' in page and 'name="why_1"' in page
    with _real(hotel["id"]):
        with db.connect() as conn:
            row = conn.one("SELECT category, good_for FROM hotels WHERE id = :id", {"id": hotel["id"]})
        seen = (date.today() - timedelta(days=4)).isoformat()
        r = admin.post(f"/admin/approvals/{hotel['id']}/trust", data={
            "category": row["category"] or "", "good_for": (row["good_for"] or "").split(",") if row["good_for"] else [],
            "check_licence": seen, "method_licence": "in_person", "evidence_licence": "Licence  RDB-123 seen on the wall",
            "note_licence": "Copy in the drive", "why_1": "Built by the family.", "why_by": "Amani", "why_on": seen,
        }, follow_redirects=False)
        assert r.status_code == 303 and "decided=trust" in r.headers["location"]
        with db.connect() as conn:
            check = conn.one("SELECT method, evidence, note FROM hotel_checks WHERE hotel_id = :h AND check_id = 'licence'",
                             {"h": hotel["id"]})
            h = conn.one("SELECT why_chosen, why_by FROM hotels WHERE id = :id", {"id": hotel["id"]})
        assert (check["method"], check["evidence"], check["note"]) == (
            "in_person", "Licence RDB-123 seen on the wall", "Copy in the drive")
        assert (h["why_chosen"], h["why_by"]) == ("Built by the family.", "Amani")


def test_hosts_add_their_places_nearby_in_the_portal(admin):
    assert admin.post("/admin/codes", data={"code": "TIPS-TEST", "plan": "manager", "max_uses": "1"},
                      follow_redirects=False).status_code == 303
    partner = TestClient(app)
    assert partner.post("/partners/join", data={"code": "TIPS-TEST", "name": "Grace", "hotel_name": "Tips Lodge",
                                                "email": "tips@example.com", "phone": "0788 000 556",
                                                "password": "secret123"}, follow_redirects=False).status_code == 303
    page = partner.get("/partners/host").text
    assert "Your places nearby" in page and 'name="tip_name_3"' in page and 'name="tip_name_4"' not in page
    bad = partner.post("/partners/host", data={"tip_why_1": "Great coffee", "tip_name_2": "Kept"})
    assert bad.status_code == 422 and "Place nearby 1: add its name, or clear the line." in bad.text
    assert 'value="Kept"' in bad.text  # what the host typed stays on the page
    ok = partner.post("/partners/host", data={"tip_name_1": "Question Coffee", "tip_why_1": "Grown nearby",
                                              "tip_distance_1": "10 minutes on foot"}, follow_redirects=False)
    assert ok.status_code == 303
    with db.connect() as conn:
        hotel_id = conn.scalar("SELECT id FROM hotels WHERE email = 'tips@example.com'")
        assert [t["name"] for t in catalog.place_tips(conn, hotel_id)] == ["Question Coffee"]
    assert 'value="Question Coffee"' in partner.get("/partners/host").text
