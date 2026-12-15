"""Mobile money bookings through PawaPay (8 Dec 2026): the traveller pays the place's own currency on PawaPay's page,
from MTN MoMo, Airtel Money, Moov Money, Orange Money or Wave, and a refund goes back to the wallet that paid. The
hosts' payouts are in services/payouts.py; the calls to PawaPay in services/pawapay.py.

Fichua only believes what PawaPay says when Fichua asks it, with its own token: a callback just names the payment to
look up, so posting a made-up one confirms nothing. Since 15 Dec 2026 a callback PawaPay signed is checked too
(pawapay.signature_ok), and once the account signs its callbacks an unsigned one is turned away; the account's own
limits (PawaPay's active configuration) decide which networks are offered for an amount; and a payment that comes
through after the room's hold ran out confirms the booking only if the room is still free: otherwise it goes back.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime

from ..db import Connection, utcnow
from . import app_settings, currency, pawapay, payouts
from .pawapay import PawaPayError

# Fichua's status for a checkout, from PawaPay's. `new`: stored, PawaPay not answered yet. `check`: paid, but not the
# amount asked (the team looks). `duplicate`: a second payment for a booking already paid, sent straight back.
# `late`: paid after the room's hold ran out and the room was taken, sent straight back.
STATUS = {"WAITING_PAYMENT": "open", "PROCESSING": "open", "COMPLETED": "paid", "FAILED": "failed",
          "EXPIRED": "expired", "CANCELLED": "cancelled"}
OPEN = ("new", "open")
ENDED = ("failed", "expired", "cancelled", "rejected")
BUFFER_MINUTES = 5  # PawaPay's page closes this long before the room's hold ends, so a late payment still finds it
CONF_KEY = "_pawapay_conf"  # app memory (settings): the account's configuration as PawaPay last gave it
CONF_HOURS = 6              # how old that may be when a payment starts before PawaPay is asked again

# Why a payment didn't go through, in the traveller's words (PawaPay's deposit failure codes, checked 15 Dec 2026).
REASONS = {
    "PAYMENT_NOT_APPROVED": "The payment wasn’t approved on the phone.",
    "INSUFFICIENT_BALANCE": "There wasn’t enough money in the account.",
    "PAYER_NOT_FOUND": "That number has no mobile money account with this network.",
    "PAYER_LIMIT_REACHED": "The account has reached its limit.",
    "WALLET_LIMIT_REACHED": "The account has reached its limit.",
    "PAYMENT_IN_PROGRESS": "Another payment is still waiting on that phone. Finish or cancel it, then try again.",
    "CUSTOMER_NOT_ELIGIBLE": "This account can’t make the payment. Your network can tell you why.",
}

# What travellers read when mobile money can't start or a refund can't go (pages translate these sentences). Any
# other problem PawaPay raises is told in the plain words of `say`'s default, never as PawaPay's technical message.
CANT_PAY = "This booking can’t be paid any more."
NOT_HERE = "Mobile money isn’t available for this place yet."
TOO_MUCH = "This amount is more than mobile money can take in one payment. Pay by card instead."
CLOSED = "Mobile money isn’t taking payments right now. Try again later, or pay by card."
TOO_LATE = "This checkout expired and the room was released. Please book again."  # translated since Nov
NO_PAGE = "PawaPay couldn’t open the payment page. Try again, or pay by card."
NO_PAGE_NOW = "We couldn’t open the mobile money page. Please try again in a moment."  # translated on 8 Dec
NO_REFUND = "We couldn’t start your refund, so your booking isn’t cancelled yet. Contact us and we’ll sort it out."
SAY = {"error": NO_PAGE_NOW, "unreachable": pawapay.UNREACHABLE, "not_here": NOT_HERE, "too_much": TOO_MUCH,
       "closed": CLOSED, "too_late": TOO_LATE, "no_page": NO_PAGE, "cant_pay": CANT_PAY}


def say(exc: Exception, default: str = NO_PAGE_NOW) -> str:
    """A PawaPay problem in the traveller's words."""
    text = str(exc)
    return text if text in SAY.values() or text == NO_REFUND else default


def say_code(exc: Exception) -> str:
    """The same, as a short code for an address (?mm=too_much): pages look the sentence up, never echo it."""
    return next((code for code, text in SAY.items() if text == str(exc)), "error")


def _age_hours(at) -> float:
    try:
        return (utcnow() - datetime.fromisoformat(str(at)[:19])).total_seconds() / 3600
    except ValueError:
        return float("inf")


