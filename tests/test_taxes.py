"""Taxes on stays (8 Dec 2026): every tax due on a stay in Rwanda, Benin and Côte d'Ivoire is added to the host's price,
shown line by line before paying, collected with the payment and paid by Fichua to the authority named. Travellers see
when each tax was paid; test bookings owe nothing."""
import re
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from fichua.db import db
from fichua.main import app
from fichua.services import bookings, dates, notify, payments, taxes

RATES = {"rate_RWF": "1450", "rate_XOF": "565"}
CI = date.today() + timedelta(days=45)
CO = CI + timedelta(days=2)
STAY = {"check_in": CI.isoformat(), "check_out": CO.isoformat(), "guests": 2}
guest = TestClient(app)


def _lines(hotel: dict, nightly: list, rooms: int = 1) -> dict:
    return {line["rule_id"]: line for line in taxes.stay_lines(hotel, nightly, rooms, RATES)}


def _first(destination: str) -> dict:
    results = guest.get("/api/search", params={"destination": destination, **STAY, "sort": "price"}).json()["results"]
    assert results, f"no availability in {destination}"
    return results[0]


# ------------------------------------------------------------------ the rules, country by country

def test_rwanda_tourism_tax_always_and_vat_only_for_registered_places():
    plain = _lines({"country": "Rwanda"}, [100, 100])
    assert set(plain) == {"RW-TOURISM"}
    assert plain["RW-TOURISM"]["amount"] == 6.0 and plain["RW-TOURISM"]["local_amount"] == 8700
    assert plain["RW-TOURISM"]["authority"] == "Rwanda Revenue Authority (RRA)"
    registered = _lines({"country": "Rwanda", "vat_registered": True}, [100, 100])
    assert set(registered) == {"RW-VAT", "RW-TOURISM"} and registered["RW-VAT"]["amount"] == 36.0


def test_benin_stay_tax_follows_the_nights_price_band_for_each_room():
    hotel = {"country": "Benin"}
    assert set(_lines(hotel, [56])) == {"BJ-SEJOUR"}                 # VAT only once the place is registered
    assert _lines(hotel, [30])["BJ-SEJOUR"]["unit_local"] == 500      # 16,950 FCFA a night
    assert _lines(hotel, [56])["BJ-SEJOUR"]["unit_local"] == 1500     # 31,640 FCFA
    top = _lines(hotel, [200, 200], rooms=2)["BJ-SEJOUR"]             # 113,000 FCFA: two rooms, two nights
    assert top["unit_local"] == 2500 and top["local_amount"] == 10000 and top["amount"] == round(10000 / 565, 2)
    mixed = _lines(hotel, [30, 56])["BJ-SEJOUR"]                      # nights in two bands: no single rate
    assert mixed["unit_local"] is None and mixed["local_amount"] == 2000
    assert "BJ-TVA" in _lines({**hotel, "vat_registered": True}, [56])


def test_cote_divoire_development_tax_and_the_night_tax_by_class():
    hotel = {"country": "Côte d’Ivoire", "star_rating": 3, "property_type": "Hotel"}  # either apostrophe works
    lines = _lines(hotel, [100, 100])
    assert set(lines) == {"CI-TDT", "CI-NUITEE"}
    assert lines["CI-TDT"]["rate"] == 2.5 and lines["CI-TDT"]["amount"] == 5.0
    assert lines["CI-NUITEE"]["unit_local"] == 2000 and lines["CI-NUITEE"]["local_amount"] == 4000
    assert _lines({**hotel, "star_rating": 1}, [100])["CI-NUITEE"]["unit_local"] == 1000
    assert _lines({**hotel, "star_rating": None}, [100])["CI-NUITEE"]["unit_local"] == 500
    assert _lines({**hotel, "property_type": "Apartment"}, [100])["CI-NUITEE"]["unit_local"] == 1000
    assert _lines({**hotel, "tax_class": "residence_small"}, [100])["CI-NUITEE"]["unit_local"] == 500


def test_the_traveller_pays_the_hosts_price_plus_the_taxes():
    offer = taxes.priced({"total_price": 200.0, "nightly": [100, 100], "rooms": 1}, {"country": "Rwanda"}, RATES)
    assert offer["room_total"] == 200 and offer["tax_total"] == 6 and offer["total_price"] == 206
    assert taxes.night_with_taxes({"country": "Rwanda"}, 100, 1, RATES) == 103
    assert taxes.due_date("RW-TOURISM", "2026-12") == date(2027, 1, 15)
    assert taxes.due_date("BJ-SEJOUR", "2027-03") == date(2027, 4, 10)


# ------------------------------------------------------------------ what travellers see

