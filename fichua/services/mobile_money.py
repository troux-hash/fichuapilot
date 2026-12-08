"""Mobile money bookings through PawaPay (8 Dec 2026): the traveller pays the place's own currency on PawaPay's page,
from MTN MoMo, Airtel Money, Moov Money, Orange Money or Wave, and a refund goes back to the wallet that paid. The
hosts' payouts are in services/payouts.py; the calls to PawaPay in services/pawapay.py.

Fichua only believes what PawaPay says when Fichua asks it, with its own token: a callback just names the payment to
look up, so posting a made-up one confirms nothing.
"""
from __future__ import annotations

import uuid
from datetime import datetime

from ..db import Connection, utcnow
from . import app_settings, currency, pawapay, payouts
from .pawapay import PawaPayError

# Fichua's status for a checkout, from PawaPay's. `new`: stored, PawaPay not answered yet. `check`: paid, but not the
# amount asked (the team looks). `duplicate`: a second payment for a booking already paid, sent straight back.
STATUS = {"WAITING_PAYMENT": "open", "PROCESSING": "open", "COMPLETED": "paid", "FAILED": "failed",
          "EXPIRED": "expired", "CANCELLED": "cancelled"}
OPEN = ("new", "open")
ENDED = ("failed", "expired", "cancelled", "rejected")
BUFFER_MINUTES = 5  # PawaPay's page closes this long before the room's hold ends, so a late payment still finds it

# Why a payment didn't go through, in the traveller's words (PawaPay's deposit failure codes).
REASONS = {
    "PAYMENT_NOT_APPROVED": "The payment wasn’t approved on the phone.",
    "INSUFFICIENT_BALANCE": "There wasn’t enough money in the account.",
    "PAYER_NOT_FOUND": "That number has no mobile money account with this network.",
    "PAYER_LIMIT_REACHED": "The account has reached its limit.",
}


def quote(conn: Connection, amount_usd, country: str | None) -> dict | None:
    """What a traveller pays by mobile money for a price in dollars: the team's exchange rate, to the nearest 100,
    the same figure as every local price on the site (currency.local_amount). None where mobile money can't be used.
    `text` is for messages; pages show `amount` in their own number style (web.local_money)."""
    m, info = pawapay.market(country), currency.country_info(country)
    if not (pawapay.configured() and m and info):
        return None
    rate = app_settings.get_float(conn, f"rate_{m['currency']}")
    if rate <= 0:
        return None
    amount = max(100, currency.round_local(float(amount_usd) * rate))
    return {"amount": amount, "currency": m["currency"], "country": m["country"],
            "text": currency.local_figure(amount, info["label"]), "networks": list(m["networks"].values())}


def payer_phone(phone: str | None, country: str | None) -> str | None:
    """The traveller's WhatsApp number, filled in on PawaPay's page when it is from the place's country (they can change
    it there). Digits with the country code, as PawaPay wants them."""
    info = currency.country_info(country)
    digits = currency.international_phone(phone, country) if phone else ""
    if not info or not digits.startswith(info["dial"]) or not 11 <= len(digits) <= 13:
        return None
    return digits


def latest(conn: Connection, booking_id: str) -> dict | None:
    """The booking's last try at paying by mobile money."""
    return conn.one("SELECT * FROM mobile_checkouts WHERE booking_id = :b "
                    "ORDER BY created_at DESC, CASE WHEN status = 'rejected' THEN 1 ELSE 0 END LIMIT 1",
                    {"b": booking_id})


def view(row: dict | None) -> dict | None:
    """The last try, for the booking page: where it stands and, if it failed, why in the traveller's words."""
    if not row:
        return None
    code = (row.get("failure") or "").split(":", 1)[0].strip()
    return {"status": row["status"], "open": row["status"] in OPEN, "ended": row["status"] in ENDED,
            "url": row.get("redirect_url"), "reason": REASONS.get(code),
            "amount": float(row["amount"]), "currency": row["currency"]}


def _minutes_left(booking: dict) -> int:
    """How long PawaPay's page may stay open: until a few minutes before the room's hold ends."""
    hold = booking.get("hold_expires_at")
    if not hold:
        return 30
    if isinstance(hold, str):
        hold = datetime.fromisoformat(hold[:19])
    return int(min(60, (hold - utcnow()).total_seconds() / 60 - BUFFER_MINUTES))


