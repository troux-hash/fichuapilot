"""Mobile money through PawaPay (8 Dec 2026), against a fake of PawaPay's API v2: pay in the place's currency on
PawaPay's page, confirmations only from what PawaPay says when asked, refunds to the wallet that paid, and payouts to
the host's mobile money number. Since 15 Dec 2026: signed callbacks, the account's own limits, payments that come
through after the room's hold ran out, and every failure told in the traveller's language."""
import base64
import copy
import dataclasses
import hashlib
import io
import json
import re
import time
import urllib.error
import uuid
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from starlette.datastructures import Headers

from fichua import i18n
from fichua.db import db, utcnow
from fichua.main import app
from fichua.services import app_settings, mobile_money, pawapay, payments, payouts

guest = TestClient(app)
START = date.today() + timedelta(days=70)  # clear of the dates other test files book
REAL_REQUEST = pawapay._request  # the fixture swaps it for the fake; some tests put it back
KEY_ID = "HTTP_EC_P256_KEY:1"
SIGNER = 0x3D6A9C1E52B7F0846E1D2C3B4A5968778695A4B3C2D1E0F1A2B3C4D5E6F70819  # the tests' P-256 key, in PawaPay's place


def _pem(point) -> str:
    der = pawapay._P256_KEY + b"\x04" + point[0].to_bytes(32, "big") + point[1].to_bytes(32, "big")
    return "-----BEGIN PUBLIC KEY-----\n" + base64.b64encode(der).decode() + "\n-----END PUBLIC KEY-----\n"


