"""Mobile money through PawaPay (8 Dec 2026), against a fake of PawaPay's API v2: pay in the place's currency on
PawaPay's page, confirmations only from what PawaPay says when asked, refunds to the wallet that paid, and payouts to
the host's mobile money number."""
import dataclasses
import io
import json
import re
import urllib.error
import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from fichua.db import db
from fichua.main import app
from fichua.services import mobile_money, pawapay, payments, payouts

guest = TestClient(app)
START = date.today() + timedelta(days=70)  # clear of the dates other test files book
REAL_REQUEST = pawapay._request  # the fixture swaps it for the fake; some tests put it back


class FakePawaPay:
    """PawaPay's sandbox, in memory: what Fichua sent, and what PawaPay answers when asked."""

    def __init__(self):
        self.checkouts, self.refunds, self.payouts, self.calls = {}, {}, {}, []
        self.reject_payer = False
        self.payout_answer = "ACCEPTED"

    def __call__(self, method, path, body=None):
        self.calls.append((method, path, body))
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
            answer = "ACCEPTED" if kind == "refunds" else self.payout_answer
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

    def last(self, kind):
        return [body for method, path, body in self.calls if method == "POST" and path == f"/v2/{kind}"][-1]


@pytest.fixture
def fake(monkeypatch):
    api = FakePawaPay()
    monkeypatch.setattr(pawapay, "settings", dataclasses.replace(
        pawapay.settings, pawapay_api_token="sandbox-test-token", pawapay_environment="sandbox"))
    monkeypatch.setattr(pawapay, "_request", api)
    return api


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


def _book(fake, n: int, destination="Kigali", phone="+250 788 000 111", refundable=False):
    """Books by mobile money; returns the reference, token, Fichua's checkout id and the offer booked."""
    offer = _offer(n, destination, refundable)
    form ={"room": offer["room"]["id"], **_stay(n), "guests": 2, "guest_name": "Ada Lovelace",
            "guest_email": "ada@example.com", "guest_phone": phone, "guest_language": "en",
            "pay_method": "mobile_money"}
    r = guest.post("/book", data=form, follow_redirects=False)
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
