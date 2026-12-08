"""Mobile money through PawaPay (API v2): MTN MoMo, Airtel Money, Moov Money, Orange Money and Wave in Rwanda, Benin
and Côte d'Ivoire. Only the calls to PawaPay live here; services/mobile_money.py holds the booking rules and
services/payouts.py the hosts' payouts.

On once PAWAPAY_API_TOKEN is set, against PawaPay's sandbox unless PAWAPAY_ENVIRONMENT=live. A token belongs to one
environment, so a live token sent to the sandbox is simply refused. Plain HTTPS with the standard library, like Stripe.
"""
from __future__ import annotations

import hashlib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import uuid

from ..config import settings
from .currency import normalize_country

API = {"sandbox": "https://api.sandbox.pawapay.io", "live": "https://api.pawapay.io"}
DASHBOARD = {"sandbox": "https://dashboard.sandbox.pawapay.io", "live": "https://dashboard.pawapay.io"}

# Where Fichua takes mobile money: PawaPay's three-letter country, the currency, and the networks (PawaPay's codes).
MARKETS: dict[str, dict] = {
    "Rwanda": {"country": "RWA", "currency": "RWF",
               "networks": {"MTN_MOMO_RWA": "MTN MoMo", "AIRTEL_RWA": "Airtel Money"}},
    "Benin": {"country": "BEN", "currency": "XOF",
              "networks": {"MTN_MOMO_BEN": "MTN MoMo", "MOOV_BEN": "Moov Money"}},
    "Côte d'Ivoire": {"country": "CIV", "currency": "XOF",
                      "networks": {"MTN_MOMO_CIV": "MTN MoMo", "ORANGE_CIV": "Orange Money", "MOOV_CIV": "Moov Money",
                                   "WAVE_CIV": "Wave"}},
}

ACCEPTED = ("ACCEPTED", "DUPLICATE_IGNORED")  # PawaPay took the request (a repeat of the same id is ignored)
_ID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")


class PawaPayError(Exception):
    """PawaPay couldn't be reached, or refused the request. The message can be shown to the person."""


def configured() -> bool:
    return bool(settings.pawapay_api_token)


def is_live() -> bool:
    """Real money moves: a token for PawaPay's production environment."""
    return configured() and settings.pawapay_environment == "live"


def mode() -> str:
    """'off', 'sandbox' or 'live', for the team's pages and /api/health."""
    return ("live" if is_live() else "sandbox") if configured() else "off"


def dashboard_url() -> str:
    return DASHBOARD["live" if is_live() else "sandbox"]


def market(country: str | None) -> dict | None:
    return MARKETS.get(normalize_country(country) or "")


def network_name(code: str | None) -> str:
    for m in MARKETS.values():
        if code in m["networks"]:
            return m["networks"][code]
    return code or ""


def is_id(value) -> bool:
    return isinstance(value, str) and bool(_ID.match(value))


def stable_id(*parts) -> str:
    """A UUIDv4-shaped id that comes out the same every time for the same parts. If Fichua's own write is undone after
    PawaPay took a refund or payout, asking again sends the same id, and PawaPay ignores the repeat instead of paying
    twice."""
    digest = hashlib.sha256(":".join(str(p) for p in parts).encode()).digest()[:16]
    return str(uuid.UUID(bytes=digest, version=4))


def amount_text(value) -> str:
    """PawaPay's amount format: a plain number, no leading zeros, no needless decimals ('116000', '12.5')."""
    number = round(float(value), 2)
    return str(int(number)) if number == int(number) else f"{number:.2f}".rstrip("0")


def statement(*words: str) -> str:
    """A line PawaPay accepts on statements and payment pages: 4 to 22 letters, digits and spaces."""
    text = re.sub(r" +", " ", re.sub(r"[^A-Za-z0-9 ]", "", " ".join(words))).strip()[:22].strip()
    return text if len(text) >= 4 else "Fichua"


def failure(response: dict | None) -> str:
    """'PAYER_NOT_FOUND: …' from a refusal or a failed payment, for the team's notes."""
    reason = (response or {}).get("failureReason") or {}
    code = reason.get("failureCode") or (response or {}).get("status") or "UNKNOWN"
    text = (reason.get("failureMessage") or "").strip()
    return f"{code}: {text}"[:300] if text else code


