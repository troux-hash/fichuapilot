"""Hotel payouts: scheduled when a guest pays, released on the timing set in admin.

Methods:
  pawapay — mobile money (8 Dec 2026): the host's share goes to the number Fichua's team recorded for the place,
           in its own currency. 'sending' until PawaPay says it arrived ('sent') or failed (back to 'due').
  test   — Fichua's test checkout: the payout is marked sent instantly (no real money).
  manual — no mobile money number for the place (or PawaPay off): the payout becomes 'due' and the admin pays the
           hotel by hand and marks it sent.
"""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta

from ..db import Connection, utcnow
from . import app_settings, currency, pawapay, payments
from .pawapay import PawaPayError


def due_time(conn: Connection, check_in: str) -> datetime:
    timing = app_settings.get(conn, "payout_timing")
    now = utcnow()
    if timing == "after_checkin":
        hours = app_settings.get_float(conn, "payout_delay_hours")
        start = datetime.fromisoformat(check_in[:10]).replace(hour=12)
        return max(now, start + timedelta(hours=hours))
    if timing == "weekly":
        days = (7 - now.weekday()) % 7 or 7  # next Monday
        return (now + timedelta(days=days)).replace(hour=8, minute=0, second=0)
    return now


def schedule(conn: Connection, booking: dict) -> str:
    payout_id = str(uuid.uuid4())
    conn.run("INSERT INTO payouts (id, booking_id, hotel_id, amount, currency, status, due_at) "
             "VALUES (:id, :b, :h, :a, 'USD', 'scheduled', :due)",
             {"id": payout_id, "b": booking["id"], "h": booking["hotel_id"], "a": booking["payout_amount"],
              "due": due_time(conn, booking["check_in"])})
    return payout_id


def _load(conn: Connection, payout_id: str) -> dict | None:
    return conn.one(
        "SELECT p.*, h.country, h.payout_network, h.payout_phone, b.reference, b.total_price, "
        "pay.local_amount AS paid_local, pay.local_currency AS paid_currency "
        "FROM payouts p JOIN hotels h ON h.id = p.hotel_id JOIN bookings b ON b.id = p.booking_id "
        "LEFT JOIN payments pay ON pay.booking_id = p.booking_id AND pay.status = 'paid' WHERE p.id = :id",
        {"id": payout_id})


def mobile_ready(p: dict) -> bool:
    """The place has a mobile money number on a network of its country, and PawaPay may pay it: in the sandbox
    always, for real money only once every payment method takes real money (no real payout for a test payment)."""
    m = pawapay.market(p.get("country"))
    return bool(pawapay.configured() and m and p.get("payout_network") in m["networks"] and p.get("payout_phone")
                and (not pawapay.is_live() or payments.is_live()))


def local_share(conn: Connection, p: dict) -> tuple[float, str] | None:
    """The host's share in the place's currency: the same part of what the traveller paid by mobile money, or the
    dollars at the team's rate for a card payment. Whole units (RWF and CFA have no cents)."""
    m = pawapay.market(p.get("country"))
    if not m:
        return None
    if p.get("paid_local") and p.get("paid_currency") == m["currency"] and float(p.get("total_price") or 0) > 0:
        share = float(p["paid_local"]) * float(p["amount"]) / float(p["total_price"])
    else:
        rate = app_settings.get_float(conn, f"rate_{m['currency']}")
        if rate <= 0:
            return None
        share = float(p["amount"]) * rate
    return float(int(share)), m["currency"]  # rounded down: never more than the share


def _figure(amount, code: str) -> str:
    return currency.local_figure(int(float(amount)), "FCFA" if code == "XOF" else code)


def send(conn: Connection, payout_id: str) -> bool:
    """Pays the host's share to the place's mobile money number through PawaPay. True if PawaPay took it; otherwise
    the payout waits for the team ('due'), with the reason in its note."""
    p = _load(conn, payout_id)
    if not p or p["status"] not in ("scheduled", "due") or not mobile_ready(p):
        return False
    share = local_share(conn, p)
    if not share or share[0] <= 0:
        conn.run("UPDATE payouts SET status = 'due', method = 'manual', note = :n WHERE id = :id",
                 {"n": "No exchange rate for this country: pay the hotel by hand, then mark as sent", "id": payout_id})
        return False
    amount, code = share
    attempt = int(p.get("attempts") or 0) + 1
    # Made from the booking, not this row: if this whole write is undone after PawaPay took the payout, the same
    # booking asks again with the same id, and PawaPay ignores the repeat instead of paying the host twice.
    ref = pawapay.stable_id("payout", p["booking_id"], attempt)
    paid_to = f"{p['payout_network']} {p['payout_phone']}"
    conn.run("UPDATE payouts SET status = 'sending', method = 'pawapay', provider_ref = :r, attempts = :n, "
             "local_amount = :a, local_currency = :c, paid_to = :to, note = :note WHERE id = :id",
             {"r": ref, "n": attempt, "a": amount, "c": code, "to": paid_to, "id": payout_id,
              "note": f"Sending {_figure(amount, code)} to {pawapay.network_name(p['payout_network'])} "
                      f"{p['payout_phone']}"})
    try:
        response = pawapay.create_payout(payout_id=ref, phone=p["payout_phone"], network=p["payout_network"],
                                         amount=amount, currency=code, reference=p["reference"])
    except PawaPayError as exc:
        # PawaPay may or may not have it: the next check asks, and sends it again with the same id if it doesn't.
        conn.run("UPDATE payouts SET note = :n WHERE id = :id",
                 {"n": f"Sent to PawaPay, no answer yet ({exc})", "id": payout_id})
        return True
    if response.get("status") in pawapay.ACCEPTED:
        return True
    conn.run("UPDATE payouts SET status = 'due', method = 'manual', provider_ref = NULL, note = :n WHERE id = :id",
             {"n": f"PawaPay refused the payout ({pawapay.failure(response)}): try again, or pay by hand"[:500],
              "id": payout_id})
    return False