def account(conn: Connection, *, max_age_hours: float | None = None) -> dict | None:
    """The account's configuration as PawaPay last gave it (pawapay.active_conf): when it was read (`at`), with which
    token (`mode`), whether PawaPay signs the callbacks (`signed`) and each network's deposit `limits`. None until it
    has been read. With `max_age_hours`, PawaPay is asked again when the copy is older (0: now); if PawaPay can't be
    reached, the last copy stays."""
    try:
        saved = json.loads(app_settings.get(conn, CONF_KEY) or "null")
    except ValueError:
        saved = None
    if not isinstance(saved, dict) or saved.get("mode") != pawapay.mode():
        saved = None  # read with another token: the sandbox's limits never decide a live payment
    if max_age_hours is not None and pawapay.configured() and (
            not saved or _age_hours(saved.get("at")) >= max_age_hours):
        try:
            conf = pawapay.active_conf()
        except PawaPayError:
            return saved
        saved = {"at": utcnow().isoformat(), "mode": pawapay.mode(),
                 "signed": bool((conf.get("signatureConfiguration") or {}).get("signedCallbacks")),
                 "limits": pawapay.deposit_limits(conf)}
        app_settings.put(conn, CONF_KEY, json.dumps(saved))
    return saved


def _takes(limit: dict | None, amount: float) -> bool:
    return bool(limit) and limit.get("status") != "CLOSED" and (limit.get("min") is None or amount >= limit["min"]) \
        and (limit.get("max") is None or amount <= limit["max"])


def _networks(m: dict, amount: float, conf: dict | None) -> dict[str, str]:
    """The market's networks that can take this amount: all of them until the account's configuration has been read,
    then those open for deposits on the account with the amount within their limits."""
    if conf is None:
        return dict(m["networks"])
    limits = conf.get("limits") or {}
    return {code: name for code, name in m["networks"].items() if _takes(limits.get(code), amount)}


def _local_amount(conn: Connection, amount_usd, m: dict) -> int | None:
    rate = app_settings.get_float(conn, f"rate_{m['currency']}")
    return max(100, currency.round_local(float(amount_usd) * rate)) if rate > 0 else None


def quote(conn: Connection, amount_usd, country: str | None) -> dict | None:
    """What a traveller pays by mobile money for a price in dollars: the team's exchange rate, to the nearest 100,
    the same figure as every local price on the site (currency.local_amount), and the networks that can take it. None
    where mobile money can't be used for it. `text` is for messages; pages show `amount` in their own number style
    (web.local_money)."""
    m, info = pawapay.market(country), currency.country_info(country)
    if not (pawapay.configured() and m and info):
        return None
    amount = _local_amount(conn, amount_usd, m)
    networks = _networks(m, amount, account(conn)) if amount else {}
    if not networks:
        return None
    return {"amount": amount, "currency": m["currency"], "country": m["country"],
            "text": currency.local_figure(amount, info["label"]), "networks": list(networks.values())}


