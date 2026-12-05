"""Step 2 of the December 2026 upgrade, part C (5 Dec 2026): My Bookings by email link. Booking needs no account; a guest
who lost a reference asks for a link by email and sees every booking made with that address, for 24 hours. The page
answers the same whether or not the address has bookings, and nothing is emailed until an email service is set up."""
import dataclasses
import re
import secrets
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from fichua.db import db, utcnow
from fichua.main import app
from fichua.services import mailer

EMAIL = "trips@example.com"
NAME = "My Bookings Test"


@pytest.fixture()
def email_on(monkeypatch):
    """An email service for the test: messages land in mailer.OUTBOX instead of being sent."""
    monkeypatch.setattr(mailer, "settings", dataclasses.replace(mailer.settings, smtp_url="memory://",
                                                                 mail_from="Fichua <bookings@example.com>"))
    mailer.OUTBOX.clear()
    with db.connect() as conn:
        conn.run("DELETE FROM login_attempts WHERE scope IN ('mylink_ip', 'mylink_email')")
    try:
        yield mailer.OUTBOX
    finally:
        mailer.OUTBOX.clear()
        with db.connect() as conn:
            conn.run("DELETE FROM bookings WHERE guest_name = :n", {"n": NAME})
            conn.run("DELETE FROM trip_links")
            conn.run("DELETE FROM login_attempts WHERE scope IN ('mylink_ip', 'mylink_email')")


def _booking(email: str, status: str = "confirmed", days: int = 30) -> tuple[str, str]:
    ref, token = "FCH-" + secrets.token_hex(3).upper(), secrets.token_urlsafe(16)
    check_in = date.today() + timedelta(days=days)
    with db.connect() as conn:
        room = conn.one("SELECT rt.id, rt.hotel_id FROM room_types rt JOIN hotels h ON h.id = rt.hotel_id "
                        "WHERE h.is_active = TRUE ORDER BY rt.id")
        conn.run("INSERT INTO bookings (id, reference, access_token, hotel_id, room_type_id, check_in, check_out, nights, "
                 "guests, total_price, currency, guest_name, guest_email, status, payment_status) VALUES (:id, :ref, :tok, "
                 ":h, :rt, :ci, :co, 2, 2, 300, 'USD', :name, :email, :status, :paid)",
                 {"id": secrets.token_hex(8), "ref": ref, "tok": token, "h": room["hotel_id"], "rt": room["id"],
                  "ci": check_in, "co": check_in + timedelta(days=2), "name": NAME, "email": email, "status": status,
                  "paid": "refunded" if status == "cancelled" else "paid"})
    return ref, token


def _link(message) -> str:
    found = re.search(r"https?://\S+/my-bookings\?t=([\w-]+)", message.get_content())
    assert found, message.get_content()
    return found.group(1)


def test_the_email_link_waits_for_an_email_service():
    guest = TestClient(app)
    page = guest.get("/manage").text
    assert "Find my booking" in page and "Email me the link" not in page and "Lost your reference?" not in page
    r = guest.post("/manage/link", data={"email": EMAIL}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/manage"
    assert "Our email service" not in guest.get("/privacy").text
    assert "Disallow: /my-bookings" in guest.get("/robots.txt").text


def test_a_link_by_email_shows_every_booking_made_with_the_address(email_on):
    guest = TestClient(app)
    coming, coming_token = _booking(EMAIL, days=30)
    old, old_token = _booking(EMAIL, status="cancelled", days=-40)
    other, _ = _booking("someone@example.com", days=20)
    page = guest.get("/manage").text
    assert "Lost your reference?" in page and 'action="/manage/link#link"' in page
    sent = guest.post("/manage/link", data={"email": " Trips@Example.com "})
    assert sent.status_code == 200 and "a link to all of them is on its way. It works for 24 hours." in sent.text
    assert len(email_on) == 1
    message = email_on[0]
    assert message["To"] == EMAIL and message["Subject"] == "Your bookings on Fichua"
    assert message["From"] == "Fichua <bookings@example.com>"
    body = message.get_content()
    assert f"every booking made on Fichua with {EMAIL}:" in body and "It works for 24 hours." in body
    assert "no one can open your bookings without it" in body
    token = _link(message)
    # The same answer for an address without bookings, and nothing goes out.
    nobody = guest.post("/manage/link", data={"email": "nobody@example.com"})
    assert nobody.status_code == 200 and "a link to all of them is on its way" in nobody.text and len(email_on) == 1

    trips = guest.get(f"/my-bookings?t={token}")
    assert trips.status_code == 200 and 'content="noindex"' in trips.text
    text = trips.text.split("<main", 1)[1]
    assert f"/bookings/{coming}?t={coming_token}" in text and f"/bookings/{old}?t={old_token}" in text
    assert other not in text  # never another guest's
    assert text.index("Coming up") < text.index(coming) < text.index("Past and cancelled") < text.index(old)
    assert "Paid · confirmed" in text and "Cancelled" in text
    # Only a hash of the token is kept, and the address never goes in the link.
    with db.connect() as conn:
        stored = conn.one("SELECT token_hash, email FROM trip_links WHERE email = :e", {"e": EMAIL})
    assert stored["token_hash"] != token and "example.com" not in token
    # A made-up token, or the real one after 24 hours: expired, with the way to ask again.
    assert guest.get("/my-bookings?t=made-up").status_code == 410
    with db.connect() as conn:
        conn.run("UPDATE trip_links SET expires_at = :past WHERE email = :e",
                 {"past": utcnow() - timedelta(minutes=1), "e": EMAIL})
    gone = guest.get(f"/my-bookings?t={token}")
    assert gone.status_code == 410 and "This link has expired" in gone.text and coming not in gone.text
    assert 'href="/manage"' in gone.text.split("<main", 1)[1]
    assert "Our email service" in guest.get("/privacy").text


def test_the_email_speaks_the_guests_language(email_on):
    guest = TestClient(app)
    guest.get("/lang/fr?next=/manage")
    _booking(EMAIL)
    page = guest.post("/manage/link", data={"email": EMAIL}).text
    assert "Vous avez perdu votre référence" in page and "un lien vers chacune d’elles vous a été envoyé" in page
    message = email_on[-1]
    assert message["Subject"] == "Vos réservations sur Fichua"
    body = message.get_content()
    assert body.startswith("Bonjour,") and "L’équipe Fichua" in body
    assert "Mes réservations" in guest.get(f"/my-bookings?t={_link(message)}").text


def test_bad_addresses_and_floods_are_turned_away(email_on):
    guest = TestClient(app)
    wrong = guest.post("/manage/link", data={"email": "not-an-email"})
    assert wrong.status_code == 422 and "Enter the email you booked with." in wrong.text and not email_on
    _booking("busy@example.com")
    for _ in range(3):
        assert guest.post("/manage/link", data={"email": "busy@example.com"}).status_code == 200
    flood = guest.post("/manage/link", data={"email": "busy@example.com"})
    assert flood.status_code == 429 and "Too many links asked for." in flood.text
    assert len(email_on) == 3
