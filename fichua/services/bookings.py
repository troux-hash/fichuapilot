"""Bookings: hold → pay in full → confirm (commission, payout, WhatsApp) → manage / cancel.

Guest bookings start 'pending' and hold the room for a few minutes while the guest pays.
Offline bookings (walk-in, phone, ...) are added by the hotel, confirmed at once, and only
block inventory: no payment, no commission, no payout.
"""
from __future__ import annotations

import hashlib
import re
import secrets
import uuid
from datetime import date, timedelta

from urllib.parse import quote, urlencode

from ..db import Connection, utcnow
from . import app_settings, catalog, currency, mobile_money, notify, pawapay, payments, payouts, policies, taxes
from .dates import Stay

_REF_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no 0/O/1/I/L confusion
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
OFFLINE_SOURCES = ["Walk-in", "Phone", "WhatsApp", "Booking.com", "Other website"]


class BookingError(Exception):
    """User-facing booking problem (validation or sold out)."""


def room_label(name: str, rooms) -> str:
    """'Deluxe Double' for one room, 'Deluxe Double × 2' for several."""
    rooms = int(rooms or 1)
    return f"{name} × {rooms}" if rooms > 1 else name


def new_reference() -> str:
    return "FCH-" + "".join(secrets.choice(_REF_ALPHABET) for _ in range(6))


def validate_guest(name: str, email: str, phone: str, phone_required: bool = True) -> dict[str, str]:
    errors = {}
    if len(name.strip()) < 2:
        errors["guest_name"] = "Please enter the lead guest's full name."
    if not EMAIL_RE.match(email.strip()):
        errors["guest_email"] = "Please enter a valid email so we can find your booking."
    digits = re.sub(r"\D", "", phone or "")
    if phone_required and len(digits) < 8:
        errors["guest_phone"] = "Please enter your WhatsApp number with the country code, e.g. +250 788 000 000."
    elif phone and len(digits) < 8:
        errors["guest_phone"] = "That phone number looks too short."
    return errors


INVOICE_FIELDS = {"invoice_company": 120, "invoice_tax_id": 40, "invoice_address": 300, "invoice_reference": 60}


def validate_invoice(form: dict) -> dict[str, str]:
    """Invoice details are optional; once any is given, the company name is what makes them usable."""
    given = any((form.get(k) or "").strip() for k in INVOICE_FIELDS)
    if given and not (form.get("invoice_company") or "").strip():
        return {"invoice_company": "Enter the company name for the invoice, or leave the invoice details empty."}
    return {}