def start(conn: Connection, booking: dict, *, return_url, language: str) -> str | None:
    """Opens PawaPay's payment page for a booking on hold and returns its address; None if the booking is paid
    already. `return_url(checkout_id)` is where PawaPay sends the traveller back."""
    if booking.get("payment_status") == "paid":
        return None
    if booking.get("status") != "pending":
        raise PawaPayError("This booking can’t be paid any more.")
    country = conn.scalar("SELECT country FROM hotels WHERE id = :h", {"h": booking["hotel_id"]})
    q = quote(conn, booking["total_price"], country)
    if not q:
        raise PawaPayError("Mobile money isn’t available for this place yet.")
    minutes = _minutes_left(booking)
    if minutes < 3:
        raise PawaPayError("This checkout expired and the room was released. Please book again.")
    last = latest(conn, booking["id"])
    if last and last["status"] in OPEN:  # a page still open: send the traveller back to it rather than open another
        state = sync(conn, last["id"])
        if state == "paid":
            return None
        if state in OPEN and last.get("redirect_url"):
            return last["redirect_url"]
    phone = payer_phone(booking.get("guest_phone"), country)
    checkout_id, response = _open(conn, booking, q, minutes, phone, return_url, language)
    if response.get("status") == "REJECTED" and phone and any(
            word in pawapay.failure(response) for word in ("PHONE", "PAYER")):
        # PawaPay didn't take the WhatsApp number: open the page without it, the traveller types theirs there.
        checkout_id, response = _open(conn, booking, q, minutes, None, return_url, language)
    if response.get("status") in pawapay.ACCEPTED and response.get("redirectUrl"):
        conn.run("UPDATE mobile_checkouts SET status = 'open', redirect_url = :u, updated_at = :t WHERE id = :id",
                 {"u": response["redirectUrl"], "t": utcnow(), "id": checkout_id})
        return response["redirectUrl"]
    raise PawaPayError("PawaPay couldn’t open the payment page. Please try again, or pay by card.")


def _open(conn: Connection, booking: dict, q: dict, minutes: int, phone: str | None, return_url,
          language: str) -> tuple[str, dict]:
    checkout_id = str(uuid.uuid4())
    # Stored before PawaPay is asked, as PawaPay recommends: every payment it takes can be matched to its booking.
    conn.run("INSERT INTO mobile_checkouts (id, booking_id, country, currency, amount, status, created_at) "
             "VALUES (:id, :b, :c, :cur, :a, 'new', :t)",
             {"id": checkout_id, "b": booking["id"], "c": q["country"], "cur": q["currency"], "a": q["amount"],
              "t": utcnow()})
    response = pawapay.create_checkout(
        checkout_id=checkout_id, return_url=return_url(checkout_id), country=q["country"], currency=q["currency"],
        amount=q["amount"], reference=booking["reference"], booking_id=booking["id"], language=language,
        minutes=minutes, phone=phone)
    if response.get("status") not in pawapay.ACCEPTED:
        conn.run("UPDATE mobile_checkouts SET status = 'rejected', failure = :f, updated_at = :t WHERE id = :id",
                 {"f": pawapay.failure(response), "t": utcnow(), "id": checkout_id})
    return checkout_id, response


def sync(conn: Connection, checkout_id: str) -> str | None:
    """Asks PawaPay where a payment page stands and acts on it: a completed payment confirms the booking, once.
    Returns Fichua's status for it, or None if Fichua never opened it."""
    row = conn.one("SELECT * FROM mobile_checkouts WHERE id = :id", {"id": checkout_id})
    if not row:
        return None
    if row["status"] not in OPEN:
        return row["status"]
    data = pawapay.get_checkout(checkout_id)
    if data is None:  # PawaPay never opened it (no answer when Fichua asked); after a day, stop asking
        created = row.get("created_at")
        if created and (utcnow() - datetime.fromisoformat(str(created)[:19])).total_seconds() > 86400:
            conn.run("UPDATE mobile_checkouts SET status = 'expired', updated_at = :t WHERE id = :id",
                     {"t": utcnow(), "id": checkout_id})
            return "expired"
        return row["status"]
    state = STATUS.get(str(data.get("status")), "open")
    if state == "paid":
        return _paid(conn, row, data)
    latest_try = data.get("deposit") or {}
    conn.run("UPDATE mobile_checkouts SET status = :s, failure = :f, updated_at = :t, "
             "redirect_url = COALESCE(redirect_url, :u) WHERE id = :id",
             {"s": state, "f": pawapay.failure(latest_try) if latest_try.get("failureReason") else None,
              "t": utcnow(), "u": data.get("redirectUrl"), "id": checkout_id})
    return state