def test_prices_are_all_in_and_checkout_lists_each_tax_with_who_receives_it():
    offer = _first("Abidjan")
    assert offer["total_price"] == pytest.approx(offer["room_total"] + offer["tax_total"]) and offer["tax_total"] > 0
    page = guest.get("/book", params={"room": offer["room"]["id"], **STAY}).text
    assert "Tourism development tax" in page and "Municipal night tax" in page
    assert "Tourism Development Fund" in page and "town council (commune)" in page and 'href="/taxes"' in page
    fr = TestClient(app)
    fr.cookies.set("lang", "fr")
    page = fr.get("/book", params={"room": offer["room"]["id"], **STAY}).text
    assert "Taxe pour le développement touristique" in page and "Taxe communale de nuitée" in page


def test_the_taxes_page_lists_every_tax_in_four_languages():
    page = guest.get("/taxes").text.replace("\xa0", " ").replace(" ", " ")
    assert "Every tax, shown and paid" in page and "Rwanda Revenue Authority (RRA)" in page
    for rule in taxes.RULES:
        assert rule["official"] in page and rule["law"] in page, rule["id"]
    assert "1,500 FCFA a room a night, when the night costs up to 100,000 FCFA" in page
    for lang, words in (("fr", "Taxe de séjour"), ("zh", "旅游税"), ("pt", "Taxa de turismo")):
        c = TestClient(app)
        c.cookies.set("lang", lang)
        assert words in c.get("/taxes").text, lang
    assert 'href="/taxes"' in guest.get("/help").text


def test_a_test_booking_shows_its_taxes_and_owes_nothing():
    offer = _first("Kigali")
    form = {"room": offer["room"]["id"], **STAY, "guest_name": "Tess Tax", "guest_email": "tess@example.com",
            "guest_phone": "+250 788 000 321"}
    loc = guest.post("/book", data=form, follow_redirects=False).headers["location"]
    ref, token = re.search(r"/pay/(FCH-\w+)\?t=(.+)", loc).groups()
    assert "Includes" in guest.get(loc).text
    guest.post(f"/pay/{ref}", data={"t": token})
    with db.connect() as conn:
        b = conn.one("SELECT * FROM bookings WHERE reference = :r", {"r": ref})
        lines = conn.all("SELECT * FROM booking_taxes WHERE booking_id = :b", {"b": b["id"]})
    assert float(b["room_total"]) == offer["room_total"] and float(b["tax_total"]) == offer["tax_total"]
    assert float(b["total_price"]) == pytest.approx(float(b["room_total"]) + float(b["tax_total"]))
    assert [line["rule_id"] for line in lines] == ["RW-TOURISM"] and lines[0]["status"] == "test"
    page = guest.get(f"/bookings/{ref}", params={"t": token}).text
    assert "Taxes on your stay" in page and "Test booking: nothing is paid" in page
    receipt = guest.get(f"/bookings/{ref}/receipt", params={"t": token}).text
    assert "Tourism tax on accommodation" in receipt and "Rwanda Revenue Authority (RRA)" in receipt
    assert "taxes included. Nothing more to pay." in guest.get(f"/bookings/{ref}/door", params={"t": token}).text
    with db.connect() as conn:
        assert not [g for g in taxes.owed(conn) if g["hotel_id"] == b["hotel_id"]]  # nothing to pay for a test
        assert taxes.test_summary(conn)["bookings"] >= 1


def test_stripe_shows_the_room_and_each_tax_on_its_own_line(monkeypatch):
    sent = {}
    monkeypatch.setattr(payments, "stripe_request", lambda method, path, data=None: sent.update(data) or {"id": "cs"})
    line = taxes.stay_lines({"country": "Rwanda"}, [100, 100], 1, RATES)[0]
    payments.create_checkout(booking={"id": "b1", "reference": "FCH-TAX001", "guest_email": "a@example.com",
                                      "total_price": 206.0, "taxes": [line], "check_in": CI, "check_out": CO,
                                      "nights": 2},
                             hotel_name="Hill Lodge", room_name="Double", success_url="https://x/s", cancel_url="https://x/c")
    items = sent["line_items"]
    assert [i["price_data"]["unit_amount"] for i in items] == [20000, 600]
    assert items[1]["price_data"]["product_data"]["name"] == "Tourism tax (3%)"
    assert "Rwanda Revenue Authority" in items[1]["price_data"]["product_data"]["description"]


# ------------------------------------------------------------------ real money: owed, paid, refunded