def create_booking(conn: Connection, stay: Stay, room_type_id: str, *, guest_name: str, guest_email: str = "",
                   guest_phone: str = "", special_requests: str = "", guest_language: str = "en",
                   source: str = "fichua", offline_source: str | None = None,
                   agreed_amount: float | None = None, **invoice: str) -> dict:
    # Lock the room type so two checkouts can't take the last room at once (Postgres).
    room = conn.one("SELECT id, hotel_id FROM room_types WHERE id = :rt" + conn.lock_clause(), {"rt": room_type_id})
    if not room:
        raise BookingError("That room type no longer exists.")
    # A demo place explains Fichua; it never takes real money (design review F01). Test bookings stay possible.
    if source != "offline" and payments.any_live() and conn.scalar(
            "SELECT is_demo FROM hotels WHERE id = :h", {"h": room["hotel_id"]}):
        raise BookingError("This is a demo place, shown to explain Fichua. It can’t be booked.")
    live = catalog.availability(conn, stay, room_type_id=room_type_id, include_inactive=(source == "offline"))
    if not live:
        raise BookingError("Sorry — this room just sold out for these dates. Please pick another." if stay.rooms == 1
                           else f"Sorry — fewer than {stay.rooms} of these rooms are left for these dates. "
                                "Please pick another room or fewer rooms.")
    offline = source == "offline"
    # A Fichua booking carries the taxes due in the place's country, which Fichua collects and pays (services/taxes.py).
    # An offline booking is paid at the hotel, outside Fichua: no taxes through Fichua, just the agreed amount.
    lines = [] if offline else live[0]["taxes"]
    total = round(float(agreed_amount), 2) if offline and agreed_amount else round(live[0]["total_price"], 2)
    room_total = total if offline else round(live[0]["room_total"], 2)
    hold = int(app_settings.get_float(conn, "hold_minutes") or 35)
    booking = {
        "id": str(uuid.uuid4()),
        "reference": new_reference(),
        "access_token": secrets.token_urlsafe(16),
        "hotel_id": room["hotel_id"],
        "room_type_id": room_type_id,
        "check_in": stay.check_in,
        "check_out": stay.check_out,
        "nights": stay.nights,
        "guests": stay.guests,
        "rooms": stay.rooms,
        "total_price": total,
        "room_total": room_total,
        "tax_total": taxes.total(lines),
        "currency": "USD",
        "guest_name": guest_name.strip(),
        "guest_email": guest_email.strip().lower(),
        "guest_phone": guest_phone.strip(),
        "special_requests": special_requests.strip()[:1000],
        "status": "confirmed" if offline else "pending",
        "source": "offline" if offline else "fichua",
        "payment_status": "n/a" if offline else "pending",
        "hold_expires_at": None if offline else utcnow() + timedelta(minutes=hold),
        "offline_source": offline_source if offline else None,
        "guest_language": guest_language if guest_language in ("en", "fr") else "en",
        # Who the receipt is for when the guest travels for work; the hotel sees it to issue its own invoice.
        **{k: (str(invoice.get(k) or "").strip()[:size] or None) for k, size in INVOICE_FIELDS.items()},
    }
    conn.run(
        "INSERT INTO bookings (id, reference, access_token, hotel_id, room_type_id, check_in, check_out, nights, "
        "guests, rooms, total_price, room_total, tax_total, currency, guest_name, guest_email, guest_phone, "
        "special_requests, status, source, payment_status, hold_expires_at, offline_source, guest_language, "
        "invoice_company, invoice_tax_id, invoice_address, invoice_reference) VALUES (:id, :reference, :access_token, "
        ":hotel_id, :room_type_id, :check_in, :check_out, :nights, :guests, :rooms, :total_price, :room_total, "
        ":tax_total, :currency, :guest_name, :guest_email, :guest_phone, :special_requests, :status, :source, "
        ":payment_status, :hold_expires_at, :offline_source, :guest_language, :invoice_company, :invoice_tax_id, "
        ":invoice_address, :invoice_reference)", booking)
    conn.run_many(
        "INSERT INTO booking_nights (booking_id, room_type_id, stay_date, units) VALUES (:b, :rt, :d, :u)",
        [{"b": booking["id"], "rt": room_type_id, "d": stay.check_in + timedelta(days=i), "u": stay.rooms}
         for i in range(stay.nights)])
    if lines:
        taxes.save(conn, booking["id"], lines)
    booking["taxes"] = lines
    return booking


def _load(conn: Connection, booking_id: str, lock: bool = False) -> dict | None:
    return conn.one("SELECT * FROM bookings WHERE id = :id" + (conn.lock_clause() if lock else ""), {"id": booking_id})