def _der(r: int, s: int) -> bytes:
    def integer(v):
        raw = v.to_bytes(v.bit_length() // 8 + 1, "big")
        return b"\x02" + bytes([len(raw)]) + raw
    body = integer(r) + integer(s)
    return b"\x30" + bytes([len(body)]) + body


def _sign(message: bytes, key: int = SIGNER) -> bytes:
    """ECDSA P-256 / SHA-256, DER-encoded, as PawaPay signs (a fixed nonce per message: fine for a test key)."""
    n = pawapay._N
    e = int.from_bytes(hashlib.sha256(message).digest(), "big")
    k = int.from_bytes(hashlib.sha256(b"nonce" + message).digest(), "big") % n or 1
    r = pawapay._times(k, pawapay._G)[0] % n
    return _der(r, pow(k, -1, n) * (e + r * key) % n)


def _signed(body: bytes, *, authority="testserver", path="/api/pawapay/callback", created=None, key=SIGNER) -> dict:
    """The headers PawaPay sends with a signed callback (docs.pawapay.io/v2/docs/signatures)."""
    created = int(created or time.time())
    digest = "sha-512=:" + base64.b64encode(hashlib.sha512(body).digest()).decode() + ":"
    stamp = "2026-12-15T12:00:00.131905012Z"
    params = ('("@method" "@authority" "@path" "signature-date" "content-digest" "content-type");'
              f'alg="ecdsa-p256-sha256";keyid="{KEY_ID}";created={created};expires={created + 60}')
    base = "\n".join(['"@method": POST', f'"@authority": {authority}', f'"@path": {path}',
                      f'"signature-date": {stamp}', f'"content-digest": {digest}', '"content-type": application/json',
                      f'"@signature-params": {params}'])
    return {"Content-Type": "application/json", "Content-Digest": digest, "Signature-Date": stamp,
            "Signature-Input": f"sig-pp={params}",
            "Signature": "sig-pp=:" + base64.b64encode(_sign(base.encode(), key)).decode() + ":"}


def _conf(signed=False) -> dict:
    """PawaPay's active configuration for an account with deposits on every network Fichua offers."""
    def provider(code, money):
        return {"provider": code, "displayName": code.split("_")[0], "currencies": [{"currency": money, "operationTypes": {
            "DEPOSIT": {"minAmount": "100", "maxAmount": "10000000", "decimalsInAmount": "NONE",
                        "status": "OPERATIONAL", "authType": "PROVIDER_AUTH"}}}]}
    return {"companyName": "Fichua", "signatureConfiguration": {"signedRequestsOnly": False, "signedCallbacks": signed},
            "countries": [
                {"country": "RWA", "providers": [provider("MTN_MOMO_RWA", "RWF"), provider("AIRTEL_RWA", "RWF")]},
                {"country": "BEN", "providers": [provider("MTN_MOMO_BEN", "XOF"), provider("MOOV_BEN", "XOF")]},
                {"country": "CIV", "providers": [provider(c, "XOF") for c in
                                                 ("MTN_MOMO_CIV", "ORANGE_CIV", "MOOV_CIV", "WAVE_CIV")]}]}


class FakePawaPay:
    """PawaPay's sandbox, in memory: what Fichua sent, and what PawaPay answers when asked."""

    def __init__(self):
        self.checkouts, self.refunds, self.payouts, self.calls = {}, {}, {}, []
        self.reject_payer = False
        self.payout_answer = "ACCEPTED"
        self.refund_answer = "ACCEPTED"
        self.conf = _conf()

    def limit(self, network, **deposit):
        """Changes a network's deposit settings in the account's configuration (maxAmount, status…)."""
        for country in self.conf["countries"]:
            for provider in country["providers"]:
                if provider["provider"] == network:
                    provider["currencies"][0]["operationTypes"]["DEPOSIT"].update(deposit)

    def __call__(self, method, path, body=None):
        self.calls.append((method, path, body))
        if method == "GET" and path.startswith("/v2/active-conf"):
            return copy.deepcopy(self.conf)
        if method == "GET" and path == "/v2/public-key/http":
            return [{"id": KEY_ID, "key": _pem(pawapay._times(SIGNER, pawapay._G))}]
        kind, _, ref = path.removeprefix("/v2/").partition("/")
        if method == "POST" and kind == "checkouts":
            if self.reject_payer and body.get("payer"):
                return {"checkoutId": body["checkoutId"], "status": "REJECTED",
                        "failureReason": {"failureCode": "INVALID_PHONE_NUMBER", "failureMessage": "Wrong length"}}
            self.checkouts[body["checkoutId"]] = {"body": body, "status": "WAITING_PAYMENT"}
            return {"checkoutId": body["checkoutId"], "status": "ACCEPTED",
                    "redirectUrl": f"https://checkout.sandbox.pawapay.example/{body['checkoutId']}"}
        if method == "POST" and kind in ("refunds", "payouts"):
            store, key = (self.refunds, "refundId") if kind == "refunds" else (self.payouts, "payoutId")
            if body[key] in store:
                return {key: body[key], "status": "DUPLICATE_IGNORED"}
            answer = self.refund_answer if kind == "refunds" else self.payout_answer
            if answer != "ACCEPTED":
                return {key: body[key], "status": answer, "failureReason": {"failureCode": "INVALID_PHONE_NUMBER"}}
            store[body[key]] = {"body": body, "status": "ACCEPTED"}
            return {key: body[key], "status": "ACCEPTED"}
        if method == "GET":
            store = {"checkouts": self.checkouts, "refunds": self.refunds, "payouts": self.payouts}[kind]
            item = store.get(ref)
            if not item:
                return {"status": "NOT_FOUND"}
            data = {"status": item["status"], "redirectUrl": f"https://checkout.sandbox.pawapay.example/{ref}",
                    "depositsHistory": []}
            if item.get("deposit"):
                data["deposit"] = item["deposit"]
            if item.get("failureReason"):
                data["failureReason"] = item["failureReason"]
            return {"status": "FOUND", "data": data}
        raise AssertionError(f"unexpected call {method} {path}")

    def pay(self, checkout_id, amount=None, currency=None):
        c = self.checkouts[checkout_id]
        wanted = c["body"]["amounts"][0]
        c["status"] = "COMPLETED"
        c["deposit"] = {"depositId": str(uuid.uuid4()), "status": "COMPLETED", "amount": amount or wanted["amount"],
                        "currency": currency or wanted["currency"], "country": wanted["country"]}
        return c["deposit"]["depositId"]

    def fail(self, checkout_id, code):
        c = self.checkouts[checkout_id]
        c["status"] = "FAILED"
        c["deposit"] = {"depositId": str(uuid.uuid4()), "status": "FAILED", "failureReason": {"failureCode": code}}

    def fail_try(self, checkout_id, code):
        """A try that failed on PawaPay's page, which stays open for another."""
        self.checkouts[checkout_id]["deposit"] = {"depositId": str(uuid.uuid4()), "status": "FAILED",
                                                  "failureReason": {"failureCode": code}}

    def process(self, checkout_id):
        """The traveller approved on the phone; the network hasn't confirmed yet."""
        self.checkouts[checkout_id].update(status="PROCESSING", deposit={
            "depositId": str(uuid.uuid4()), "status": "PROCESSING"})

    def last(self, kind):
        return [body for method, path, body in self.calls if method == "POST" and path == f"/v2/{kind}"][-1]


def _forget_the_accounts_configuration():
    with db.connect() as conn:
        conn.run("DELETE FROM settings WHERE key = :k", {"k": mobile_money.CONF_KEY})


@pytest.fixture
def fake(monkeypatch):
    api = FakePawaPay()
    monkeypatch.setattr(pawapay, "settings", dataclasses.replace(
        pawapay.settings, pawapay_api_token="sandbox-test-token", pawapay_environment="sandbox"))
    monkeypatch.setattr(pawapay, "_request", api)
    monkeypatch.setattr(pawapay, "_keys", {})
    monkeypatch.setattr(pawapay, "_keys_asked", {"at": 0.0})
    _forget_the_accounts_configuration()
    yield api
    _forget_the_accounts_configuration()


def _stay(n: int) -> dict:
    ci = START + timedelta(days=4 * n)
    return {"check_in": ci.isoformat(), "check_out": (ci + timedelta(days=2)).isoformat()}


def _offer(n: int, destination="Kigali", refundable=False) -> dict:
    params = {"destination": destination, **_stay(n), "guests": 2, "sort": "price"}
    if refundable:
        params["free_cancellation"] = "1"  # still free to cancel, so cancelling refunds the whole payment
    results = guest.get("/api/search", params=params).json()["results"]
    assert results, f"nothing to book in {destination}"
    return results[0]


def _form(offer: dict, n: int, phone="+250 788 000 111", pay_method="mobile_money") -> dict:
    return {"room": offer["room"]["id"], **_stay(n), "guests": 2, "guest_name": "Ada Lovelace",
            "guest_email": "ada@example.com", "guest_phone": phone, "guest_language": "en", "pay_method": pay_method}


def _from(n: int) -> dict:
    """A connection of its own for each booking, clear of the limit on checkouts per connection."""
    return {"X-Forwarded-For": f"198.51.100.{n}"}


def _book(fake, n: int, destination="Kigali", phone="+250 788 000 111", refundable=False):
    """Books by mobile money; returns the reference, token, Fichua's checkout id and the offer booked."""
    offer = _offer(n, destination, refundable)
    r = guest.post("/book", data=_form(offer, n, phone), headers=_from(n), follow_redirects=False)
    assert r.status_code == 303, r.text[-600:]
    location = r.headers["location"]
    assert location.startswith("https://checkout.sandbox.pawapay.example/"), location
    checkout_id = location.rsplit("/", 1)[1]
    with db.connect() as conn:
        b = conn.one("SELECT b.reference, b.access_token FROM mobile_checkouts m JOIN bookings b "
                     "ON b.id = m.booking_id WHERE m.id = :id", {"id": checkout_id})
    return b["reference"], b["access_token"], checkout_id, offer


def _booking(ref):
    with db.connect() as conn:
        return conn.one("SELECT * FROM bookings WHERE reference = :r", {"r": ref})


def test_mobile_money_says_coming_soon_until_pawapay_is_connected():
    offer = _offer(0)
    page = guest.get("/book", params={"room": offer["room"]["id"], **_stay(0), "guests": 2}).text
    assert 'value="mobile_money"' not in page and "Coming soon" in page
    assert guest.get("/api/health").json()["mobile_money"] == "off"
    assert "PawaPay" not in guest.get("/help").text and "PawaPay" not in guest.get("/privacy").text


def test_pay_by_mobile_money_in_the_places_currency(fake):
    offer = _offer(1)
    page = guest.get("/book", params={"room": offer["room"]["id"], **_stay(1), "guests": 2}).text
    with db.connect() as conn:
        quote = mobile_money.quote(conn, offer["total_price"], "Rwanda")
    assert quote["currency"] == "RWF" and quote["amount"] % 100 == 0
    shown = f"{quote['amount']:,} RWF"  # pages: the page's number style, never split across lines
    assert 'value="mobile_money"' in page and "MTN MoMo and Airtel Money" in page and shown in page
    assert f'data-label-mobile_money="Pay {shown} and confirm"' in page and "Coming soon" not in page
    assert guest.get("/api/health").json()["mobile_money"] == "sandbox"
    assert "PawaPay" in guest.get("/help").text and "PawaPay" in guest.get("/privacy").text

    ref, token, checkout_id, _ = _book(fake, 1)
    sent = fake.last("checkouts")
    assert sent["checkoutId"] == checkout_id and sent["clientReferenceId"] == ref
    assert sent["countries"] == ["RWA"]
    assert sent["amounts"] == [{"country": "RWA", "currency": "RWF", "amount": str(quote["amount"])}]
    assert 3 <= sent["expiresAfter"] <= 30  # closes before the room's hold ends
    assert sent["payer"]["accountDetails"] == {"phoneNumber": "250788000111", "allowCustomerToOverride": True}
    assert sent["returnUrl"].endswith(f"/pay/mobile/return/{checkout_id}")
    assert sent["reason"] == {"en": f"Booking {ref.replace('-', '')}", "fr": f"Reservation {ref.replace('-', '')}"}

    waiting = guest.get(f"/bookings/{ref}", params={"t": token}).text  # still on PawaPay's page
    assert "Approve " in waiting and "data-refresh" in waiting and "Back to the payment page" in waiting
    assert _booking(ref)["status"] == "pending"

    deposit_id = fake.pay(checkout_id)
    r = guest.get(f"/pay/mobile/return/{checkout_id}", params={"checkoutCode": "AB12CD"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == f"/bookings/{ref}?t={token}&new=1"
    page = guest.get(r.headers["location"]).text
    assert "You’re booked." in page and f"{shown} by mobile money" in page
    b = _booking(ref)
    assert b["status"] == "confirmed" and b["payment_status"] == "paid"
    with db.connect() as conn:
        pay = conn.one("SELECT * FROM payments WHERE booking_id = :b", {"b": b["id"]})
        said = conn.one("SELECT params FROM messages WHERE booking_id = :b AND role = 'guest' AND kind = 'booking_paid'",
                        {"b": b["id"]})
    assert pay["provider"] == "pawapay" and pay["provider_ref"] == deposit_id
    assert float(pay["local_amount"]) == quote["amount"] and pay["local_currency"] == "RWF"
    assert quote["text"] in said["params"]  # the guest's WhatsApp names the francs paid
    receipt = guest.get(f"/bookings/{ref}/receipt", params={"t": token}).text
    assert "Total paid by mobile money" in receipt and shown in receipt


def test_the_estimate_in_francs_is_what_mobile_money_charges(fake):
    """The '≈ … FCFA' beside a dollar price and the mobile money price are one figure, in the page's number style."""
    offer = _offer(13, destination="Abidjan")
    with db.connect() as conn:
        quote = mobile_money.quote(conn, offer["total_price"], offer["hotel"]["country"])
    params = {"room": offer["room"]["id"], **_stay(13), "guests": 2}
    page = guest.get("/book", params=params).text
    figure = f"{quote['amount']:,} FCFA"
    assert f"≈ {figure} at today’s rate" in page and f"{figure} from your phone" in page
    french = TestClient(app)
    french.get("/lang/fr", params={"next": "/"})
    page = french.get("/book", params=params).text
    card = re.search(r"≈\xa0([^<]+?)\xa0FCFA au taux du jour", page).group(1)
    phone = re.search(r"· ([^<·]+?)\xa0FCFA depuis votre téléphone", page).group(1)
    assert card == phone and re.sub(r"\D", "", card) == str(quote["amount"]) and "," not in card


def test_only_pawapay_itself_can_confirm_a_payment(fake):
    ref, token, checkout_id, _ = _book(fake, 2)
    # A made-up callback saying "COMPLETED": Fichua asks PawaPay, which says it's still waiting.
    r = guest.post("/api/pawapay/callback", json={"checkoutId": checkout_id, "status": "COMPLETED"})
    assert r.status_code == 200 and r.json() == {"received": "checkout"}
    assert _booking(ref)["status"] == "pending"
    assert guest.post("/api/pawapay/callback", json={"checkoutId": str(uuid.uuid4())}).status_code == 200
    assert guest.post("/api/pawapay/callback", json={"checkoutId": "../../v2/payouts"}).json() == {"received": "ignored"}
    assert guest.post("/api/pawapay/callback", content=b"not json").status_code == 400
    assert guest.get(f"/pay/mobile/return/{uuid.uuid4()}").status_code == 404

    fake.pay(checkout_id)
    for _ in range(2):  # PawaPay may call twice: one payment, one confirmation
        assert guest.post("/api/pawapay/callback", json={"checkoutId": checkout_id}).json() == {"received": "checkout"}
    b = _booking(ref)
    with db.connect() as conn:
        n_pay = conn.scalar("SELECT COUNT(*) FROM payments WHERE booking_id = :b", {"b": b["id"]})
        n_msg = conn.scalar("SELECT COUNT(*) FROM messages WHERE booking_id = :b AND kind = 'booking_paid'", {"b": b["id"]})
    assert b["status"] == "confirmed" and n_pay == 1 and n_msg == 3


def test_a_failed_payment_can_be_tried_again(fake):
    ref, token, checkout_id, _ = _book(fake, 3)
    # While PawaPay's page is open, "try again" goes back to it rather than opening a second one.
    r = guest.post(f"/pay/mobile/{ref}", data={"t": token}, follow_redirects=False)
    assert r.headers["location"].endswith(checkout_id) and len(fake.checkouts) == 1
    fake.fail(checkout_id, "INSUFFICIENT_BALANCE")
    page = guest.get(f"/bookings/{ref}", params={"t": token}).text
    assert "There wasn’t enough money in the account." in page and "nothing was taken" in page
    assert "Try again with mobile money" in page and "data-refresh" not in page
    r = guest.post(f"/pay/mobile/{ref}", data={"t": token}, follow_redirects=False)
    second = r.headers["location"].rsplit("/", 1)[1]
    assert second != checkout_id and second in fake.checkouts
    fake.pay(second)
    assert guest.get(f"/pay/mobile/return/{second}", follow_redirects=False).headers["location"].endswith("&new=1")
    assert _booking(ref)["status"] == "confirmed"
    assert guest.post("/pay/mobile/FCH-XXXXXX", data={"t": "nope"}).status_code == 404


def test_a_number_pawapay_refuses_is_left_for_the_traveller_to_type(fake):
    fake.reject_payer = True
    _, _, checkout_id, _ = _book(fake, 4)
    assert "payer" not in fake.checkouts[checkout_id]["body"]
    with db.connect() as conn:
        tries = conn.all("SELECT status FROM mobile_checkouts WHERE booking_id = (SELECT booking_id FROM "
                         "mobile_checkouts WHERE id = :id)", {"id": checkout_id})
    assert sorted(t["status"] for t in tries) == ["open", "rejected"]


def test_a_foreign_whatsapp_number_is_not_filled_in(fake):
    _, _, checkout_id, _ = _book(fake, 5, destination="Abidjan", phone="+33 6 12 34 56 78")
    body = fake.checkouts[checkout_id]["body"]
    assert "payer" not in body and body["countries"] == ["CIV"] and body["amounts"][0]["currency"] == "XOF"


def test_a_different_amount_is_never_confirmed(fake, admin):
    ref, token, checkout_id, _ = _book(fake, 6)
    fake.pay(checkout_id, amount="100")
    guest.get(f"/pay/mobile/return/{checkout_id}")
    assert _booking(ref)["status"] == "pending"
    page = guest.get(f"/bookings/{ref}", params={"t": token}).text
    assert "We’re checking your mobile money payment" in page
    finance = admin.get("/admin/finance").text
    assert "Mobile money to check" in finance and "Amount differs" in finance and ref in finance


def test_paid_twice_goes_straight_back(fake):
    ref, token, first, _ = _book(fake, 7)
    fake.pay(first)
    guest.get(f"/pay/mobile/return/{first}")
    b = _booking(ref)
    # A second page for the same booking that also went through (two tabs): its money goes back.
    second = str(uuid.uuid4())
    with db.connect() as conn:
        conn.run("INSERT INTO mobile_checkouts (id, booking_id, country, currency, amount, status) "
                 "SELECT :id, booking_id, country, currency, amount, 'open' FROM mobile_checkouts WHERE id = :f",
                 {"id": second, "f": first})
    fake.checkouts[second] = {"body": fake.checkouts[first]["body"], "status": "WAITING_PAYMENT"}
    deposit = fake.pay(second)
    guest.post("/api/pawapay/callback", json={"checkoutId": second})
    refund = fake.last("refunds")
    assert refund["depositId"] == deposit and refund["refundId"] == pawapay.stable_id("duplicate", deposit)
    with db.connect() as conn:
        assert conn.scalar("SELECT status FROM mobile_checkouts WHERE id = :id", {"id": second}) == "duplicate"
        assert conn.scalar("SELECT COUNT(*) FROM payments WHERE booking_id = :b", {"b": b["id"]}) == 1


def test_cancelling_refunds_the_wallet_that_paid(fake):
    ref, token, checkout_id, _ = _book(fake, 8, refundable=True)
    fake.pay(checkout_id)
    guest.get(f"/pay/mobile/return/{checkout_id}")
    page = guest.get(f"/bookings/{ref}", params={"t": token}).text
    assert "Cancel and refund" in page
    r = guest.post(f"/bookings/{ref}/cancel", data={"t": token}, follow_redirects=False)
    assert r.status_code == 303
    page = guest.get(r.headers["location"]).text
    assert "going back to your mobile money account" in page
    b = _booking(ref)
    with db.connect() as conn:
        pay = conn.one("SELECT * FROM payments WHERE booking_id = :b", {"b": b["id"]})
        said = conn.one("SELECT params FROM messages WHERE booking_id = :b AND role = 'guest' "
                        "AND kind = 'booking_cancelled'", {"b": b["id"]})
    sent = fake.last("refunds")
    assert sent["depositId"] == pay["provider_ref"] and sent["currency"] == "RWF"
    assert sent["amount"] == pawapay.amount_text(pay["local_amount"]) and sent["refundId"] == pay["refund_ref"]
    assert b["payment_status"] == "refunded" and pay["refund_status"] == "sending"
    assert "mobile money account" in said["params"]
    fake.refunds[pay["refund_ref"]]["status"] = "COMPLETED"
    assert guest.post("/api/pawapay/callback", json={"refundId": pay["refund_ref"]}).json() == {"received": "refund"}
    with db.connect() as conn:
        assert conn.scalar("SELECT refund_status FROM payments WHERE id = :id", {"id": pay["id"]}) == "done"


def test_a_failed_refund_shows_in_finance_and_can_be_sent_again(fake, admin):
    ref, token, checkout_id, _ = _book(fake, 9, refundable=True)
    fake.pay(checkout_id)
    guest.get(f"/pay/mobile/return/{checkout_id}")
    guest.post(f"/bookings/{ref}/cancel", data={"t": token})
    with db.connect() as conn:
        pay = conn.one("SELECT * FROM payments WHERE booking_id = (SELECT id FROM bookings WHERE reference = :r)",
                       {"r": ref})
    fake.refunds[pay["refund_ref"]].update(status="FAILED", failureReason={"failureCode": "RECIPIENT_NOT_FOUND"})
    guest.post("/api/pawapay/callback", json={"refundId": pay["refund_ref"]})
    finance = admin.get("/admin/finance").text
    assert "Refund failed" in finance and "RECIPIENT_NOT_FOUND" in finance and "Try the refund again" in finance
    assert admin.post(f"/admin/refunds/{pay['id']}/retry", follow_redirects=False).status_code == 303
    with db.connect() as conn:
        again = conn.one("SELECT refund_ref, refund_status, refund_attempts FROM payments WHERE id = :id",
                         {"id": pay["id"]})
    assert again["refund_status"] == "sending" and again["refund_attempts"] == 2
    assert again["refund_ref"] != pay["refund_ref"] and again["refund_ref"] in fake.refunds


def test_hosts_are_paid_to_their_mobile_money_number(fake, admin):
    offer = _offer(10)
    hotel = offer["hotel"]["id"]
    try:
        bad = admin.post(f"/admin/approvals/{hotel}/payout", data={"payout_network": "ORANGE_CIV",
                                                                   "payout_phone": "0783456789"},
                         follow_redirects=False)
        assert "payout-error" in bad.headers["location"]
        bad = admin.post(f"/admin/approvals/{hotel}/payout", data={"payout_network": "MTN_MOMO_RWA",
                                                                   "payout_phone": "12"}, follow_redirects=False)
        assert "payout-error" in bad.headers["location"]
        ok = admin.post(f"/admin/approvals/{hotel}/payout", data={"payout_network": "MTN_MOMO_RWA",
                                                                  "payout_phone": "0783 456 789",
                                                                  "payout_name": "Hotel Ltd"}, follow_redirects=False)
        assert ok.headers["location"].endswith("decided=payout#payouts")
        detail = admin.get(f"/admin/approvals/{hotel}?decided=payout").text
        assert "Payouts by mobile money" in detail and "MTN MoMo 250783456789" in detail and "Airtel Money" in detail

        ref, token, checkout_id, _ = _book(fake, 10)
        fake.pay(checkout_id)
        guest.get(f"/pay/mobile/return/{checkout_id}")  # payout timing is "immediate" in the test settings
        b = _booking(ref)
        with db.connect() as conn:
            p = conn.one("SELECT * FROM payouts WHERE booking_id = :b", {"b": b["id"]})
            paid = conn.one("SELECT local_amount FROM payments WHERE booking_id = :b", {"b": b["id"]})
        sent = fake.last("payouts")
        share = int(float(paid["local_amount"]) * float(b["payout_amount"]) / float(b["total_price"]))
        assert p["status"] == "sending" and p["method"] == "pawapay" and p["attempts"] == 1
        assert sent["payoutId"] == p["provider_ref"] == pawapay.stable_id("payout", b["id"], 1)
        assert sent["recipient"] == {"type": "MMO", "accountDetails": {"phoneNumber": "250783456789",
                                                                       "provider": "MTN_MOMO_RWA"}}
        assert sent["amount"] == str(share) and sent["currency"] == "RWF"
        assert re.fullmatch(r"[A-Za-z0-9 ]{4,22}", sent["customerMessage"])
        assert "Sending by mobile money" in admin.get("/admin/finance").text

        fake.payouts[p["provider_ref"]]["status"] = "COMPLETED"
        assert guest.post("/api/pawapay/callback", json={"payoutId": p["provider_ref"]}).json() == {"received": "payout"}
        with db.connect() as conn:
            done = conn.one("SELECT status, sent_at, note FROM payouts WHERE id = :id", {"id": p["id"]})
        assert done["status"] == "sent" and done["sent_at"] and "Paid by mobile money" in done["note"]

        # A payout PawaPay can't make goes back to the team, who can send it again.
        ref, token, checkout_id, _ = _book(fake, 11)
        fake.pay(checkout_id)
        fake.payout_answer = "REJECTED"
        guest.get(f"/pay/mobile/return/{checkout_id}")
        with db.connect() as conn:
            p = conn.one("SELECT * FROM payouts WHERE booking_id = (SELECT id FROM bookings WHERE reference = :r)",
                         {"r": ref})
        assert p["status"] == "due" and "PawaPay refused the payout" in p["note"] and not p["provider_ref"]
        assert "Send by mobile money" in admin.get("/admin/finance").text
        fake.payout_answer = "ACCEPTED"
        admin.post(f"/admin/payouts/{p['id']}/send")
        with db.connect() as conn:
            p = conn.one("SELECT * FROM payouts WHERE id = :id", {"id": p["id"]})
        assert p["status"] == "sending" and p["attempts"] == 2 and p["provider_ref"] in fake.payouts
    finally:
        admin.post(f"/admin/approvals/{hotel}/payout", data={"payout_network": "", "payout_phone": ""})
    with db.connect() as conn:
        assert conn.scalar("SELECT payout_phone FROM hotels WHERE id = :h", {"h": hotel}) is None


def _over_the_wire(monkeypatch, fake, trouble):
    """Fichua's real PawaPay client this time, over a stand-in for the network: each call reaches the fake, unless
    `trouble(method, path, body)` raises what urllib would (an HTTP error, a timeout)."""
    monkeypatch.setattr(pawapay, "_request", REAL_REQUEST)

    def urlopen(req, timeout=None):
        method, path = req.get_method(), req.full_url.removeprefix(pawapay.API["sandbox"])
        body = json.loads(req.data) if req.data else None
        trouble(req.full_url, method, path, body)
        return io.BytesIO(json.dumps(fake(method, path, body)).encode())

    monkeypatch.setattr(pawapay.urllib.request, "urlopen", urlopen)


def _http_error(url, code, body):
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()
    return urllib.error.HTTPError(url, code, "PawaPay says no", {}, io.BytesIO(raw))


def test_a_request_pawapay_turns_away_is_refused_not_maybe_sent(fake, monkeypatch):
    answer = {}

    def trouble(url, method, path, body):
        if answer:
            raise _http_error(url, *answer["now"])

    _over_the_wire(monkeypatch, fake, trouble)
    payout = {"payout_id": pawapay.stable_id("payout", "b-1", 1), "phone": "250783456789", "network": "MTN_MOMO_RWA",
              "amount": 20000, "currency": "RWF", "reference": "FCH-7K2Q9M"}
    # What PawaPay answers a token it doesn't know: HTTP 401, a reason, no status.
    answer["now"] = (401, {"failureReason": {"failureCode": "AUTHENTICATION_ERROR",
                                             "failureMessage": "The API token in the request is invalid."}})
    refused = pawapay.create_payout(**payout)
    assert refused["status"] == "REJECTED"
    assert pawapay.failure(refused) == "AUTHENTICATION_ERROR: The API token in the request is invalid."
    with pytest.raises(pawapay.PawaPayError, match="API token"):  # asking where something stands still says so
        pawapay.get_payout(payout["payout_id"])
    for code, body in ((403, b"<html>Forbidden</html>"), (429, {"failureReason": "Too many requests"})):
        answer["now"] = (code, body)  # no reason Fichua can read: still a refusal
        assert pawapay.failure(pawapay.create_payout(**payout)) == f"HTTP_{code}"
    answer["now"] = (400, {"payoutId": payout["payout_id"], "status": "REJECTED",
                           "failureReason": {"failureCode": "INVALID_AMOUNT"}})
    assert pawapay.failure(pawapay.create_payout(**payout)) == "INVALID_AMOUNT"  # PawaPay's own refusal, as it is
    for code in (408, 409, 500, 503):  # PawaPay may have it: unknown, asked again later with the same id
        answer["now"] = (code, {})
        with pytest.raises(pawapay.PawaPayError):
            pawapay.create_payout(**payout)
    answer.clear()
    assert pawapay.create_payout(**payout)["status"] == "ACCEPTED"


def test_a_payout_pawapay_turns_away_goes_back_to_the_team(fake, admin, monkeypatch):
    offer = _offer(14)
    hotel = offer["hotel"]["id"]
    admin.post(f"/admin/approvals/{hotel}/payout", data={"payout_network": "MTN_MOMO_RWA",
                                                         "payout_phone": "0783 456 789"})
    try:
        ref, _, checkout_id, _ = _book(fake, 14)
        fake.pay(checkout_id)
        mine = pawapay.stable_id("payout", _booking(ref)["id"], 1)
        refusal = {}

        def trouble(url, method, path, body):
            if method == "POST" and path == "/v2/payouts" and body["payoutId"] == mine:
                if not refusal:
                    raise TimeoutError("timed out")  # no answer: PawaPay may or may not have it
                raise _http_error(url, 403, {"failureReason": {"failureCode": "AUTHORISATION_ERROR"}})

        _over_the_wire(monkeypatch, fake, trouble)
        guest.get(f"/pay/mobile/return/{checkout_id}")  # confirms the booking, then pays the host at once
        with db.connect() as conn:
            p = conn.one("SELECT * FROM payouts WHERE provider_ref = :r", {"r": mine})
        assert p["status"] == "sending" and "no answer yet" in p["note"]
        # The check finds PawaPay never got it and sends it again; this time PawaPay turns it away.
        refusal["now"] = True
        with db.connect() as conn:
            assert payouts.sync(conn, mine) == "due"
            p = conn.one("SELECT * FROM payouts WHERE id = :id", {"id": p["id"]})
        assert p["method"] == "manual" and not p["provider_ref"]
        assert "Mobile money payout failed (AUTHORISATION_ERROR)" in p["note"]
        # Sent again from Finance (a new id), and turned away at once: back to the team, not stuck at "Sending".
        mine = pawapay.stable_id("payout", _booking(ref)["id"], 2)
        admin.post(f"/admin/payouts/{p['id']}/send")
        with db.connect() as conn:
            p = conn.one("SELECT * FROM payouts WHERE id = :id", {"id": p["id"]})
        assert p["status"] == "due" and p["attempts"] == 2 and not p["provider_ref"]
        assert "PawaPay refused the payout (AUTHORISATION_ERROR)" in p["note"]
    finally:
        admin.post(f"/admin/approvals/{hotel}/payout", data={"payout_network": "", "payout_phone": ""})


def test_the_daily_check_catches_a_missed_callback(fake):
    ref, _, checkout_id, _ = _book(fake, 12)
    fake.pay(checkout_id)
    r = guest.get("/api/cron/payouts")
    assert r.status_code == 200 and r.json()["mobile_money_checked"]["checkouts"] >= 1
    assert _booking(ref)["status"] == "confirmed"


def test_ids_amounts_and_statement_lines_are_what_pawapay_accepts():
    one, again = pawapay.stable_id("payout", "b-1", 1), pawapay.stable_id("payout", "b-1", 1)
    assert one == again != pawapay.stable_id("payout", "b-1", 2) and uuid.UUID(one).version == 4
    assert pawapay.is_id(one) and not pawapay.is_id("FCH-7K2Q9M") and not pawapay.is_id(None)
    assert pawapay.amount_text(116000.0) == "116000" and pawapay.amount_text("12.50") == "12.5"
    assert pawapay.statement("Booking", "FCH-7K2Q9M") == "Booking FCH7K2Q9M"
    assert pawapay.statement("Réservation très longue", "FCH-7K2Q9M") == "Rservation trs longue"[:22].strip()
    assert pawapay.statement("", "") == "Fichua"
    assert pawapay.failure({"status": "REJECTED", "failureReason": {"failureCode": "INVALID_AMOUNT"}}) == \
        "INVALID_AMOUNT"


def test_real_money_only_when_every_method_is_live(monkeypatch):
    live = dataclasses.replace(pawapay.settings, pawapay_api_token="live-token", pawapay_environment="live")
    monkeypatch.setattr(pawapay, "settings", live)
    assert pawapay.mode() == "live" and payments.any_live() and not payments.is_live()  # cards still a test
    # No real payout for a booking that may have been paid on the test checkout.
    assert not payouts.mobile_ready({"country": "Rwanda", "payout_network": "MTN_MOMO_RWA",
                                     "payout_phone": "250783456789"})
    monkeypatch.setattr(payments, "settings", dataclasses.replace(payments.settings, stripe_secret_key="sk_live_x"))
    assert payments.is_live() and payouts.mobile_ready({"country": "Rwanda", "payout_network": "MTN_MOMO_RWA",
                                                        "payout_phone": "250783456789"})


def test_the_team_sees_mobile_money(fake, admin):
    page = admin.get("/admin/finance").text
    assert "Open PawaPay sandbox" in page and "Check mobile money now" in page and "PawaPay sandbox" in page
    r = admin.post("/admin/pawapay/check", follow_redirects=False)
    assert r.status_code == 303 and "checked=" in r.headers["location"]


# --- 15 Dec 2026: signed callbacks, the account's own limits, late payments, every failure in the traveller's words.

LATE = ("Your payment came through after the room was released, and the room has been booked since. We’re sending the "
        "money back to your mobile money account. It usually arrives within minutes.")
TRY_AGAIN = "Your last try didn’t go through, and nothing was taken. You can try again on the payment page."
OPENSSL = {  # a callback signed by OpenSSL 3.5 (openssl dgst -sha256 -sign, a P-256 key), as PawaPay signs them
    "key": "-----BEGIN PUBLIC KEY-----\nMFkwEwYHKoZIzj0CAQYIKoZIzj0DAQcDQgAEEF3NRha21PTPa9fwUl5gX4mR8EJe\n"
           "/2y/lYlFb5bu8DyXdJS5QIGwOSVnR+BsVbBuOBmk0XtjsRZXrxCS9QKO+A==\n-----END PUBLIC KEY-----\n",
    "body": b'{"checkoutId":"0b8c3a52-6f0e-4c1e-9d55-2f6a8d3c7e41","status":"COMPLETED"}',
    "headers": {
        "Content-Type": "application/json",
        "Content-Digest": "sha-512=:TJkEvtASLlKYmjAPsDMSzTHqxRcvYvrdCtTjqjZ5O2eoVH91Lqymv2+YLxQxQhzHVEi3h2NMWE/cwOUtm+Lzuw==:",
        "Signature-Date": "2026-12-15T12:00:00.131905012Z",
        "Signature-Input": 'sig-pp=("@method" "@authority" "@path" "signature-date" "content-digest" "content-type");'
                           'alg="ecdsa-p256-sha256";keyid="HTTP_EC_P256_KEY:1";created=1797336000;expires=1797336060',
        "Signature": "sig-pp=:MEUCIENB7CvFbDDI5qCmwb1aeLNdjFzly1iQwfs/cmgf5GO9AiEAr/SthJuf4AqIGfBbIes5DftVBDBMl85IxDNa7eq"
                     "k05w=:",
    },
}


def _in(lang: str) -> TestClient:
    client = TestClient(app)
    client.get(f"/lang/{lang}", params={"next": "/"})
    return client


def _bookings_on(offer: dict, n: int) -> int:
    with db.connect() as conn:
        return conn.scalar("SELECT COUNT(*) FROM bookings WHERE room_type_id = :r AND check_in = :c",
                           {"r": offer["room"]["id"], "c": _stay(n)["check_in"]})


def test_pawapays_signature_is_checked_as_openssl_makes_it(fake, monkeypatch):
    """The body, the method, the address and the time must all be the ones PawaPay signed."""
    now = {"t": 1797336030.0}  # half a minute after it was signed
    monkeypatch.setattr(pawapay, "time", SimpleNamespace(time=lambda: now["t"]))
    pawapay._keys[KEY_ID] = pawapay.public_key(OPENSSL["key"])

    def check(body=OPENSSL["body"], method="POST", host="fichua.co", path="/api/pawapay/callback", **changed):
        headers = {**OPENSSL["headers"], **changed}
        return pawapay.signature_ok(method=method, authorities=["", host], path=path, query="", body=body,
                                    headers=Headers({k: v for k, v in headers.items() if v is not None}))

    assert check() is True
    der = base64.b64decode(OPENSSL["headers"]["Signature"][7:-1])
    r, s = pawapay._signature_numbers(der)
    assert check(Signature="sig-pp=:" + base64.b64encode(r.to_bytes(32, "big") + s.to_bytes(32, "big")).decode()
                 + ":") is True  # the same signature as two plain numbers
    other = OPENSSL["body"].replace(b"COMPLETED", b"FAILED")
    own_digest = "sha-512=:" + base64.b64encode(hashlib.sha512(other).digest()).decode() + ":"
    assert check(body=other) is False  # the body changed on the way
    assert check(body=other, **{"Content-Digest": own_digest}) is False  # and with a digest to match: not signed
    assert check(method="PUT") is False and check(host="fichua.example") is False
    assert check(path="/api/pawapay/callback/") is False
    assert check(**{"Signature-Date": "2026-12-15T12:00:01.131905012Z"}) is False
    assert check(Signature="sig-pp=:" + base64.b64encode(der[:-1] + bytes([der[-1] ^ 1])).decode() + ":") is False
    assert check(**{"Signature-Input": OPENSSL["headers"]["Signature-Input"].replace("ecdsa-p256-sha256",
                                                                                      "hmac-sha256")}) is False
    assert check(**{"Signature-Input": OPENSSL["headers"]["Signature-Input"].replace(' "content-digest"', "")}) is False
    assert check(Signature=None, **{"Signature-Input": None}) is None  # not signed at all
    assert check(**{"Signature-Input": None}) is False
    now["t"] = 1797336060 + pawapay.SIGNATURE_SKEW - 1
    assert check() is True
    now["t"] = 1797336060 + pawapay.SIGNATURE_SKEW + 1  # expired
    assert check() is False
    now["t"] = 1797336000 - pawapay.SIGNATURE_SKEW - 1  # made in the future
    assert check() is False
    # A key Fichua hasn't seen: PawaPay's keys are fetched again, at most once an hour, and an unknown one fails.
    now["t"] = 1797336030.0
    unknown = OPENSSL["headers"]["Signature-Input"].replace("HTTP_EC_P256_KEY:1", "HTTP_EC_P256_KEY:2")
    assert check(**{"Signature-Input": unknown}) is False and check(**{"Signature-Input": unknown}) is False
    assert [path for _, path, _ in fake.calls] == ["/v2/public-key/http"]


def test_a_callback_pawapay_signed_is_trusted_and_a_forged_one_turned_away(fake):
    ref, _, checkout_id, _ = _book(fake, 15)
    fake.pay(checkout_id)
    body = json.dumps({"checkoutId": checkout_id, "status": "COMPLETED"}).encode()
    for forged in (_signed(body, key=SIGNER + 1), _signed(body, authority="fichua.example"),
                   _signed(body, path="/api/stripe/webhook"), _signed(body, created=time.time() - 3600)):
        r = guest.post("/api/pawapay/callback", content=body, headers=forged)
        assert r.status_code == 401
    assert _booking(ref)["status"] == "pending"
    r = guest.post("/api/pawapay/callback", content=body, headers=_signed(body))
    assert r.status_code == 200 and r.json() == {"received": "checkout"}
    assert _booking(ref)["status"] == "confirmed"


def test_once_pawapay_signs_its_callbacks_an_unsigned_one_is_turned_away(fake):
    fake.conf = _conf(signed=True)
    ref, _, checkout_id, _ = _book(fake, 16)  # starting a payment reads the account's configuration
    fake.pay(checkout_id)
    body = json.dumps({"checkoutId": checkout_id}).encode()
    r = guest.post("/api/pawapay/callback", content=body, headers={"Content-Type": "application/json"})
    assert r.status_code == 401 and _booking(ref)["status"] == "pending"
    r = guest.post("/api/pawapay/callback", content=body, headers=_signed(body))
    assert r.json() == {"received": "checkout"} and _booking(ref)["status"] == "confirmed"


def test_mobile_money_is_offered_within_the_accounts_own_limits(fake):
    offer, french = _offer(17), _in("fr")

    def quote():
        with db.connect() as conn:
            mobile_money.account(conn, max_age_hours=0)  # read again from PawaPay
            return mobile_money.quote(conn, offer["total_price"], "Rwanda")

    first = quote()
    assert first["networks"] == ["MTN MoMo", "Airtel Money"]
    fake.limit("AIRTEL_RWA", maxAmount=str(first["amount"] - 100))
    assert quote()["networks"] == ["MTN MoMo"]  # Airtel Money can't take that much on this account
    fake.limit("MTN_MOMO_RWA", maxAmount=str(first["amount"] - 100))
    assert quote() is None
    for client, said in ((guest, mobile_money.TOO_MUCH), (french, i18n.FR[mobile_money.TOO_MUCH])):
        r = client.post("/book", data=_form(offer, 17), headers=_from(17), follow_redirects=False)
        assert r.status_code == 422 and said in r.text
    fake.limit("MTN_MOMO_RWA", maxAmount="10000000", status="CLOSED")
    fake.limit("AIRTEL_RWA", maxAmount="10000000", status="CLOSED")
    assert quote() is None
    r = guest.post("/book", data=_form(offer, 17), headers=_from(17), follow_redirects=False)
    assert r.status_code == 422 and mobile_money.CLOSED in r.text
    assert _bookings_on(offer, 17) == 0  # nothing held for a payment that couldn't start


def test_a_configuration_read_with_another_token_is_never_used(fake):
    with db.connect() as conn:
        app_settings.put(conn, mobile_money.CONF_KEY, json.dumps(
            {"at": utcnow().isoformat(), "mode": "live", "signed": True, "limits": {}}))
    with db.connect() as conn:
        assert mobile_money.account(conn) is None  # the live account's settings never decide a sandbox payment
        assert mobile_money.callback_trusted(conn, None)
        fresh = mobile_money.account(conn, max_age_hours=mobile_money.CONF_HOURS)
    assert fresh["mode"] == "sandbox" and fresh["signed"] is False
    assert fresh["limits"]["AIRTEL_RWA"] == {"country": "RWA", "currency": "RWF", "min": 100.0, "max": 10000000.0,
                                             "status": "OPERATIONAL"}


def test_the_accounts_limits_are_read_in_both_shapes_pawapay_documents():
    def conf(operations):
        return {"countries": [{"country": "RWA", "providers": [
            {"provider": "MTN_MOMO_RWA", "currencies": [{"currency": "RWF", "operationTypes": operations}]}]}]}

    listed = conf([{"operationType": "PAYOUT", "minTransactionLimit": "1"},
                   {"operationType": "DEPOSIT", "minTransactionLimit": "100", "maxTransactionLimit": "2000000",
                    "status": "DELAYED"}])
    assert pawapay.deposit_limits(listed) == {"MTN_MOMO_RWA": {"country": "RWA", "currency": "RWF", "min": 100.0,
                                                               "max": 2000000.0, "status": "DELAYED"}}
    assert pawapay.deposit_limits(conf({"PAYOUT": {"minAmount": "1"}})) == {}
    assert pawapay.deposit_limits({"countries": "none"}) == {}


def _hold_ran_out(ref: str) -> None:
    with db.connect() as conn:
        conn.run("UPDATE bookings SET hold_expires_at = :t WHERE reference = :r",
                 {"t": utcnow() - timedelta(minutes=1), "r": ref})


def test_a_payment_after_the_hold_ran_out_still_books_a_free_room(fake):
    ref, token, checkout_id, _ = _book(fake, 18)
    fake.process(checkout_id)  # approved on the phone; the network is still confirming
    _hold_ran_out(ref)
    page = guest.get(f"/bookings/{ref}", params={"t": token}).text
    assert "still being confirmed" in page and 'data-refresh="6"' in page and "This checkout expired" not in page
    fake.pay(checkout_id)
    assert guest.post("/api/pawapay/callback", json={"checkoutId": checkout_id}).json() == {"received": "checkout"}
    b = _booking(ref)
    assert b["status"] == "confirmed" and b["payment_status"] == "paid" and not fake.refunds


def test_a_payment_after_the_room_was_taken_goes_straight_back(fake, admin):
    ref, token, checkout_id, offer = _book(fake, 19)
    room, nights = offer["room"]["id"], [date.fromisoformat(_stay(19)["check_in"]) + timedelta(days=i) for i in (0, 1)]
    with db.connect() as conn:
        for night in nights:  # one room left to sell on those nights
            conn.run("INSERT INTO rate_overrides (room_type_id, stay_date, units) VALUES (:r, :d, 1)",
                     {"r": room, "d": night})
    try:
        _hold_ran_out(ref)
        # Someone else books the room and pays by card while the mobile money payment is still on its way.
        r = guest.post("/book", data=_form(offer, 19, pay_method="card"), headers=_from(119), follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"].startswith("/pay/"), r.text[-600:]
        other, other_token = re.search(r"/pay/(FCH-\w+)\?t=(.+)", r.headers["location"]).groups()
        guest.post(f"/pay/{other}", data={"t": other_token})
        assert _booking(other)["status"] == "confirmed"

        deposit = fake.pay(checkout_id)
        guest.post("/api/pawapay/callback", json={"checkoutId": checkout_id})
        b = _booking(ref)
        assert b["status"] == "pending" and b["payment_status"] != "paid"
        sent = fake.last("refunds")
        assert sent["depositId"] == deposit and sent["refundId"] == pawapay.stable_id("late", deposit)
        assert sent["amount"] == fake.checkouts[checkout_id]["body"]["amounts"][0]["amount"]
        assert sent["currency"] == "RWF"
        page = guest.get(f"/bookings/{ref}", params={"t": token}).text
        assert "This checkout expired" in page and LATE in page
        assert i18n.FR[LATE] in _in("fr").get(f"/bookings/{ref}", params={"t": token}).text
        finance = admin.get("/admin/finance").text
        assert "Paid too late" in finance and ref in finance

        fake.refunds[sent["refundId"]]["status"] = "COMPLETED"
        assert guest.post("/api/pawapay/callback", json={"refundId": sent["refundId"]}).json() == {"received": "refund"}
        with db.connect() as conn:
            m = conn.one("SELECT status, refund_status, failure FROM mobile_checkouts WHERE id = :id", {"id": checkout_id})
            assert not conn.scalar("SELECT COUNT(*) FROM payments WHERE booking_id = :b", {"b": b["id"]})
            assert ref not in [p["reference"] for p in mobile_money.problems(conn)]
        assert m["status"] == "late" and m["refund_status"] == "done" and "sent back in full" in m["failure"]
    finally:
        with db.connect() as conn:
            for night in nights:
                conn.run("DELETE FROM rate_overrides WHERE room_type_id = :r AND stay_date = :d", {"r": room, "d": night})


def test_a_try_that_failed_on_pawapays_page_says_why_in_every_language(fake):
    ref, token, checkout_id, _ = _book(fake, 20)
    fake.fail_try(checkout_id, "PAYMENT_IN_PROGRESS")  # PawaPay's page stays open for another try
    why = mobile_money.REASONS["PAYMENT_IN_PROGRESS"]
    page = guest.get(f"/bookings/{ref}", params={"t": token}).text
    assert why in page and TRY_AGAIN in page and "Back to the payment page" in page
    for lang, table in (("fr", i18n.FR), ("zh", i18n.ZH), ("pt", i18n.PT)):
        page = _in(lang).get(f"/bookings/{ref}", params={"t": token}).text
        assert table[why] in page and table[TRY_AGAIN] in page, lang
    fake.pay(checkout_id)  # the next try went through
    guest.get(f"/pay/mobile/return/{checkout_id}")
    assert _booking(ref)["status"] == "confirmed"


def test_pawapay_out_of_reach_is_said_plainly_and_holds_no_room(fake, monkeypatch):
    offer, french = _offer(21), _in("fr")

    def trouble(url, method, path, body):
        raise urllib.error.URLError("no route to host")

    _over_the_wire(monkeypatch, fake, trouble)
    for client, said in ((guest, pawapay.UNREACHABLE), (french, i18n.FR[pawapay.UNREACHABLE])):
        r = client.post("/book", data=_form(offer, 21), headers=_from(21), follow_redirects=False)
        assert r.status_code == 422 and said in r.text
    assert _bookings_on(offer, 21) == 0
    # PawaPay's own words never reach a traveller: anything else is the plain sentence.
    assert mobile_money.say(pawapay.PawaPayError("PawaPay answered with error 500. Please try again.")) == \
        mobile_money.NO_PAGE_NOW


def test_a_refund_pawapay_turns_away_leaves_the_booking_as_it_was(fake):
    ref, token, checkout_id, _ = _book(fake, 22, refundable=True)
    fake.pay(checkout_id)
    guest.get(f"/pay/mobile/return/{checkout_id}")
    fake.refund_answer = "REJECTED"
    page = guest.post(f"/bookings/{ref}/cancel", data={"t": token}).text
    assert mobile_money.NO_REFUND in page
    b = _booking(ref)
    with db.connect() as conn:
        pay = conn.one("SELECT refund_ref, refund_status FROM payments WHERE booking_id = :b", {"b": b["id"]})
    assert b["status"] == "confirmed" and b["payment_status"] == "paid" and not pay["refund_ref"]
    french = _in("fr").post(f"/bookings/{ref}/cancel", data={"t": token}).text
    assert i18n.FR[mobile_money.NO_REFUND] in french
    fake.refund_answer = "ACCEPTED"
    r = guest.post(f"/bookings/{ref}/cancel", data={"t": token}, follow_redirects=False)
    assert r.status_code == 303 and _booking(ref)["status"] == "cancelled"
