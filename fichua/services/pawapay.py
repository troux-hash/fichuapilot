"""Mobile money through PawaPay (API v2): MTN MoMo, Airtel Money, Moov Money, Orange Money and Wave in Rwanda, Benin
and Côte d'Ivoire. Only the calls to PawaPay live here; services/mobile_money.py holds the booking rules and
services/payouts.py the hosts' payouts.

On once PAWAPAY_API_TOKEN is set, against PawaPay's sandbox unless PAWAPAY_ENVIRONMENT=live. A token belongs to one
environment, so a live token sent to the sandbox is simply refused. Plain HTTPS with the standard library, like Stripe.

Checked against PawaPay's documentation on 15 Dec 2026 (docs.pawapay.io/v2): Rwanda's networks are MTN_MOMO_RWA and
AIRTEL_RWA, in whole Rwandan francs; each account's own limits come from its active configuration (active_conf);
callbacks can be signed (RFC 9421, ECDSA P-256), which signature_ok checks.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
import time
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
UNREACHABLE = "We couldn’t reach PawaPay. Try again in a moment."  # no connection or no answer in time; travellers read it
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
        raise PawaPayError(UNREACHABLE) from exc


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


def active_conf() -> dict:
    """The account's own configuration: for each country and network, whether deposits are open and their smallest
    and largest amount, and whether PawaPay signs its callbacks. Asking changes nothing."""
    answer = _request("GET", "/v2/active-conf?" + urllib.parse.urlencode({"operationType": "DEPOSIT"}))
    if not isinstance(answer, dict) or not isinstance(answer.get("countries"), list):
        raise PawaPayError("PawaPay sent a configuration Fichua couldn't read.")
    return answer


def _number(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def deposit_limits(conf: dict) -> dict[str, dict]:
    """{network: {country, currency, min, max, status}} for deposits, from active_conf. The documentation writes the
    operations both as an object and as a list, and the limits as minAmount or minTransactionLimit: both are read."""
    limits: dict[str, dict] = {}
    for country in conf.get("countries") or []:
        for provider in (country.get("providers") or []) if isinstance(country, dict) else []:
            for money in (provider.get("currencies") or []) if isinstance(provider, dict) else []:
                ops = money.get("operationTypes") if isinstance(money, dict) else None
                if isinstance(ops, list):
                    ops = {o.get("operationType"): o for o in ops if isinstance(o, dict)}
                deposit = (ops or {}).get("DEPOSIT")
                if not isinstance(deposit, dict) or not provider.get("provider"):
                    continue
                limits[provider["provider"]] = {
                    "country": country.get("country"), "currency": money.get("currency"),
                    "min": _number(deposit.get("minAmount", deposit.get("minTransactionLimit"))),
                    "max": _number(deposit.get("maxAmount", deposit.get("maxTransactionLimit"))),
                    "status": str(deposit.get("status") or "OPERATIONAL")}
    return limits


# --- Signed callbacks -------------------------------------------------------------------------------------------
# PawaPay can sign its callbacks (a switch in its dashboard): HTTP Message Signatures (RFC 9421) with the label
# sig-pp, ECDSA on the P-256 curve with SHA-256, the signature DER-encoded, the body's hash in Content-Digest. The key
# is PawaPay's public key for the environment (sandbox and live differ), from GET /v2/public-key/http. Checking needs
# no secret, so it is done here with plain integers rather than a cryptography library: a callback still only names
# a payment, and Fichua asks PawaPay itself what happened to it.

_P = 2**256 - 2**224 + 2**192 + 2**96 - 1  # P-256 (FIPS 186-4, D.1.2.3): y² = x³ - 3x + b over the integers mod _P
_N = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551  # the order of _G
_B = 0x5AC635D8AA3A93E7B3EBBD55769886BC651D06B0CC53B0F63BCE3C3E27D2604B
_G = (0x6B17D1F2E12C4247F8BCE6E563A440F277037D812DEB33A0F4A13945D898C296,
      0x4FE342E2FE1A7F9B8EE7EB4A7C0F9E162BCE33576B315ECECBB6406837BF51F5)
_P256_KEY = bytes.fromhex("3059301306072a8648ce3d020106082a8648ce3d030107034200")  # a P-256 public key's DER start
SIGNATURE_SKEW = 300  # seconds of clock difference allowed around a signature's `created` and `expires`
_keys: dict[str, tuple[int, int]] = {}  # PawaPay's public keys by id, once fetched
_keys_asked = {"at": 0.0}


def _on_curve(point: tuple[int, int]) -> bool:
    x, y = point
    return 0 <= x < _P and 0 <= y < _P and (y * y - x * x * x + 3 * x - _B) % _P == 0


def _add(a, b):
    """Two points of the curve added (None is the point at infinity)."""
    if a is None:
        return b
    if b is None:
        return a
    (x1, y1), (x2, y2) = a, b
    if x1 == x2:
        if (y1 + y2) % _P == 0:
            return None
        slope = (3 * x1 * x1 - 3) * pow(2 * y1, -1, _P) % _P
    else:
        slope = (y2 - y1) * pow(x2 - x1, -1, _P) % _P
    x3 = (slope * slope - x1 - x2) % _P
    return x3, (slope * (x1 - x3) - y1) % _P


def _times(k: int, point):
    result = None
    while k:
        if k & 1:
            result = _add(result, point)
        point = _add(point, point)
        k >>= 1
    return result


def public_key(pem: str) -> tuple[int, int] | None:
    """The point of a P-256 public key in PEM ('-----BEGIN PUBLIC KEY-----…'), or None if it isn't one."""
    try:
        der = base64.b64decode("".join(line for line in str(pem).strip().splitlines() if "-----" not in line))
    except ValueError:
        return None
    if len(der) != 91 or not der.startswith(_P256_KEY) or der[26] != 4:
        return None
    point = (int.from_bytes(der[27:59], "big"), int.from_bytes(der[59:], "big"))
    return point if _on_curve(point) else None