def test_a_live_payment_owes_the_taxes_until_the_team_records_paying_them(admin, monkeypatch):
    offer = _first("Kigali")
    with db.connect() as conn:
        b = bookings.create_booking(conn, dates.Stay(CI + timedelta(days=3), CO + timedelta(days=3), 2),
                                    offer["room"]["id"], guest_name="Lia Live", guest_email="lia@example.com",
                                    guest_phone="+250788000654")
    monkeypatch.setattr(payments, "card_is_live", lambda: True)
    sent = []
    monkeypatch.setattr(notify, "queue", lambda conn, **kw: sent.append(kw))
    with db.connect() as conn:
        bookings.confirm_payment(conn, b["id"], provider="stripe", provider_ref="pi_live_tax")
        lines = taxes.booking_lines(conn, b["id"])
        group = next(g for g in taxes.owed(conn) if g["hotel_id"] == b["hotel_id"] and g["rule_id"] == "RW-TOURISM")
    assert [line["status"] for line in lines] == ["due"] and lines[0]["due_on"] == taxes.due_date("RW-TOURISM",
                                                                                                  lines[0]["period"])
    # The messages say the taxes are inside the amount; the approved texts don't change.
    params = {m["role"]: m["params"] for m in sent if m.get("kind") == "booking_paid"}
    assert params["guest"][5].endswith("taxes included") and "taxes Fichua pays to the authorities" in params["hotel"][5]
    assert "(incl. $" in params["admin"][2]

    page = admin.get("/admin/taxes").text
    assert "Record payment" in page and 'value="RW-TOURISM"' in page
    assert "Lia Live" not in page  # the team sees places and sums there, not guests
    csv = admin.get("/admin/taxes/export.csv", params={"rule": "RW-TOURISM", "period": group["period"],
                                                        "hotel": b["hotel_id"]}).text
    assert b["reference"] in csv
    bad = admin.post("/admin/taxes/pay", data={"rule_id": "RW-TOURISM", "period": group["period"],
                                               "hotel_id": b["hotel_id"], "paid_on": date.today().isoformat()},
                     follow_redirects=False)
    assert "error=" in bad.headers["location"]  # no receipt number, nothing recorded
    r = admin.post("/admin/taxes/pay", data={"rule_id": "RW-TOURISM", "period": group["period"],
                                             "hotel_id": b["hotel_id"], "paid_on": date.today().isoformat(),
                                             "reference": "RRA-2027-000123"}, follow_redirects=False)
    assert r.status_code == 303 and "done=" in r.headers["location"]
    page = guest.get(f"/bookings/{b['reference']}", params={"t": b["access_token"]}).text
    assert "Paid on" in page and "RRA-2027-000123" in page
    with db.connect() as conn:
        assert not [g for g in taxes.owed(conn) if g["hotel_id"] == b["hotel_id"] and g["period"] == group["period"]
                    and g["rule_id"] == "RW-TOURISM"]
        # Refunded after the tax was paid: a credit comes off the next payment to the authority.
        taxes.on_refund(conn, b["id"], b["reference"])
        credit = conn.one("SELECT * FROM booking_taxes WHERE booking_id = :b AND amount < 0", {"b": b["id"]})
    assert credit["status"] == "due" and float(credit["amount"]) == -float(lines[0]["amount"])


def test_cancelling_in_time_refunds_the_taxes_with_the_stay():
    offer = _first("Kigali")
    with db.connect() as conn:
        b = bookings.create_booking(conn, dates.Stay(CI + timedelta(days=6), CO + timedelta(days=6), 2),
                                    offer["room"]["id"], guest_name="Cal Cancel", guest_email="cal@example.com",
                                    guest_phone="+250788000655")
        bookings.confirm_payment(conn, b["id"], provider="test", provider_ref="test_tax_cancel")
        can_cancel = bookings.get_booking(conn, b["reference"], b["access_token"])["can_cancel"]
    if not can_cancel:
        pytest.skip("the cheapest Kigali room is non-refundable")
    with db.connect() as conn:
        bookings.cancel_booking(conn, b["reference"], b["access_token"])
        statuses = {line["status"] for line in conn.all("SELECT status FROM booking_taxes WHERE booking_id = :b",
                                                         {"b": b["id"]})}
    assert statuses == {"void"}


def test_the_team_marks_a_place_registered_for_vat_and_new_prices_carry_it(admin):
    offer = _first("Kigali")
    hotel_id = offer["hotel"]["id"]
    try:
        r = admin.post(f"/admin/approvals/{hotel_id}/taxes", data={"vat_registered": "1"}, follow_redirects=False)
        assert r.status_code == 303 and "decided=taxes" in r.headers["location"]
        again = next(o for o in guest.get("/api/search", params={"destination": "Kigali", **STAY}).json()["results"]
                     if o["room"]["id"] == offer["room"]["id"])
        assert {line["rule_id"] for line in again["taxes"]} == {"RW-VAT", "RW-TOURISM"}
        assert again["tax_total"] == pytest.approx(round(offer["room_total"] * 0.18, 2) + offer["tax_total"], abs=0.01)
        assert "Registered for VAT" in admin.get(f"/admin/approvals/{hotel_id}").text
    finally:
        admin.post(f"/admin/approvals/{hotel_id}/taxes", data={})
    back = next(o for o in guest.get("/api/search", params={"destination": "Kigali", **STAY}).json()["results"]
                if o["room"]["id"] == offer["room"]["id"])
    assert {line["rule_id"] for line in back["taxes"]} == {"RW-TOURISM"}