def _paid(conn: Connection, row: dict, data: dict) -> str:
    from . import bookings  # imported here: bookings uses this module for refunds

    tries = [data.get("deposit") or {}] + list(data.get("depositsHistory") or [])
    deposit = next((d for d in tries if isinstance(d, dict) and d.get("status") == "COMPLETED"), {})
    deposit_id = deposit.get("depositId") or ""
    try:
        paid = float(deposit.get("amount") or 0)
    except (TypeError, ValueError):
        paid = 0.0
    if not deposit_id or deposit.get("currency") != row["currency"] or abs(paid - float(row["amount"])) > 0.5:
        conn.run("UPDATE mobile_checkouts SET status = 'check', deposit_id = :d, failure = :f, updated_at = :t "
                 "WHERE id = :id", {"d": deposit_id or None, "t": utcnow(), "id": row["id"],
                                    "f": f"PawaPay says {deposit.get('amount')} {deposit.get('currency')} was paid, "
                                         f"Fichua asked {float(row['amount']):g} {row['currency']}: check it in PawaPay"})
        return "check"
    booking = conn.one("SELECT id, reference, payment_status FROM bookings WHERE id = :b" + conn.lock_clause(),
                       {"b": row["booking_id"]})
    conn.run("UPDATE mobile_checkouts SET status = 'paid', deposit_id = :d, failure = NULL, updated_at = :t "
             "WHERE id = :id", {"d": deposit_id, "t": utcnow(), "id": row["id"]})
    if booking["payment_status"] == "paid":
        paid_ref = conn.scalar("SELECT provider_ref FROM payments WHERE booking_id = :b AND status = 'paid'",
                               {"b": booking["id"]})
        if paid_ref != deposit_id:
            _give_back(conn, row, deposit_id, booking["reference"])
        return "paid"
    bookings.confirm_payment(conn, booking["id"], provider="pawapay", provider_ref=deposit_id,
                             local_amount=float(row["amount"]), local_currency=row["currency"])
    return "paid"


def _give_back(conn: Connection, row: dict, deposit_id: str, reference: str) -> None:
    """A second payment for a booking already paid (two tries that both went through): it goes straight back."""
    refund_id = pawapay.stable_id("duplicate", deposit_id)
    note = f"Paid twice: refunded in full (PawaPay refund {refund_id})"
    try:
        response = pawapay.create_refund(refund_id=refund_id, deposit_id=deposit_id, amount=row["amount"],
                                         currency=row["currency"], reference=reference)
        if response.get("status") not in pawapay.ACCEPTED:
            note = f"Paid twice, and PawaPay refused the refund ({pawapay.failure(response)}): refund it in PawaPay"
    except PawaPayError as exc:
        note = f"Paid twice, and the refund couldn't start ({exc}): refund it in PawaPay"
    conn.run("UPDATE mobile_checkouts SET status = 'duplicate', failure = :f, updated_at = :t WHERE id = :id",
             {"f": note, "t": utcnow(), "id": row["id"]})


def refund(conn: Connection, payment: dict, reference: str) -> None:
    """Sends a mobile money payment back in full, in its currency, to the wallet that paid. PawaPay confirms it later
    (its callback, or the daily check). Raises PawaPayError if PawaPay won't take it."""
    amount, code = payment.get("local_amount"), payment.get("local_currency")
    if not amount or not code or not payment.get("provider_ref"):
        raise PawaPayError("We couldn’t find what was paid by mobile money. Please contact us.")
    attempt = int(payment.get("refund_attempts") or 0) + 1
    refund_id = pawapay.stable_id("refund", payment["id"], attempt)
    conn.run("UPDATE payments SET refund_ref = :r, refund_status = 'sending', refund_note = NULL, "
             "refund_attempts = :n WHERE id = :id", {"r": refund_id, "n": attempt, "id": payment["id"]})
    response = pawapay.create_refund(refund_id=refund_id, deposit_id=payment["provider_ref"], amount=amount,
                                     currency=code, reference=reference)
    if response.get("status") not in pawapay.ACCEPTED:
        raise PawaPayError(f"PawaPay couldn’t start the refund ({pawapay.failure(response)}). Please contact us.")


def _refund_failed(conn: Connection, payment_id: str, why: str) -> None:
    conn.run("UPDATE payments SET refund_status = 'failed', refund_note = :n WHERE id = :id",
             {"n": f"Refund failed ({why}): try again from Finance, or refund it in PawaPay"[:500], "id": payment_id})