def _request(method: str, path: str, body: dict | None = None) -> dict:
    if not configured():
        raise PawaPayError("Mobile money is not set up.")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API[settings.pawapay_environment] + path, data=data, method=method, headers={
        "Authorization": f"Bearer {settings.pawapay_api_token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        try:
            payload = json.loads(exc.read() or b"{}")
        except ValueError:
            payload = {}
        if not isinstance(payload, dict):
            payload = {}
        if payload.get("status"):  # a refusal, with PawaPay's reason
            return payload
        if method == "POST" and 400 <= exc.code < 500 and exc.code not in (408, 409):
            # Turned away before PawaPay took anything (a token or an operation the account doesn't allow, too many
            # requests), often with a reason but no status: a refusal, not a "maybe". Timeouts, conflicts and
            # server errors stay unknown: the next check asks PawaPay, and the same id is never paid twice.
            reason = payload.get("failureReason")
            return {"status": "REJECTED",
                    "failureReason": reason if isinstance(reason, dict) else {"failureCode": f"HTTP_{exc.code}"}}
        if exc.code in (401, 403):
            raise PawaPayError("PawaPay refused Fichua's API token.") from exc
        raise PawaPayError(f"PawaPay answered with error {exc.code}. Please try again.") from exc
    except ValueError as exc:
        raise PawaPayError("PawaPay sent an answer Fichua couldn't read.") from exc
    except OSError as exc:  # no connection, or no answer in time
        raise PawaPayError("Could not reach PawaPay. Please try again.") from exc


def _found(response: dict) -> dict | None:
    """The payment from a status check, or None if PawaPay has no payment with that id."""
    data = response.get("data") if response.get("status") == "FOUND" else None
    return data if isinstance(data, dict) else None


def _path(kind: str, payment_id: str) -> str:
    if not is_id(payment_id):
        raise PawaPayError("Not a PawaPay payment id.")
    return f"/v2/{kind}/{urllib.parse.quote(payment_id)}"


def create_checkout(*, checkout_id: str, return_url: str, country: str, currency: str, amount, reference: str,
                    booking_id: str, language: str, minutes: int, phone: str | None = None) -> dict:
    """PawaPay's hosted payment page for one amount in one country. The answer has `status` and, when ACCEPTED,
    `redirectUrl`. The traveller comes back to `return_url` (PawaPay adds ?checkoutCode=…)."""
    body = {
        "checkoutId": checkout_id,
        "returnUrl": return_url,
        "returnMethod": "COUNTDOWN",
        "defaultLanguage": "fr" if language == "fr" else "en",
        "countries": [country],
        "amounts": [{"country": country, "currency": currency, "amount": amount_text(amount)}],
        "expiresAfter": max(3, min(60, int(minutes))),
        "clientReferenceId": reference,
        "reason": {"en": statement("Booking", reference), "fr": statement("Reservation", reference)},
        "metadata": [{"bookingId": booking_id}, {"reference": reference}],
    }
    if phone:
        body["payer"] = {"type": "MMO", "accountDetails": {"phoneNumber": phone, "allowCustomerToOverride": True}}
    return _request("POST", "/v2/checkouts", body)


def get_checkout(checkout_id: str) -> dict | None:
    return _found(_request("GET", _path("checkouts", checkout_id)))


def create_refund(*, refund_id: str, deposit_id: str, amount, currency: str, reference: str) -> dict:
    return _request("POST", "/v2/refunds", {
        "refundId": refund_id, "depositId": deposit_id, "amount": amount_text(amount), "currency": currency,
        "clientReferenceId": reference, "metadata": [{"reference": reference}]})


def get_refund(refund_id: str) -> dict | None:
    return _found(_request("GET", _path("refunds", refund_id)))


def create_payout(*, payout_id: str, phone: str, network: str, amount, currency: str, reference: str) -> dict:
    return _request("POST", "/v2/payouts", {
        "payoutId": payout_id,
        "recipient": {"type": "MMO", "accountDetails": {"phoneNumber": phone, "provider": network}},
        "amount": amount_text(amount), "currency": currency,
        "customerMessage": statement("Fichua", reference),
        "clientReferenceId": reference, "metadata": [{"reference": reference}]})


def get_payout(payout_id: str) -> dict | None:
    return _found(_request("GET", _path("payouts", payout_id)))