def confirm_payment(conn: Connection, booking_id: str, *, provider: str, provider_ref: str,
                    local_amount: float | None = None, local_currency: str | None = None) -> dict | None:
    """Idempotent: safe to call from the success page, the Stripe webhook and PawaPay's callback. A mobile money
    payment also records what the traveller paid in the place's currency (`local_amount`, `local_currency`)."""
    b = _load(conn, booking_id, lock=True)
    if not b or b["payment_status"] == "paid":
        return b
    hotel = conn.one("SELECT * FROM hotels WHERE id = :id", {"id": b["hotel_id"]})
    room = conn.one("SELECT name FROM room_types WHERE id = :id", {"id": b["room_type_id"]})
    pct = hotel.get("commission_pct")
    pct = float(pct) if pct is not None else app_settings.get_float(conn, "commission_pct")
    total = float(b["total_price"])
    # Fichua's fee and the host's payout come from the host's price; the taxes go to the authorities.
    host_price = float(b["room_total"]) if b.get("room_total") is not None else total
    commission = round(host_price * pct / 100.0, 2)
    conn.run("UPDATE bookings SET status = 'confirmed', payment_status = 'paid', paid_at = :t, "
             "hold_expires_at = NULL, commission_pct = :pct, commission_amount = :c, payout_amount = :p "
             "WHERE id = :id", {"t": utcnow(), "pct": pct, "c": commission, "p": round(host_price - commission, 2),
                                "id": booking_id})
    # Real money owes real taxes; a test payment (no live keys) owes nothing.
    taxes.on_paid(conn, booking_id, live=(provider == "stripe" and payments.card_is_live())
                  or (provider == "pawapay" and pawapay.is_live()))
    conn.run("INSERT INTO payments (id, booking_id, provider, provider_ref, amount, currency, status, local_amount, "
             "local_currency) VALUES (:id, :b, :prov, :ref, :a, 'USD', 'paid', :la, :lc)",
             {"id": str(uuid.uuid4()), "b": booking_id, "prov": provider, "ref": provider_ref, "a": total,
              "la": local_amount, "lc": local_currency})
    b = _load(conn, booking_id)
    payout_id = payouts.schedule(conn, b)
    if app_settings.get(conn, "payout_timing") == "immediate":
        payouts.release(conn, payout_id)
    notify.booking_paid(conn, b, hotel, room["name"] if room else "Room",
                        paid_local=_figure(local_amount, local_currency) if local_amount else None)
    return b


def room_still_free(conn: Connection, booking: dict) -> bool:
    """Whether a booking whose hold ran out can still have its rooms: none of its nights taken since (for a payment
    that came through late). Locks the room type first, as create_booking does, so the last room can't go twice."""
    conn.one("SELECT id FROM room_types WHERE id = :rt" + conn.lock_clause(), {"rt": booking["room_type_id"]})
    stay = Stay(date.fromisoformat(str(booking["check_in"])[:10]), date.fromisoformat(str(booking["check_out"])[:10]),
                int(booking["guests"]), int(booking.get("rooms") or 1))
    return bool(catalog.availability(conn, stay, room_type_id=booking["room_type_id"], include_inactive=True,
                                     exclude_booking_id=booking["id"]))


def _figure(amount, code: str | None) -> str:
    """'116,000 RWF' / '45 200 FCFA': what was paid by mobile money."""
    return currency.local_figure(int(float(amount)), "FCFA" if code == "XOF" else (code or ""))


BOOKING_DETAIL_SQL = """
SELECT b.*, h.name AS hotel_name, h.city, h.country, h.address, h.area, h.lat, h.lng, h.image_urls,
       h.whatsapp AS hotel_whatsapp, h.phone AS hotel_phone, h.cancellation_policy,
       h.check_in_time, h.check_out_time, rt.name AS room_name,
       h.host_name, h.host_consent_at, h.legal_name AS hotel_legal_name, h.tax_id AS hotel_tax_id,
       rt.free_cancellation, rt.breakfast_included
FROM bookings b
JOIN hotels h ON h.id = b.hotel_id
JOIN room_types rt ON rt.id = b.room_type_id
"""


def get_booking(conn: Connection, reference: str, token: str) -> dict | None:
    row = conn.one(BOOKING_DETAIL_SQL + " WHERE b.reference = :ref", {"ref": reference.upper()})
    if not row or not secrets.compare_digest(row["access_token"], token or ""):
        return None
    return _decorate(conn, row)