def _signature_numbers(signature: bytes) -> tuple[int, int] | None:
    """r and s from a DER signature (SEQUENCE of two INTEGERs), or from the 64 bytes r‖s that RFC 9421 itself uses."""
    def integer(at: int) -> tuple[int, int]:
        size = signature[at + 1]
        if signature[at] != 0x02 or not 0 < size <= 33 or at + 2 + size > len(signature):
            raise ValueError
        return int.from_bytes(signature[at + 2:at + 2 + size], "big"), at + 2 + size
    try:
        if len(signature) < 8 or signature[0] != 0x30 or signature[1] != len(signature) - 2:
            raise ValueError
        r, at = integer(2)
        s, at = integer(at)
        if at == len(signature):
            return r, s
    except (ValueError, IndexError):
        pass
    if len(signature) == 64:
        return int.from_bytes(signature[:32], "big"), int.from_bytes(signature[32:], "big")
    return None


def ecdsa_ok(key: tuple[int, int], message: bytes, signature: bytes) -> bool:
    """ECDSA P-256 with SHA-256 (FIPS 186-4, 6.4): the signature is the key holder's for this message."""
    numbers = _signature_numbers(signature)
    if not numbers or not _on_curve(key):
        return False
    r, s = numbers
    if not (0 < r < _N and 0 < s < _N):
        return False
    w = pow(s, -1, _N)
    e = int.from_bytes(hashlib.sha256(message).digest(), "big")
    point = _add(_times(e * w % _N, _G), _times(r * w % _N, key))
    return point is not None and point[0] % _N == r


def _key(key_id: str) -> tuple[int, int] | None:
    """PawaPay's public key with this id, fetched once per server (again for an id it hasn't seen, at most hourly)."""
    if key_id not in _keys and time.time() - _keys_asked["at"] > 3600:
        _keys_asked["at"] = time.time()
        answer = _request("GET", "/v2/public-key/http")
        for item in answer if isinstance(answer, list) else []:
            point = public_key(item.get("key", "")) if isinstance(item, dict) else None
            if point and item.get("id"):
                _keys[str(item["id"])] = point
    return _keys.get(key_id)