def sync_refund(conn: Connection, refund_id: str) -> str | None:
    """Asks PawaPay where a refund stands: sending, done or failed."""
    row = conn.one("SELECT p.*, b.reference FROM payments p JOIN bookings b ON b.id = p.booking_id "
                   "WHERE p.refund_ref = :r", {"r": refund_id})
    if not row:
        return None
    if row["refund_status"] != "sending":
        return row["refund_status"]
    data = pawapay.get_refund(refund_id)
    if data is None:  # PawaPay never got it (no answer when it was sent): the same id again, which it won't double
        response = pawapay.create_refund(refund_id=refund_id, deposit_id=row["provider_ref"],
                                         amount=row["local_amount"], currency=row["local_currency"],
                                         reference=row["reference"])
        if response.get("status") in pawapay.ACCEPTED:
            return "sending"
        _refund_failed(conn, row["id"], pawapay.failure(response))
        return "failed"
    if data.get("status") == "COMPLETED":
        conn.run("UPDATE payments SET refund_status = 'done', refund_note = NULL WHERE id = :id", {"id": row["id"]})
        return "done"
    if data.get("status") == "FAILED":
        _refund_failed(conn, row["id"], pawapay.failure(data))
        return "failed"
    return "sending"


def retry_refund(conn: Connection, payment_id: str) -> str | None:
    """The team tries a failed refund again (a new try, with a new id). Returns the problem, if any."""
    row = conn.one("SELECT p.*, b.reference FROM payments p JOIN bookings b ON b.id = p.booking_id "
                   "WHERE p.id = :id AND p.provider = 'pawapay' AND p.refund_status = 'failed'", {"id": payment_id})
    if not row:
        return "There is no failed refund to try again."
    try:
        refund(conn, row, row["reference"])
    except PawaPayError as exc:
        _refund_failed(conn, row["id"], str(exc))
        return str(exc)
    return None


def problems(conn: Connection) -> list[dict]:
    """Mobile money the team has to look at: refunds that failed, and payments that need a check."""
    refunds = conn.all(
        "SELECT p.id, p.local_amount, p.local_currency, p.refund_note AS note, b.reference, h.name AS hotel_name, "
        "'refund' AS kind FROM payments p JOIN bookings b ON b.id = p.booking_id JOIN hotels h ON h.id = b.hotel_id "
        "WHERE p.provider = 'pawapay' AND p.refund_status = 'failed' ORDER BY b.reference")
    payments = conn.all(
        "SELECT m.id, m.amount AS local_amount, m.currency AS local_currency, m.failure AS note, b.reference, "
        "h.name AS hotel_name, m.status AS kind FROM mobile_checkouts m JOIN bookings b ON b.id = m.booking_id "
        "JOIN hotels h ON h.id = b.hotel_id WHERE m.status IN ('check', 'duplicate') ORDER BY m.created_at DESC")
    return refunds + payments


def sweep(conn: Connection) -> dict:
    """Catches up on what PawaPay's callbacks would have said, for when one went missing: payment pages still open,
    refunds and payouts still on their way. Daily (Vercel Cron), and from the team's Finance page."""
    done = {"checkouts": 0, "refunds": 0, "payouts": 0}
    if not pawapay.configured():
        return done
    for row in conn.all("SELECT id FROM mobile_checkouts WHERE status IN ('new', 'open') ORDER BY created_at LIMIT 50"):
        try:
            sync(conn, row["id"])
            done["checkouts"] += 1
        except PawaPayError:
            pass
    for row in conn.all("SELECT refund_ref FROM payments WHERE refund_status = 'sending' AND refund_ref IS NOT NULL "
                        "LIMIT 50"):
        try:
            sync_refund(conn, row["refund_ref"])
            done["refunds"] += 1
        except PawaPayError:
            pass
    done["payouts"] = payouts.sync_sending(conn)
    return done


def handle_callback(conn: Connection, payload: dict) -> str:
    """A PawaPay callback: only the payment's id in it is used, then Fichua asks PawaPay itself."""
    for key, kind in (("checkoutId", "checkout"), ("refundId", "refund"), ("payoutId", "payout"),
                      ("depositId", "deposit")):
        value = payload.get(key)
        if not pawapay.is_id(value):
            continue
        if kind == "checkout":
            sync(conn, value)
        elif kind == "refund":
            sync_refund(conn, value)
        elif kind == "payout":
            payouts.sync(conn, value)
        elif not conn.scalar("SELECT 1 FROM mobile_checkouts WHERE deposit_id = :d", {"d": value}):
            # A payment made on one of Fichua's pages that Fichua hasn't seen yet: look at the pages still open.
            for row in conn.all("SELECT id FROM mobile_checkouts WHERE status IN ('new', 'open') "
                                "ORDER BY created_at DESC LIMIT 20"):
                sync(conn, row["id"])
        return kind
    return "ignored"