def find_booking(conn: Connection, reference: str, email: str) -> dict | None:
    row = conn.one(BOOKING_DETAIL_SQL + " WHERE b.reference = :ref AND b.guest_email = :email",
                   {"ref": reference.strip().upper(), "email": email.strip().lower()})
    return _decorate(conn, row) if row else None


TRIP_LINK_HOURS = 24


def _token_hash(token: str) -> str:
    return hashlib.sha256((token or "").encode()).hexdigest()


def for_email(conn: Connection, email: str) -> list[dict]:
    """Every booking made with this email (My Bookings), newest stay first; holds that ran out are left out."""
    rows = conn.all(BOOKING_DETAIL_SQL + " WHERE b.guest_email = :email ORDER BY b.check_in DESC, b.created_at DESC",
                    {"email": (email or "").strip().lower()})
    return [b for b in (_decorate(conn, r) for r in rows) if not b["is_expired"]]


def new_trip_link(conn: Connection, email: str) -> str:
    """A token for a link to every booking made with this email, good for 24 hours. Only its hash is stored."""
    token, now = secrets.token_urlsafe(24), utcnow()
    conn.run("DELETE FROM trip_links WHERE expires_at < :now", {"now": now})
    conn.run("INSERT INTO trip_links (token_hash, email, expires_at) VALUES (:h, :e, :x)",
             {"h": _token_hash(token), "e": email.strip().lower(), "x": now + timedelta(hours=TRIP_LINK_HOURS)})
    return token


def trip_link_email(conn: Connection, token: str) -> str | None:
    """The email a My Bookings link was sent to, while the link still works."""
    if not token:
        return None
    return conn.scalar("SELECT email FROM trip_links WHERE token_hash = :h AND expires_at > :now",
                       {"h": _token_hash(token), "now": utcnow()})


def _decorate(conn: Connection, row: dict) -> dict:
    photos = catalog.media_urls(conn, "hotel", [row["hotel_id"]]).get(row["hotel_id"], [])
    row["image"] = (photos + catalog.split_list(row.pop("image_urls")) or [catalog.PLACEHOLDER_IMAGE])[0]
    expired = (row["status"] == "pending" and row.get("hold_expires_at")
               and row["hold_expires_at"] <= utcnow().isoformat())
    row["is_expired"] = bool(expired)
    row["awaiting_payment"] = row["status"] == "pending" and not expired
    # The same rule as the badge the guest saw before paying (services/policies.py).
    row["free_until"] = policies.free_until(row.get("cancellation_policy"), row["free_cancellation"], row["check_in"])
    row["can_cancel"] = (row["status"] == "confirmed" and row["free_until"] is not None
                         and date.today() <= row["free_until"])
    # How it was paid: mobile money also shows the exact amount in the place's currency.
    pay = conn.one("SELECT provider, local_amount, local_currency FROM payments WHERE booking_id = :b "
                   "ORDER BY created_at DESC LIMIT 1", {"b": row["id"]}) if row["payment_status"] in ("paid", "refunded") else None
    row["paid_by"] = pay["provider"] if pay else None
    row["paid_local"] = _figure(pay["local_amount"], pay["local_currency"]) if pay and pay["local_amount"] else None
    # The same, for pages to write in their own number style (web.local_money).
    row["paid_local_amount"] = float(pay["local_amount"]) if pay and pay["local_amount"] else None
    row["paid_local_currency"] = pay["local_currency"] if pay else None
    # The taxes in the price, each with when Fichua pays it to its authority (or paid it). Bookings made before
    # 8 Dec 2026 have none: their price had no taxes added.
    row["tax_lines"] = taxes.booking_lines(conn, row["id"])
    row["tax_total"] = float(row.get("tax_total") or 0)
    row["room_total"] = float(row["room_total"]) if row.get("room_total") is not None else float(row["total_price"])
    row["full_address"] = catalog.full_address(row)
    row["map_url"] = catalog.map_links(row)["map_url"]
    row.update(contact_links(row))
    return row


