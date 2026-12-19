"""What a page says after an action speaks the traveller's language, and Admin says plainly what "Demo place" does.

19 Dec 2026: after cancelling, the card refund sentence stayed in English on French, Chinese and Portuguese pages;
and four real places in Rwanda were saved as demo places, by a note that still described the labelled demo places
of before 8 Dec (since then a demo place is hidden everywhere).
"""
import ast
import re
from datetime import date, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from fichua import i18n
from fichua.db import db
from fichua.main import app
from fichua.routes import public
from fichua.services import mobile_money

CI = date.today() + timedelta(days=12)
STAY = {"check_in": CI.isoformat(), "check_out": (CI + timedelta(days=2)).isoformat()}
guest = TestClient(app)


def _page_messages() -> list[str]:
    """Every sentence routes/public.py gives a page as its message (the booking page shows it through t())."""
    tree = ast.parse(Path(public.__file__).read_text(encoding="utf-8"))
    return [node.value.value for node in ast.walk(tree)
            if isinstance(node, ast.Assign) and any(getattr(t, "id", None) == "message" for t in node.targets)
            and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)]


def test_every_page_message_is_translated():
    said = _page_messages() + list(mobile_money.SAY.values())
    assert "Your booking is cancelled." in said and len(said) > 5
    for lang, table in i18n.TABLES.items():
        missing = [s for s in said if s not in table]
        assert not missing, (lang, missing)


def _refundable_booking() -> tuple[str, str]:
    """A paid booking that can still be cancelled with a refund: (reference, token)."""
    for destination in ("Cotonou", "Kigali"):
        offers = guest.get("/api/search", params={"destination": destination, **STAY, "guests": 2,
                                                  "sort": "price"}).json()["results"]
        for offer in offers[:4]:
            form = {"room": offer["room"]["id"], **STAY, "guests": 2, "guest_name": "Ada Lovelace",
                    "guest_email": "ada@example.com", "guest_phone": "+250 788 000 111", "guest_language": "fr"}
            r = guest.post("/book", data=form, follow_redirects=False)
            assert r.status_code == 303 and r.headers["location"].startswith("/pay/"), r.text[-800:]
            ref, token = re.search(r"/pay/(FCH-\w+)\?t=(.+)", r.headers["location"]).groups()
            r = guest.post(f"/pay/{ref}", data={"t": token}, follow_redirects=False)
            assert r.status_code == 303
            if "Cancel and refund" in guest.get(r.headers["location"] + "&lang=en").text:
                return ref, token
    raise AssertionError("no refundable room in the seed")


def test_cancelled_booking_says_so_in_the_travellers_language():
    ref, token = _refundable_booking()
    r = guest.post(f"/bookings/{ref}/cancel", data={"t": token}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].endswith("&cancelled=1")
    said = {"fr": "Le remboursement arrive sur votre carte sous 5 à 10 jours ouvrés.",
            "zh": "退款将在 5 到 10 个工作日内退回您的银行卡。",
            "pt": "O reembolso chega ao seu cartão em 5 a 10 dias úteis.",
            "en": "Refunds reach your card in 5 to 10 working days."}
    for lang, sentence in said.items():
        page = guest.get(f"{r.headers['location']}&lang={lang}").text
        assert sentence in page, lang
        assert lang == "en" or "Your booking is cancelled" not in page, lang


def test_admin_says_a_demo_place_is_hidden(admin):
    with db.connect() as conn:
        hotel = conn.one("SELECT id, is_demo FROM hotels WHERE is_active = TRUE AND status = 'live' ORDER BY id")
    badge = '<span class="badge badge--warning">Hidden from travellers</span>'
    try:
        for demo in (True, False):
            with db.connect() as conn:
                conn.run("UPDATE hotels SET is_demo = :d WHERE id = :id", {"d": demo, "id": hotel["id"]})
            page = admin.get(f"/admin/approvals/{hotel['id']}").text
            assert "Hidden from travellers everywhere: search, destination pages and the place’s own page." in page
            assert "labelled “Demo place”" not in page
            assert (badge in page) is demo
            # The live place's box beside it said "Guests can find and book it." for a demo place too.
            assert ("Hidden: “Demo place” is ticked, so guests can't find or book it." in page) is demo
            assert ("Guests can find and book it." in page) is not demo
    finally:
        with db.connect() as conn:
            conn.run("UPDATE hotels SET is_demo = :d WHERE id = :id", {"d": hotel["is_demo"], "id": hotel["id"]})