def _why_not(conn: Connection, amount_usd, country: str | None) -> str:
    """Why `quote` offers no mobile money for this price, in the traveller's words."""
    m, conf = pawapay.market(country), account(conn)
    amount = _local_amount(conn, amount_usd, m) if m and currency.country_info(country) else None
    if not (pawapay.configured() and amount and conf):
        return NOT_HERE
    limits = conf.get("limits") or {}
    open_ = [limits[code] for code in m["networks"] if limits.get(code) and limits[code].get("status") != "CLOSED"]
    if not open_:
        return CLOSED
    if all(lim.get("max") is not None and amount > lim["max"] for lim in open_):
        return TOO_MUCH
    return NOT_HERE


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
    """The last try, for the booking page: where it stands and, if it failed, why in the traveller's words.
    `failed_try`: PawaPay's page is still open after a try that didn't go through (the traveller can try again there).
    `late`: the money came after the room was taken, and is on its way back."""
    if not row:
        return None
    code = (row.get("failure") or "").split(":", 1)[0].strip()
    return {"status": row["status"], "open": row["status"] in OPEN, "ended": row["status"] in ENDED,
            "late": row["status"] == "late", "failed_try": row["status"] == "open" and bool(code),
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
        raise PawaPayError(CANT_PAY)
    country = conn.scalar("SELECT country FROM hotels WHERE id = :h", {"h": booking["hotel_id"]})
    account(conn, max_age_hours=CONF_HOURS)  # the account's limits, read again from PawaPay when they are old
    q = quote(conn, booking["total_price"], country)
    if not q:
        raise PawaPayError(_why_not(conn, booking["total_price"], country))
    minutes = _minutes_left(booking)
    if minutes < 3:
        raise PawaPayError(TOO_LATE)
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
    raise PawaPayError(NO_PAGE)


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
    booking = conn.one("SELECT * FROM bookings WHERE id = :b" + conn.lock_clause(), {"b": row["booking_id"]})
    conn.run("UPDATE mobile_checkouts SET status = 'paid', deposit_id = :d, failure = NULL, updated_at = :t "
             "WHERE id = :id", {"d": deposit_id, "t": utcnow(), "id": row["id"]})
    if booking["payment_status"] == "paid":
        paid_ref = conn.scalar("SELECT provider_ref FROM payments WHERE booking_id = :b AND status = 'paid'",
                               {"b": booking["id"]})
        if paid_ref != deposit_id:
            _give_back(conn, row, deposit_id, booking["reference"], "duplicate")
        return "paid"
    if _too_late(conn, booking):
        _give_back(conn, row, deposit_id, booking["reference"], "late")
        return "late"
    bookings.confirm_payment(conn, booking["id"], provider="pawapay", provider_ref=deposit_id,
                             local_amount=float(row["amount"]), local_currency=row["currency"])
    return "paid"


def _too_late(conn: Connection, booking: dict) -> bool:
    """A payment that came through once the booking had stopped waiting for it: no longer on hold, or its hold ran out
    and its room has been taken since. (If the room is still free, the booking is confirmed after all.)"""
    from . import bookings

    if booking["status"] != "pending":
        return True
    hold = booking.get("hold_expires_at")
    if hold and str(hold)[:19] <= utcnow().isoformat():
        return not bookings.room_still_free(conn, booking)
    return False


# Money the booking can't keep, sent straight back: the team's note says why.
GIVE_BACK = {"duplicate": "Paid twice", "late": "Paid after the room’s hold ran out and the room was taken"}


def _give_back(conn: Connection, row: dict, deposit_id: str, reference: str, why: str) -> None:
    """Sends a payment back in full: a second one for a booking already paid (two tries that both went through), or
    one that came too late. PawaPay confirms the refund later (its callback, or the daily check)."""
    refund_id = pawapay.stable_id(why, deposit_id)
    state, note = "sending", f"{GIVE_BACK[why]}: sending it back in full (PawaPay refund {refund_id})"
    try:
        response = pawapay.create_refund(refund_id=refund_id, deposit_id=deposit_id, amount=row["amount"],
                                         currency=row["currency"], reference=reference)
        if response.get("status") not in pawapay.ACCEPTED:
            state = "failed"
            note = f"{GIVE_BACK[why]}, and PawaPay refused the refund ({pawapay.failure(response)}): refund it in PawaPay"
    except PawaPayError:  # no answer: PawaPay may have it; the check asks, and sends the same id again if not
        note = f"{GIVE_BACK[why]}: sending it back in full (PawaPay refund {refund_id}, no answer yet)"
    conn.run("UPDATE mobile_checkouts SET status = :s, failure = :f, refund_ref = :r, refund_status = :rs, "
             "updated_at = :t WHERE id = :id",
             {"s": why, "f": note, "r": refund_id, "rs": state, "t": utcnow(), "id": row["id"]})


def refund(conn: Connection, payment: dict, reference: str) -> None:
    """Sends a mobile money payment back in full, in its currency, to the wallet that paid. PawaPay confirms it later
    (its callback, or the daily check). Raises PawaPayError if PawaPay won't take it."""
    amount, code = payment.get("local_amount"), payment.get("local_currency")
    if not amount or not code or not payment.get("provider_ref"):
        raise PawaPayError(NO_REFUND)
    attempt = int(payment.get("refund_attempts") or 0) + 1
    refund_id = pawapay.stable_id("refund", payment["id"], attempt)
    conn.run("UPDATE payments SET refund_ref = :r, refund_status = 'sending', refund_note = NULL, "
             "refund_attempts = :n WHERE id = :id", {"r": refund_id, "n": attempt, "id": payment["id"]})
    response = pawapay.create_refund(refund_id=refund_id, deposit_id=payment["provider_ref"], amount=amount,
                                     currency=code, reference=reference)
    if response.get("status") not in pawapay.ACCEPTED:
        print(f"PawaPay refused refund {refund_id} for {reference}: {pawapay.failure(response)}")  # the team's logs
        raise PawaPayError(NO_REFUND)


def _refund_failed(conn: Connection, payment_id: str, why: str) -> None:
    conn.run("UPDATE payments SET refund_status = 'failed', refund_note = :n WHERE id = :id",
             {"n": f"Refund failed ({why}): try again from Finance, or refund it in PawaPay"[:500], "id": payment_id})


def sync_refund(conn: Connection, refund_id: str) -> str | None:
    """Asks PawaPay where a refund stands: sending, done or failed."""
    row = conn.one("SELECT p.*, b.reference FROM payments p JOIN bookings b ON b.id = p.booking_id "
                   "WHERE p.refund_ref = :r", {"r": refund_id})
    if not row:
        return _sync_give_back(conn, refund_id)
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


def _sync_give_back(conn: Connection, refund_id: str) -> str | None:
    """Where a payment sent straight back stands (paid twice, or too late): the team's note says it."""
    row = conn.one("SELECT m.*, b.reference FROM mobile_checkouts m JOIN bookings b ON b.id = m.booking_id "
                   "WHERE m.refund_ref = :r", {"r": refund_id})
    if not row:
        return None
    if row["refund_status"] != "sending":
        return row["refund_status"]
    why = GIVE_BACK.get(row["status"], "Sent back")
    data = pawapay.get_refund(refund_id)
    if data is None:  # PawaPay never got it: the same id again, which it won't pay twice
        response = pawapay.create_refund(refund_id=refund_id, deposit_id=row["deposit_id"], amount=row["amount"],
                                         currency=row["currency"], reference=row["reference"])
        if response.get("status") in pawapay.ACCEPTED:
            return "sending"
        state, note = "failed", f"{why}, and PawaPay refused the refund ({pawapay.failure(response)}): refund it in PawaPay"
    elif data.get("status") == "COMPLETED":
        state, note = "done", f"{why}: sent back in full (PawaPay refund {refund_id})"
    elif data.get("status") == "FAILED":
        state, note = "failed", f"{why}, and the refund failed ({pawapay.failure(data)}): refund it in PawaPay"
    else:
        return "sending"
    conn.run("UPDATE mobile_checkouts SET refund_status = :s, failure = :n, updated_at = :t WHERE id = :id",
             {"s": state, "n": note[:500], "t": utcnow(), "id": row["id"]})
    return state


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
    """Mobile money the team has to look at: refunds that failed, payments that need a check, and payments sent
    straight back (paid twice, or too late) until PawaPay says the money is back."""
    refunds = conn.all(
        "SELECT p.id, p.local_amount, p.local_currency, p.refund_note AS note, b.reference, h.name AS hotel_name, "
        "'refund' AS kind FROM payments p JOIN bookings b ON b.id = p.booking_id JOIN hotels h ON h.id = b.hotel_id "
        "WHERE p.provider = 'pawapay' AND p.refund_status = 'failed' ORDER BY b.reference")
    payments = conn.all(
        "SELECT m.id, m.amount AS local_amount, m.currency AS local_currency, m.failure AS note, b.reference, "
        "h.name AS hotel_name, m.status AS kind FROM mobile_checkouts m JOIN bookings b ON b.id = m.booking_id "
        "JOIN hotels h ON h.id = b.hotel_id WHERE m.status = 'check' OR (m.status IN ('duplicate', 'late') "
        "AND COALESCE(m.refund_status, '') <> 'done') ORDER BY m.created_at DESC")
    return refunds + payments


def sweep(conn: Connection) -> dict:
    """Catches up on what PawaPay's callbacks would have said, for when one went missing: payment pages still open,
    refunds and payouts still on their way. Also reads the account's configuration again (its limits, whether its
    callbacks are signed). Daily (Vercel Cron), and from the team's Finance page."""
    done = {"checkouts": 0, "refunds": 0, "payouts": 0}
    if not pawapay.configured():
        return done
    account(conn, max_age_hours=0)
    for row in conn.all("SELECT id FROM mobile_checkouts WHERE status IN ('new', 'open') ORDER BY created_at LIMIT 50"):
        try:
            sync(conn, row["id"])
            done["checkouts"] += 1
        except PawaPayError:
            pass
    for row in conn.all("SELECT refund_ref FROM payments WHERE refund_status = 'sending' AND refund_ref IS NOT NULL "
                        "UNION ALL SELECT refund_ref FROM mobile_checkouts WHERE refund_status = 'sending' "
                        "AND refund_ref IS NOT NULL LIMIT 50"):
        try:
            sync_refund(conn, row["refund_ref"])
            done["refunds"] += 1
        except PawaPayError:
            pass
    done["payouts"] = payouts.sync_sending(conn)
    return done


def callback_trusted(conn: Connection, signed: bool | None) -> bool:
    """Whether to look into a callback: one PawaPay signed (pawapay.signature_ok says True), or an unsigned one while
    the account doesn't sign its callbacks: it only names a payment for Fichua to ask PawaPay about."""
    if signed is not None:
        return signed
    return not (account(conn) or {}).get("signed")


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