def contact_links(row: dict) -> dict:
    """Call and WhatsApp links for the hotel, in the international format phones need."""
    phone = currency.international_phone(row.get("hotel_phone"), row.get("country"))
    whatsapp = currency.international_phone(row.get("hotel_whatsapp") or row.get("hotel_phone"), row.get("country"))
    day = lambda value: date.fromisoformat(value[:10]).strftime("%d %b")  # noqa: E731
    hello = (f"Hello, I have a Fichua booking at {row.get('hotel_name')}: {row.get('reference')}, "
             f"{day(row['check_in'])} to {day(row['check_out'])}.")
    return {"hotel_tel": f"+{phone}" if phone else None,
            # %20 rather than +: WhatsApp documents percent-encoding for the message text.
            "hotel_wa": f"https://wa.me/{whatsapp}?" + urlencode({"text": hello}, quote_via=quote) if whatsapp else None}


def cancel_booking(conn: Connection, reference: str, token: str) -> dict:
    booking = get_booking(conn, reference, token)
    if not booking:
        raise BookingError("Booking not found.")
    if not booking["can_cancel"]:
        raise BookingError("This booking can no longer be cancelled online. Please contact the hotel.")
    refunded = False
    payment = None
    if booking["payment_status"] == "paid":
        payment = conn.one("SELECT * FROM payments WHERE booking_id = :b AND status = 'paid'", {"b": booking["id"]})
        if payment and payment["provider"] == "stripe":
            payments.refund(payment["provider_ref"])
        elif payment and payment["provider"] == "pawapay":  # back to the wallet that paid, in its currency
            mobile_money.refund(conn, payment, booking["reference"])
        if payment:
            conn.run("UPDATE payments SET status = 'refunded' WHERE id = :id", {"id": payment["id"]})
        refunded = True
        taxes.on_refund(conn, booking["id"], booking["reference"])  # the taxes went back with the payment
    conn.run("UPDATE bookings SET status = 'cancelled', payment_status = :ps WHERE id = :id",
             {"ps": "refunded" if refunded else booking["payment_status"], "id": booking["id"]})
    payouts.on_cancel(conn, booking["id"])
    hotel = conn.one("SELECT * FROM hotels WHERE id = :id", {"id": booking["hotel_id"]})
    mobile = payment and payment["provider"] == "pawapay" and payment.get("local_amount")
    notify.booking_cancelled(conn, booking, hotel, refunded,
                             to_wallet=_figure(payment["local_amount"], payment["local_currency"]) if mobile else None)
    booking.update(status="cancelled", can_cancel=False, payment_status="refunded" if refunded else booking["payment_status"])
    return booking


def cancel_offline(conn: Connection, booking_id: str, hotel_id: str) -> bool:
    return conn.run("UPDATE bookings SET status = 'cancelled' WHERE id = :id AND hotel_id = :h "
                    "AND source = 'offline'", {"id": booking_id, "h": hotel_id}) > 0


def hotel_bookings(conn: Connection, hotel_id: str, show: str = "upcoming") -> list[dict]:
    where = "b.hotel_id = :h AND (b.status = 'confirmed' OR b.status = 'cancelled')"
    if show == "upcoming":
        where += " AND b.check_out >= :today AND b.status = 'confirmed'"
    elif show == "past":
        where += " AND b.check_out < :today"
    elif show == "cancelled":
        where += " AND b.status = 'cancelled'"
    return conn.all(
        "SELECT b.*, rt.name AS room_name, p.status AS payout_status, "
        "b.nights * COALESCE(b.rooms, 1) AS room_nights FROM bookings b "
        "JOIN room_types rt ON rt.id = b.room_type_id LEFT JOIN payouts p ON p.booking_id = b.id "
        f"WHERE {where} ORDER BY b.check_in", {"h": hotel_id, "today": date.today()})
