"""JSON API, Stripe webhook, PawaPay callbacks and the daily payouts job."""
from __future__ import annotations

import json
import urllib.parse

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from ..config import settings
from ..db import db
from ..services import bookings, catalog, dates, indexnow, mobile_money, notify, pawapay, payments, payouts
from ..services.search import Filters, search

router = APIRouter(prefix="/api")


@router.get("/health")
def health():
    with db.connect() as conn:
        conn.scalar("SELECT 1")
    return {"status": "ok", "database": db.dialect, "payments": payments.provider(),
            "mobile_money": pawapay.mode(), "whatsapp": "connected" if notify.whatsapp_ready() else "not connected"}


@router.get("/destinations")
def destinations():
    with db.connect() as conn:
        return catalog.destinations(conn)


@router.get("/search")
def api_search(request: Request):
    q = request.query_params
    stay = dates.parse_stay(q.get("check_in"), q.get("check_out"), q.get("guests"), q.get("rooms"))
    with db.connect() as conn:
        data = search(conn, stay, q.get("destination") or None, Filters.from_query(q))
    # total_price is what the traveller pays; room_total the host's price before the taxes listed (services/taxes.py).
    results = [{"hotel": catalog.public_hotel(o["hotel"]), "room": catalog.public_room(o["room"]),
                "total_price": o["total_price"], "room_total": o["room_total"], "tax_total": o["tax_total"],
                "taxes": [{k: line[k] for k in ("rule_id", "name", "authority", "rate", "unit_local", "amount",
                                                  "local_amount", "local_currency")} for line in o["taxes"]],
                "per_night": o["per_night"], "rooms_left": o["rooms_left"], "rooms": stay.rooms}
               for o in data["results"]]
    return {"stay": {**stay.as_params(), "rooms": stay.rooms, "nights": stay.nights}, "results": results,
            "facets": data["facets"]}


@router.post("/stripe/webhook")
async def stripe_webhook(request: Request):
    payload = await request.body()
    if not payments.verify_webhook(payload, request.headers.get("stripe-signature", ""),
                                   settings.stripe_webhook_secret):
        return JSONResponse({"error": "bad signature"}, status_code=400)
    event = json.loads(payload)
    if event.get("type") in ("checkout.session.completed", "checkout.session.async_payment_succeeded"):
        session = event["data"]["object"]
        if session.get("payment_status") == "paid" and session.get("client_reference_id"):
            with db.connect() as conn:
                bookings.confirm_payment(conn, session["client_reference_id"], provider="stripe",
                                         provider_ref=session.get("payment_intent") or session.get("id"))
            with db.connect() as conn:
                notify.flush(conn)
    return {"received": True}


@router.post("/pawapay/callback")
async def pawapay_callback(request: Request):
    """PawaPay's callbacks for checkouts, deposits, refunds and payouts: one address for all four in its dashboard.
    A signed callback must carry PawaPay's valid signature, and once the account signs its callbacks every one must
    (401 otherwise). Only the payment's id is read; Fichua then asks PawaPay with its own token what happened, so a
    made-up callback changes nothing. A 503 makes PawaPay send it again later."""
    body = await request.body()
    try:
        payload = json.loads(body or b"{}")
    except ValueError:
        return JSONResponse({"error": "not JSON"}, status_code=400)
    if not isinstance(payload, dict):
        return JSONResponse({"error": "not a payment"}, status_code=400)
    if not pawapay.configured():
        return {"received": "ignored"}
    # The address PawaPay signed is the callback URL set in its dashboard: fichua.co, as the request also says.
    hosts = [urllib.parse.urlsplit(settings.public_url).netloc, request.headers.get("host", ""),
             request.headers.get("x-forwarded-host", "")]
    signed = pawapay.signature_ok(method=request.method, authorities=hosts, path=request.url.path,
                                  query=request.url.query, headers=request.headers, body=body)
    try:
        with db.connect() as conn:
            if not mobile_money.callback_trusted(conn, signed):
                print(f"PawaPay callback turned away: {'bad' if signed is False else 'no'} signature")
                return JSONResponse({"error": "signature missing or wrong"}, status_code=401)
            kind = mobile_money.handle_callback(conn, payload)
    except pawapay.PawaPayError:
        return JSONResponse({"error": "could not check with PawaPay, try again"}, status_code=503)
    with db.connect() as conn:
        notify.flush(conn)
    return {"received": kind}


@router.get("/cron/payouts")
def cron_payouts(request: Request):
    """Called daily by Vercel Cron (Authorization: Bearer CRON_SECRET). Also tells IndexNow about any public page that
    changed without it hearing (services/indexnow.py)."""
    if settings.cron_secret and request.headers.get("authorization") != f"Bearer {settings.cron_secret}":
        return JSONResponse({"error": "unauthorized"}, status_code=401)
    with db.connect() as conn:
        checked = mobile_money.sweep(conn)  # mobile money whose callback never came
    with db.connect() as conn:
        released = payouts.process_due(conn)
        sent = notify.flush(conn)
    return {"payouts_released": released, "messages_sent": sent, "mobile_money_checked": checked,
            "indexnow_sent": indexnow.sync()}