def release(conn: Connection, payout_id: str) -> None:
    p = _load(conn, payout_id)
    if not p:
        return
    if mobile_ready(p):
        send(conn, payout_id)
    elif payments.provider() == "test":
        conn.run("UPDATE payouts SET status = 'sent', sent_at = :t, method = 'test', "
                 "note = 'Test mode: no real money moved' WHERE id = :id", {"t": utcnow(), "id": payout_id})
    else:
        why = ("No mobile money number for this place: pay the hotel by hand, then mark as sent"
               if pawapay.configured() else "Pay the hotel, then mark as sent")
        conn.run("UPDATE payouts SET status = 'due', method = 'manual', note = :n WHERE id = :id",
                 {"n": why, "id": payout_id})


def sync(conn: Connection, provider_ref: str) -> str | None:
    """Asks PawaPay where a mobile money payout stands, and records it."""
    p = conn.one("SELECT p.*, b.reference FROM payouts p JOIN bookings b ON b.id = p.booking_id "
                 "WHERE p.provider_ref = :r", {"r": provider_ref})
    if not p:
        return None
    in_flight = p["status"] == "sending" or (p["status"] == "recover" and p["method"] == "pawapay"
                                             and not p["sent_at"])
    if not in_flight:
        return p["status"]
    data = pawapay.get_payout(provider_ref)
    if data is None:  # PawaPay never got it (no answer when it was sent): the same id again, which it won't double
        network, _, phone = (p.get("paid_to") or "").partition(" ")
        response = pawapay.create_payout(payout_id=provider_ref, phone=phone, network=network,
                                         amount=p["local_amount"], currency=p["local_currency"],
                                         reference=p["reference"])
        if response.get("status") in pawapay.ACCEPTED:
            return p["status"]
        data = {"status": "FAILED", "failureReason": response.get("failureReason")}
    status = data.get("status")
    figure = _figure(p["local_amount"] or 0, p["local_currency"] or "")
    if status == "COMPLETED":
        if p["status"] == "sending":
            conn.run("UPDATE payouts SET status = 'sent', sent_at = :t, note = :n WHERE id = :id",
                     {"t": utcnow(), "id": p["id"], "n": f"Paid by mobile money: {figure} to {p.get('paid_to')}"})
            return "sent"
        conn.run("UPDATE payouts SET sent_at = :t, note = 'Guest refunded after payout: recover from hotel' "
                 "WHERE id = :id", {"t": utcnow(), "id": p["id"]})
        return "recover"
    if status == "FAILED":
        if p["status"] == "sending":
            conn.run("UPDATE payouts SET status = 'due', method = 'manual', provider_ref = NULL, note = :n "
                     "WHERE id = :id", {"id": p["id"], "n": f"Mobile money payout failed ({pawapay.failure(data)}): "
                                                            "try again, or pay by hand"[:500]})
            return "due"
        conn.run("UPDATE payouts SET status = 'cancelled', note = 'Payout failed and the booking was cancelled: "
                 "nothing to recover' WHERE id = :id", {"id": p["id"]})
        return "cancelled"
    return p["status"]


def sync_sending(conn: Connection) -> int:
    """Checks every mobile money payout still on its way (the daily job, and the team's Finance page)."""
    rows = conn.all("SELECT provider_ref FROM payouts WHERE provider_ref IS NOT NULL AND method = 'pawapay' "
                    "AND (status = 'sending' OR (status = 'recover' AND sent_at IS NULL)) LIMIT 50")
    checked = 0
    for row in rows:
        try:
            sync(conn, row["provider_ref"])
            checked += 1
        except PawaPayError:
            pass
    return checked


def process_due(conn: Connection) -> int:
    due = conn.all("SELECT id FROM payouts WHERE status = 'scheduled' AND due_at <= :now", {"now": utcnow()})
    for p in due:
        release(conn, p["id"])
    return len(due)


def mark_sent(conn: Connection, payout_id: str, note: str = "") -> None:
    conn.run("UPDATE payouts SET status = 'sent', sent_at = :t, method = COALESCE(method, 'manual'), "
             "note = :n WHERE id = :id AND status IN ('due', 'scheduled')",
             {"t": utcnow(), "n": note or "Paid by Fichua admin", "id": payout_id})


def on_cancel(conn: Connection, booking_id: str) -> None:
    """Cancel a payout that hasn't gone out; flag one that has (or is on its way), so the admin can recover it."""
    conn.run("UPDATE payouts SET status = 'cancelled' WHERE booking_id = :b AND status IN ('scheduled', 'due')",
             {"b": booking_id})
    conn.run("UPDATE payouts SET status = 'recover', note = 'Guest refunded while the payout was on its way: "
             "recover from hotel if it arrives' WHERE booking_id = :b AND status = 'sending'", {"b": booking_id})
    conn.run("UPDATE payouts SET status = 'recover', note = 'Guest refunded after payout: recover from hotel' "
             "WHERE booking_id = :b AND status = 'sent' AND method <> 'test'", {"b": booking_id})
    conn.run("UPDATE payouts SET status = 'cancelled', note = 'Test payout reversed' "
             "WHERE booking_id = :b AND status = 'sent' AND method = 'test'", {"b": booking_id})