def _bytes_field(value: str) -> bytes | None:
    """The bytes in a structured-field byte sequence, ':…base64…:'."""
    value = value.strip()
    if len(value) < 2 or value[0] != ":" or value[-1] != ":":
        return None
    try:
        return base64.b64decode(value[1:-1], validate=True)
    except ValueError:
        return None


def _digest_ok(header: str, body: bytes) -> bool:
    """Content-Digest ('sha-512=:…:' or 'sha-256=:…:', maybe both) is the hash of the body as it arrived."""
    seen = False
    for part in header.split(","):
        name, _, value = part.strip().partition("=")
        algorithm = {"sha-256": hashlib.sha256, "sha-512": hashlib.sha512}.get(name.strip().lower())
        if not algorithm:
            continue
        expected = _bytes_field(value)
        if expected is None or expected != algorithm(body).digest():
            return False
        seen = True
    return seen


# One signature in Signature-Input: label=("@method" "@path" …);alg="…";keyid="…";created=…;expires=…
_MEMBER = re.compile(r'([A-Za-z][A-Za-z0-9_.*-]*)=(\(([^()]*)\)((?:;[A-Za-z0-9_.*-]+=(?:"[^"]*"|-?[0-9]+))*))')
_PARAM = re.compile(r';([A-Za-z0-9_.*-]+)=(?:"([^"]*)"|(-?[0-9]+))')


def signature_ok(*, method: str, authorities: list[str], path: str, query: str, headers, body: bytes) -> bool | None:
    """Whether a callback carries PawaPay's valid signature: None when it carries none, False when the signature is
    wrong, too old, or doesn't cover the method, address and body. `authorities` are the hosts the callback address may
    have had ('fichua.co'); `headers` is the request's (case-insensitive) header mapping."""
    signature_input, signature = headers.get("signature-input"), headers.get("signature")
    if not signature_input and not signature:
        return None
    members = {m.group(1): m.groups()[1:] for m in _MEMBER.finditer(signature_input or "")}
    label = "sig-pp" if "sig-pp" in members else next(iter(members), None)
    if not label or not signature:
        return False
    params_text, inner, params = members[label]
    components = re.findall(r'"([^"]+)"', inner)
    found = {name: text or number for name, text, number in _PARAM.findall(params)}
    sig_value = next((v for k, _, v in (p.strip().partition("=") for p in signature.split(",")) if k == label), None)
    raw = _bytes_field(sig_value or "")
    if raw is None or found.get("alg", "ecdsa-p256-sha256") != "ecdsa-p256-sha256":
        return False
    if not {"@method", "@path", "content-digest"} <= set(components):
        return False
    if not _digest_ok(headers.get("content-digest") or "", body):
        return False
    now = time.time()
    try:
        if "expires" in found and int(found["expires"]) < now - SIGNATURE_SKEW:
            return False
        if "created" in found and int(found["created"]) > now + SIGNATURE_SKEW:
            return False
    except ValueError:
        return False
    try:
        key = _key(found.get("keyid", ""))
    except PawaPayError:
        return False
    if not key:
        return False
    for authority in dict.fromkeys(a.lower() for a in authorities if a):
        lines = []
        for name in components:
            if name == "@method":
                lines.append(f'"@method": {method.upper()}')
            elif name == "@authority":
                lines.append(f'"@authority": {authority}')
            elif name == "@path":
                lines.append(f'"@path": {path}')
            elif name == "@query":
                lines.append(f'"@query": ?{query}')
            elif name.startswith("@"):
                return False  # a part Fichua doesn't rebuild: never guess
            else:
                value = headers.get(name)
                if value is None:
                    return False
                lines.append(f'"{name}": {value.strip()}')
        lines.append(f'"@signature-params": {params_text}')
        if ecdsa_ok(key, "\n".join(lines).encode(), raw):
            return True
        if "@authority" not in components:
            break
    return False
