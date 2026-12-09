"""Fichua Admin: dashboard, approvals, hotels, finance, messages, access codes, settings, Excel."""
from __future__ import annotations

import csv
import io
import re
from datetime import date, datetime
from urllib.parse import quote, urlencode

from fastapi import APIRouter, Form, Request, UploadFile
from fastapi.responses import RedirectResponse, Response

from .. import auth
from ..config import settings
from ..db import db, utcnow
from ..services import (admins, app_settings, catalog, currency, finance, importer, kinds, mobile_money, notify,
                        partners, pawapay, payments, payouts, ratelimit, taxes, totp)
from ..web import base_url, forget_rates, render

router = APIRouter(prefix="/admin")


def _me(conn, request: Request) -> dict | None:
    return admins.current(conn, auth.admin_subject(request))


def _guard(request: Request):
    with db.connect() as conn:
        if _me(conn, request) is None:
            return RedirectResponse("/admin/login", status_code=303)
    return None


def _pending_count(conn) -> int:
    return conn.scalar("SELECT COUNT(*) FROM hotels WHERE status = 'pending'") or 0


def _page(request: Request, conn, template: str, active: str, status_code: int = 200, **ctx):
    return render(request, template, status_code=status_code, active=active, pending=_pending_count(conn),
                  payments_mode=payments.provider(), mobile_mode=pawapay.mode(), whatsapp_ready=notify.whatsapp_ready(),
                  me=_me(conn, request), **ctx)


def _login_page(request: Request, conn, status_code: int = 200, error: str | None = None, email: str = ""):
    named = admins.count_active(conn) > 0
    return render(request, "admin/login.html", status_code=status_code, error=error, named=named, email=email,
                  created=request.query_params.get("created"), disabled=not named and not settings.admin_password)


@router.get("/login")
def login_form(request: Request):
    with db.connect() as conn:
        return _login_page(request, conn)


@router.post("/login")
def login(request: Request, email: str = Form(""), password: str = Form(""), code: str = Form("")):
    ip = ratelimit.client_ip(request)
    with db.connect() as conn:
        if ratelimit.blocked(conn, "admin", ip):
            return _login_page(request, conn, 429, ratelimit.MESSAGES["admin"], email)
        if admins.count_active(conn):  # named accounts only, from the first one on
            user = admins.authenticate(conn, email, password, code)
            user_id = user["id"] if user else None
            ok, error = bool(user), "Wrong email, password or code."
        else:
            user_id, ok, error = None, auth.check_password(password), "Wrong password."
        if not ok:
            ratelimit.record(conn, "admin", ip)
            return _login_page(request, conn, 401, error, email)
        ratelimit.clear(conn, "admin", ip)
    resp = RedirectResponse("/admin", status_code=303)
    resp.set_cookie(auth.COOKIE, auth.make_token(user_id), max_age=auth.TTL_SECONDS, httponly=True,
                    samesite="lax", secure=settings.is_production)
    return resp


@router.post("/logout")
def logout():
    resp = RedirectResponse("/admin/login", status_code=303)
    resp.delete_cookie(auth.COOKIE)
    return resp


# --------------------------------------------------------------------------- dashboard & Excel

def _stats(conn) -> dict:
    month = finance.report(conn, finance.FinanceFilter(period="month"))["totals"]
    live = catalog.live_hotels(conn)
    checks = kinds.checks_by_hotel(conn, [h["id"] for h in live])
    start = datetime.combine(date.today().replace(day=1), datetime.min.time())  # a timestamp, not text, for Postgres
    return {
        "questions": conn.scalar("SELECT COUNT(*) FROM enquiries WHERE created_at >= :s", {"s": start}) or 0,
        "verified": sum(1 for h in live if len(checks.get(h["id"], {})) == len(kinds.CHECKS)),
        "depth": kinds.depth(live),
        "live_hotels": conn.scalar(f"SELECT COUNT(*) FROM hotels h WHERE {catalog.LISTED}"),  # what travellers see
        "pending": _pending_count(conn),
        "rooms": conn.scalar("SELECT COALESCE(SUM(total_rooms), 0) FROM room_types rt JOIN hotels h "
                             f"ON h.id = rt.hotel_id WHERE {catalog.LISTED}"),
        "month": month,
        "payouts_due": len(finance.payouts_due(conn)),
    }


@router.get("")
def dashboard(request: Request):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        payouts.process_due(conn)
        return _page(request, conn, "admin/dashboard.html", "dashboard", stats=_stats(conn), result=None,
                     max_mb=settings.max_upload_mb)


@router.post("/upload")
async def upload(request: Request, file: UploadFile):
    if (r := _guard(request)):
        return r
    data = await file.read()
    result = importer.ImportResult()
    if not (file.filename or "").lower().endswith(".xlsx"):
        result.errors.append("Please upload an .xlsx file (Excel 2007+).")
    elif len(data) > settings.max_upload_mb * 1024 * 1024:
        result.errors.append(f"File is larger than {settings.max_upload_mb} MB. Split it into smaller files.")
    with db.connect() as conn:
        if not result.errors:
            result = importer.import_workbook(conn, data)
            if not result.ok:
                conn.raw.rollback()
        return _page(request, conn, "admin/dashboard.html", "dashboard", stats=_stats(conn), result=result,
                     filename=file.filename, max_mb=settings.max_upload_mb, status_code=200 if result.ok else 422)


@router.get("/template.xlsx")
def template(request: Request):
    if (r := _guard(request)):
        return r
    return Response(importer.template_workbook(), headers={
        "Content-Disposition": 'attachment; filename="fichua_hotel_template.xlsx"'},
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# --------------------------------------------------------------------------- approvals

@router.get("/approvals")
def approvals(request: Request):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        rows = conn.all("SELECT h.*, u.name AS owner_name, u.email AS owner_email FROM hotels h "
                        "LEFT JOIN partner_users u ON u.id = h.owner_id WHERE h.status IN ('pending', 'changes', 'draft') "
                        "ORDER BY CASE h.status WHEN 'pending' THEN 0 WHEN 'changes' THEN 1 ELSE 2 END, h.submitted_at")
        return _page(request, conn, "admin/approvals.html", "approvals", hotels=rows)


def _review_context(conn, hotel_id: str) -> dict | None:
    hotel = conn.one("SELECT h.*, u.name AS owner_name, u.email AS owner_email, u.phone AS owner_phone, "
                     "u.access_code FROM hotels h LEFT JOIN partner_users u ON u.id = h.owner_id WHERE h.id = :id",
                     {"id": hotel_id})
    if not hotel:
        return None
    hotel = catalog.hydrate_hotel(hotel, catalog.media_urls(conn, "hotel", [hotel_id]).get(hotel_id))
    # The host profile goes public once the owner ticks consent: the reviewer sees it either way.
    host = None
    if (hotel.get("host_name") or "").strip():
        host = catalog.host_profile({**hotel, "host_consent_at": hotel.get("host_consent_at") or "pending"},
                                    (catalog.media_urls(conn, "host", [hotel_id]).get(hotel_id) or [None])[0])
        host["public"] = bool(hotel.get("host_consent_at"))
    verification = kinds.verification(hotel, kinds.checks_by_hotel(conn, [hotel_id]).get(hotel_id))
    return {"hotel": hotel, "host": host, "rooms": partners.hotel_room_list(conn, hotel_id),
            "verification": verification, "today": date.today().isoformat(),
            "checks": partners.review_checks(conn, hotel), "status": partners.onboarding_status(conn, hotel),
            "default_commission": app_settings.get(conn, "commission_pct"), "policies": partners.POLICIES,
            "payout_market": pawapay.market(hotel.get("country")), "network_name": pawapay.network_name,
            # Taxes on its stays (services/taxes.py): what applies now, and what the country could add.
            "tax_rules": taxes.rules_for(hotel), "ci_classes": taxes.CI_CLASSES,
            "tax_country_rules": [r for r in taxes.RULES
                                  if r["country"] == currency.normalize_country(hotel.get("country"))],
            "auto_tax_class": taxes.ci_class({**hotel, "tax_class": None})}


@router.get("/approvals/{hotel_id}")
def approval_detail(request: Request, hotel_id: str):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        ctx = _review_context(conn, hotel_id)
        if not ctx:
            return RedirectResponse("/admin/approvals", status_code=303)
        return _page(request, conn, "admin/approval_detail.html", "approvals", decided=request.query_params.get("decided"), **ctx)


@router.post("/approvals/{hotel_id}/trust")
async def approval_trust(request: Request, hotel_id: str):
    """The kind of place, the five checks with their dates, and how the place runs (Brief 3 v3).
    Travellers see all three on the place's page, so only what Fichua saw goes here."""
    if (r := _guard(request)):
        return r
    form = await request.form()
    data = {k: form.get(k) for k in form.keys()}
    with db.connect() as conn:
        if not conn.scalar("SELECT 1 FROM hotels WHERE id = :id", {"id": hotel_id}):
            return RedirectResponse("/admin/approvals", status_code=303)
        kind = kinds.clean_kind(data.get("category"))
        also = kinds.clean_kind(data.get("category_also"))
        conn.run("UPDATE hotels SET is_demo = :demo WHERE id = :id", {"demo": data.get("is_demo") == "1", "id": hotel_id})
        conn.run("UPDATE hotels SET category = COALESCE(:c, category), category_also = :a, good_for = :g, "
                 "practice_people = :pp, practice_place = :pl, practice_money = :pm WHERE id = :id",
                 {"c": kind, "a": also if also != kind else None,
                  "g": ",".join(kinds.clean_tags(form.getlist("good_for"))) or None,
                  "pp": (data.get("practice_people") or "").strip()[:200] or None,
                  "pl": (data.get("practice_place") or "").strip()[:200] or None,
                  "pm": (data.get("practice_money") or "").strip()[:200] or None, "id": hotel_id})
        errors = kinds.save_checks(conn, hotel_id, data) + kinds.save_why(conn, hotel_id, data)
    query = {"decided": "trust"} if not errors else {"decided": "trust-errors", "why": " ".join(errors)}
    return RedirectResponse(f"/admin/approvals/{hotel_id}?{urlencode(query)}#trust", status_code=303)


def _commission(text: str) -> tuple[float | None, bool]:
    """(percentage or None for the default, True if the text isn't a valid 0-50% commission)."""
    if not text.strip():
        return None, False
    try:
        pct = float(text.replace("%", "").replace(",", ".").strip())
    except ValueError:
        return None, True
    return (pct, False) if 0 <= pct <= 50 else (None, True)


def _whatsapp_ready(conn, hotel: dict) -> bool:
    """A number travellers can message, and the WhatsApp check dated by the team."""
    if not (hotel.get("phone") or "").strip():
        return False
    return bool(conn.scalar("SELECT COUNT(*) FROM hotel_checks WHERE hotel_id = :h AND check_id = 'whatsapp'",
                            {"h": hotel["id"]}))


def _payout_details(country: str | None, network: str, phone: str) -> tuple[dict | None, str | None]:
    """The mobile money account a place's payouts go to: a network of its country and a number with its code."""
    if not network.strip() and not phone.strip():
        return {"network": None, "phone": None}, None
    m, info = pawapay.market(country), currency.country_info(country)
    if not m or not info:
        return None, "Mobile money payouts work in Rwanda, Benin and Côte d'Ivoire only."
    if network not in m["networks"]:
        return None, "Choose the mobile money network."
    digits = currency.international_phone(phone, country)
    if not digits.startswith(info["dial"]) or not 11 <= len(digits) <= 13:
        return None, f"Enter the mobile money number with its country code, e.g. +{info['dial']} …"
    return {"network": network, "phone": digits}, None


@router.post("/approvals/{hotel_id}/payout")
def approval_payout(request: Request, hotel_id: str, payout_network: str = Form(""), payout_phone: str = Form(""),
                    payout_name: str = Form("")):
    """Where this place's payouts go by mobile money. The team records it after checking it with the owner: partners
    can't change it themselves, so a stolen partner login can't redirect anyone's money."""
    if (r := _guard(request)):
        return r
    back = f"/admin/approvals/{hotel_id}"
    with db.connect() as conn:
        hotel = conn.one("SELECT id, country FROM hotels WHERE id = :id", {"id": hotel_id})
        if not hotel:
            return RedirectResponse("/admin/approvals", status_code=303)
        details, error = _payout_details(hotel["country"], payout_network.strip(), payout_phone)
        if error:
            return RedirectResponse(f"{back}?{urlencode({'decided': 'payout-error', 'why': error})}#payouts",
                                    status_code=303)
        conn.run("UPDATE hotels SET payout_network = :n, payout_phone = :p, payout_name = :name WHERE id = :id",
                 {"n": details["network"], "p": details["phone"], "id": hotel_id,
                  "name": (payout_name.strip()[:80] or None) if details["phone"] else None})
    return RedirectResponse(f"{back}?decided=payout#payouts", status_code=303)


@router.post("/approvals/{hotel_id}/taxes")
def approval_taxes(request: Request, hotel_id: str, vat_registered: str = Form(""), tax_class: str = Form("")):
    """Which taxes this place's stays carry (services/taxes.py): VAT once the team has seen its VAT registration, and in
    Côte d'Ivoire the class its night tax follows. New bookings use it; bookings already made keep their taxes."""
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        if not conn.scalar("SELECT 1 FROM hotels WHERE id = :id", {"id": hotel_id}):
            return RedirectResponse("/admin/approvals", status_code=303)
        conn.run("UPDATE hotels SET vat_registered = :v, tax_class = :c WHERE id = :id",
                 {"v": vat_registered == "1", "c": tax_class if tax_class in taxes.CI_CLASSES else None, "id": hotel_id})
    return RedirectResponse(f"/admin/approvals/{hotel_id}?decided=taxes#taxes", status_code=303)


DECISIONS = ("approve", "changes", "reject")
LIVE_ACTIONS = ("commission", "hide", "show")  # what a live hotel's page offers instead (IMP-12)


@router.post("/approvals/{hotel_id}")
def approval_decide(request: Request, hotel_id: str, action: str = Form(...), commission: str = Form(""),
                    note: str = Form("")):
    if (r := _guard(request)):
        return r
    back = f"/admin/approvals/{hotel_id}"
    with db.connect() as conn:
        hotel = conn.one("SELECT * FROM hotels WHERE id = :id", {"id": hotel_id})
        if not hotel or action not in DECISIONS + LIVE_ACTIONS:
            return RedirectResponse("/admin/approvals", status_code=303)
        live = hotel["status"] == "live"
        if (action in LIVE_ACTIONS) != live or (action == "approve" and live):
            return RedirectResponse(back, status_code=303)  # stale page: show what applies now
        pct, bad = _commission(commission)
        if bad and action in ("approve", "commission"):
            return RedirectResponse(f"{back}?decided=bad-commission", status_code=303)
        if action in LIVE_ACTIONS:
            if action == "commission":
                conn.run("UPDATE hotels SET commission_pct = :p WHERE id = :id", {"p": pct, "id": hotel_id})
            else:
                conn.run("UPDATE hotels SET is_active = :on WHERE id = :id", {"on": action == "show", "id": hotel_id})
            return RedirectResponse(f"{back}?decided={action}", status_code=303)
        if action == "approve" and not _whatsapp_ready(conn, hotel):
            # Travellers may talk to the host before booking: no place goes live without a tested WhatsApp (F18).
            return RedirectResponse(f"{back}?decided=no-whatsapp#trust", status_code=303)
        if action == "approve":
            conn.run("UPDATE hotels SET status = 'live', is_active = TRUE, approved_at = :t, commission_pct = :p, "
                     "review_note = :n WHERE id = :id", {"t": utcnow(), "p": pct, "n": note.strip(), "id": hotel_id})
            notify.hotel_decision(conn, hotel, "approved")
        elif action == "changes":
            conn.run("UPDATE hotels SET status = 'changes', is_active = FALSE, review_note = :n WHERE id = :id",
                     {"n": note.strip() or "Please review your listing.", "id": hotel_id})
            notify.hotel_decision(conn, hotel, "changes", note.strip() or "Please review your listing.")
        else:
            conn.run("UPDATE hotels SET status = 'rejected', is_active = FALSE, review_note = :n WHERE id = :id",
                     {"n": note.strip(), "id": hotel_id})
            notify.hotel_decision(conn, hotel, "rejected", note.strip())
    with db.connect() as conn:
        notify.flush(conn)
    return RedirectResponse(f"/admin/approvals/{hotel_id}?decided={action}", status_code=303)


# --------------------------------------------------------------------------- hotels

HOTEL_STATUSES = {"live": "Live", "hidden": "Hidden", "pending": "Waiting for approval",
                  "changes": "Changes requested", "draft": "Onboarding", "rejected": "Rejected"}


@router.get("/hotels")
def hotels(request: Request):
    if (r := _guard(request)):
        return r
    q = request.query_params
    f = {"q": (q.get("q") or "").strip(), "status": q.get("status") or "", "country": q.get("country") or "",
         "group": q.get("group") or ""}
    where, params = [], {}
    if f["q"]:  # name, hotel ID or city
        where.append("(LOWER(h.name) LIKE :q OR LOWER(h.id) LIKE :q OR LOWER(h.city) LIKE :q)")
        params["q"] = f"%{f['q'].lower()}%"
    if f["status"] == "live":
        where.append("h.status = 'live' AND h.is_active = TRUE")
    elif f["status"] == "hidden":
        where.append("h.status = 'live' AND h.is_active = FALSE")
    elif f["status"] in HOTEL_STATUSES:
        where.append("h.status = :status")
        params["status"] = f["status"]
    if f["country"]:
        where.append("h.country = :country")
        params["country"] = f["country"]
    if f["group"]:
        where.append("h.hotel_group = :grp")
        params["grp"] = f["group"]
    with db.connect() as conn:
        rows = conn.all(
            "SELECT h.id, h.name, h.city, h.country, h.hotel_group, h.star_rating, h.guest_rating, h.status, "
            "h.is_active, h.commission_pct, h.plan, h.manager_free_until, COUNT(rt.id) AS rooms FROM hotels h "
            "LEFT JOIN room_types rt ON rt.hotel_id = h.id "
            + (f"WHERE {' AND '.join(where)} " if where else "")
            + "GROUP BY h.id, h.name, h.city, h.country, h.hotel_group, h.star_rating, h.guest_rating, h.status, "
            "h.is_active, h.commission_pct, h.plan, h.manager_free_until ORDER BY h.country, h.city, h.name", params)
        countries = [r["country"] for r in conn.all(
            "SELECT DISTINCT country FROM hotels WHERE country IS NOT NULL AND country <> '' ORDER BY country")]
        groups = [r["hotel_group"] for r in conn.all(
            "SELECT DISTINCT hotel_group FROM hotels WHERE hotel_group IS NOT NULL AND hotel_group <> '' "
            "ORDER BY hotel_group")]
        return _page(request, conn, "admin/hotels.html", "hotels", hotels=rows, f=f, filtered=any(f.values()),
                     total=conn.scalar("SELECT COUNT(*) FROM hotels"), statuses=HOTEL_STATUSES,
                     countries=countries, groups=groups, default_commission=app_settings.get(conn, "commission_pct"))


@router.post("/hotels/{hotel_id}/toggle")
def toggle_hotel(request: Request, hotel_id: str):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        conn.run("UPDATE hotels SET is_active = NOT is_active WHERE id = :id AND status = 'live'", {"id": hotel_id})
    return RedirectResponse("/admin/hotels", status_code=303)


# --------------------------------------------------------------------------- finance & payouts

@router.get("/finance")
def finance_page(request: Request):
    if (r := _guard(request)):
        return r
    f = finance.FinanceFilter.from_query(request.query_params)
    with db.connect() as conn:
        payouts.process_due(conn)
        data = finance.report(conn, f)
        hotels_list = conn.all("SELECT id, name, country FROM hotels WHERE status = 'live' ORDER BY name")
        return _page(request, conn, "admin/finance.html", "finance", f=f, periods=finance.PERIODS,
                     hotels=hotels_list, countries=currency.MARKETS, due=finance.payouts_due(conn),
                     stripe_test=payments.is_stripe_test_mode(), problems=mobile_money.problems(conn),
                     pawapay_url=pawapay.dashboard_url(), network_name=pawapay.network_name,
                     checked=request.query_params.get("checked"), **data)


@router.post("/payouts/{payout_id}/sent")
def payout_sent(request: Request, payout_id: str, note: str = Form("")):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        payouts.mark_sent(conn, payout_id, note)
    return RedirectResponse("/admin/finance", status_code=303)


@router.post("/payouts/{payout_id}/send")
def payout_send(request: Request, payout_id: str):
    """Send a payout that waits for the team by mobile money (after a failure, or once the number is recorded)."""
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        payouts.send(conn, payout_id)
    return RedirectResponse("/admin/finance", status_code=303)


@router.post("/refunds/{payment_id}/retry")
def refund_retry(request: Request, payment_id: str):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        mobile_money.retry_refund(conn, payment_id)
    return RedirectResponse("/admin/finance", status_code=303)


@router.post("/pawapay/check")
def pawapay_check(request: Request):
    """Ask PawaPay now about every mobile money payment, refund and payout still waiting (also done daily)."""
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        done = mobile_money.sweep(conn)
    with db.connect() as conn:
        notify.flush(conn)
    return RedirectResponse(f"/admin/finance?checked={sum(done.values())}", status_code=303)


@router.post("/payouts/run")
def payouts_run(request: Request):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        payouts.process_due(conn)
    return RedirectResponse("/admin/finance", status_code=303)


# --------------------------------------------------------------------------- taxes paid to the authorities

@router.get("/taxes")
def taxes_page(request: Request):
    """The taxes Fichua collected and owes, by tax, month and place, each with its due date and the form to record the
    payment to the authority (services/taxes.py). Recording it marks every booking's line paid: travellers see it."""
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        return _page(request, conn, "admin/taxes.html", "taxes", owed=taxes.owed(conn), test=taxes.test_summary(conn),
                     paid=taxes.remittances(conn), rules=taxes.RULES, ci_classes=taxes.CI_CLASSES,
                     today=date.today().isoformat(), done=request.query_params.get("done"),
                     error=request.query_params.get("error"))


@router.post("/taxes/pay")
def taxes_pay(request: Request, rule_id: str = Form(...), period: str = Form(...), hotel_id: str = Form(...),
              paid_on: str = Form(""), reference: str = Form(""), note: str = Form("")):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        me = _me(conn, request) or {}
        error = taxes.record_payment(conn, rule_id, period, hotel_id, paid_on, reference, note,
                                     by=me.get("email") or me.get("name"))
    rule = taxes.BY_ID.get(rule_id)
    query = {"error": error} if error else {  # "Tourism tax, Dec 2026" (a recorded period is always YYYY-MM)
        "done": f"{rule['name']['en'] if rule else rule_id}, {date.fromisoformat(period + '-01'):%b %Y}"}
    return RedirectResponse(f"/admin/taxes?{urlencode(query)}", status_code=303)


@router.get("/taxes/export.csv")
def taxes_export(request: Request, rule: str, period: str, hotel: str):
    """The bookings behind one tax, month and place, for the declaration to the authority."""
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        rows = taxes.export_rows(conn, rule, period, hotel)
    out = io.StringIO()
    sheet = csv.writer(out)
    sheet.writerow(["Fichua reference", "Paid by the traveller", "Check-in", "Check-out", "Nights", "Rooms",
                    "Price before taxes (USD)", "Tax (USD)", "Tax (local)", "Currency", "Status", "Note"])
    for row in rows:
        sheet.writerow([row["reference"], str(row["paid_at"] or "")[:19], row["check_in"], row["check_out"],
                        row["nights"], row["rooms"], row["room_total"], row["amount"], row["local_amount"],
                        row["local_currency"], row["status"], row["note"] or ""])
    name = re.sub(r"[^A-Za-z0-9-]", "", f"fichua-{rule}-{period}-{hotel}")
    return Response(out.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{name}.csv"'})


# --------------------------------------------------------------------------- messages

@router.get("/messages")
def messages(request: Request):
    if (r := _guard(request)):
        return r
    role = request.query_params.get("role") or ""
    with db.connect() as conn:
        sql = "SELECT m.*, h.name AS hotel_name FROM messages m LEFT JOIN hotels h ON h.id = m.hotel_id"
        params = {}
        if role in ("guest", "hotel", "admin"):
            sql += " WHERE m.role = :role"
            params["role"] = role
        rows = conn.all(sql + " ORDER BY m.created_at DESC LIMIT 200", params)
        return _page(request, conn, "admin/messages.html", "messages", rows=rows, role=role,
                     admin_whatsapp=app_settings.get(conn, "admin_whatsapp"))


@router.post("/messages/retry")
def messages_retry(request: Request):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        conn.run("UPDATE messages SET status = 'queued' WHERE status IN ('failed', 'not_sent')")
        notify.flush(conn, limit=50)
    return RedirectResponse("/admin/messages", status_code=303)


# --------------------------------------------------------------------------- access codes

def _with_invites(request: Request, rows: list[dict]) -> list[dict]:
    """Each code's partner link, and a WhatsApp link that opens a chat with the invite written (IMP-15)."""
    base, today = base_url(request), date.today().isoformat()
    for c in rows:
        c["invite_url"] = f"{base}/partners?{urlencode({'code': c['code']})}"
        c["whatsapp_url"] = "https://wa.me/?" + urlencode(
            {"text": partners.invite_text(c["code"], c["invite_url"])}, quote_via=quote)
        c["can_share"] = bool(c["is_active"]) and c["uses"] < c["max_uses"] and not (
            c["expires_on"] and c["expires_on"] < today)
    return rows


@router.get("/codes")
def codes(request: Request):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        rows = _with_invites(request, conn.all("SELECT * FROM access_codes ORDER BY created_at DESC"))
        return _page(request, conn, "admin/codes.html", "codes", codes=rows, error=None, created=request.query_params.get("created"))


@router.post("/codes")
def codes_create(request: Request, code: str = Form(""), plan: str = Form("manager"), free_until: str = Form(""),
                 max_uses: str = Form("1"), expires_on: str = Form(""), note: str = Form("")):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        try:
            created = partners.create_code(
                conn, code=code, plan=plan, max_uses=int(max_uses or 1), note=note,
                free_until=date.fromisoformat(free_until) if free_until else None,
                expires_on=date.fromisoformat(expires_on) if expires_on else None)
        except (partners.PartnerError, ValueError) as exc:
            conn.raw.rollback()
            rows = _with_invites(request, conn.all("SELECT * FROM access_codes ORDER BY created_at DESC"))
            return _page(request, conn, "admin/codes.html", "codes", status_code=422, codes=rows, created=None,
                         error=str(exc) if isinstance(exc, partners.PartnerError) else "Check the dates and number of uses.")
    return RedirectResponse(f"/admin/codes?created={created}", status_code=303)


@router.post("/codes/{code}/toggle")
def codes_toggle(request: Request, code: str):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        conn.run("UPDATE access_codes SET is_active = NOT is_active WHERE code = :c", {"c": code})
    return RedirectResponse("/admin/codes", status_code=303)


# --------------------------------------------------------------------------- settings

@router.get("/settings")
def settings_page(request: Request):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        return _page(request, conn, "admin/settings.html", "settings", values=app_settings.all_settings(conn),
                     timings=app_settings.PAYOUT_TIMINGS, saved=request.query_params.get("saved"), errors=[])


@router.post("/settings")
async def settings_save(request: Request):
    if (r := _guard(request)):
        return r
    form = await request.form()
    errors = []
    # key: (label, lowest, highest, unit) — the label and unit make the error read like the form.
    numeric = {"commission_pct": ("Default commission", 0, 50, "%"),
               "payout_delay_hours": ("Hours after check-in", 0, 720, " hours"),
               "rate_RWF": ("The Rwandan franc rate", 1, 100000, ""),
               "rate_XOF": ("The CFA franc rate", 1, 100000, ""),
               "manager_fee_usd": ("The Hotel Manager fee", 0, 10000, " USD"),
               "hold_minutes": ("The room hold", 10, 120, " minutes")}
    with db.connect() as conn:
        for key, (label, lo, hi, unit) in numeric.items():
            raw = (form.get(key) or "").replace(",", "").strip()
            try:
                value = float(raw)
                if not lo <= value <= hi:
                    raise ValueError
                app_settings.put(conn, key, f"{value:g}")
            except ValueError:
                errors.append(f"{label} must be between {lo}{unit} and {hi}{unit}.")
        timing = form.get("payout_timing")
        if timing in app_settings.PAYOUT_TIMINGS:
            app_settings.put(conn, "payout_timing", timing)
        app_settings.put(conn, "admin_whatsapp", (form.get("admin_whatsapp") or "").strip())
        email = (form.get("contact_email") or "").strip()
        if email and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            errors.append("Enter the contact email like name@company.com.")
        app_settings.put(conn, "contact_email", email[:160])
        app_settings.put(conn, "company_name", (form.get("company_name") or "").strip()[:120] or "Fichua")
        app_settings.put(conn, "company_address", (form.get("company_address") or "").strip()[:200])
        if errors:
            conn.raw.rollback()
            return _page(request, conn, "admin/settings.html", "settings", status_code=422, errors=errors,
                         values={**app_settings.all_settings(conn), **{k: form.get(k) for k in form.keys()}},
                         timings=app_settings.PAYOUT_TIMINGS, saved=None)
    forget_rates()
    return RedirectResponse("/admin/settings?saved=1", status_code=303)


@router.post("/partners/{hotel_id}/password")
def reset_partner_password(request: Request, hotel_id: str, password: str = Form("")):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        owner = conn.scalar("SELECT owner_id FROM hotels WHERE id = :id", {"id": hotel_id})
        if owner and len(password) >= 8:
            partners.set_password(conn, owner, password)
    return RedirectResponse(f"/admin/approvals/{hotel_id}?decided=password", status_code=303)


# --------------------------------------------------------------------------- team (named admins, two-step login)

def _team(request: Request, conn, status_code: int = 200, errors: list | None = None, setup: dict | None = None,
          form: dict | None = None):
    return _page(request, conn, "admin/team.html", "team", status_code=status_code, users=admins.all_users(conn),
                 errors=errors or [], setup=setup, form=form or {}, done=request.query_params.get("done"))


@router.get("/team")
def team_page(request: Request):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        return _team(request, conn)


@router.post("/team/add")
def team_add(request: Request, name: str = Form(""), email: str = Form(""), password: str = Form("")):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        me = _me(conn, request)
        try:
            admins.create(conn, name, email, password)
        except admins.AdminError as exc:
            conn.raw.rollback()
            return _team(request, conn, 422, [str(exc)], form={"name": name, "email": email})
    if me and me.get("shared"):  # the shared password is now closed: sign in with the new account
        resp = RedirectResponse("/admin/login?created=1", status_code=303)
        resp.delete_cookie(auth.COOKIE)
        return resp
    return RedirectResponse("/admin/team?done=added", status_code=303)


@router.post("/team/{user_id}/toggle")
def team_toggle(request: Request, user_id: str):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        me, user = _me(conn, request), admins.get(conn, user_id)
        if not user or me.get("shared"):
            return RedirectResponse("/admin/team", status_code=303)
        try:
            admins.set_active(conn, me, user_id, not user["is_active"])
        except admins.AdminError as exc:
            return _team(request, conn, 422, [str(exc)])
    return RedirectResponse("/admin/team?done=updated", status_code=303)


@router.post("/team/password")
def team_password(request: Request, current: str = Form(""), new: str = Form("")):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        me = _me(conn, request)
        if me.get("shared"):
            return RedirectResponse("/admin/team", status_code=303)
        try:
            admins.change_password(conn, me, current, new)
        except admins.AdminError as exc:
            return _team(request, conn, 422, [str(exc)])
    return RedirectResponse("/admin/team?done=password", status_code=303)


@router.post("/team/two-step/start")
def two_step_start(request: Request):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        me = _me(conn, request)
        if me.get("shared"):
            return RedirectResponse("/admin/team", status_code=303)
        secret = admins.start_two_step(conn, me)
        return _team(request, conn, setup={"key": totp.grouped(secret), "uri": totp.setup_uri(secret, me["email"])})


@router.post("/team/two-step/confirm")
def two_step_confirm(request: Request, code: str = Form("")):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        me = _me(conn, request)
        try:
            admins.confirm_two_step(conn, me, code)
        except admins.AdminError as exc:
            pending = me.get("totp_pending")
            setup = {"key": totp.grouped(pending), "uri": totp.setup_uri(pending, me["email"])} if pending else None
            return _team(request, conn, 422, [str(exc)], setup=setup)
    return RedirectResponse("/admin/team?done=two-step-on", status_code=303)


@router.post("/team/two-step/stop")
def two_step_stop(request: Request, code: str = Form("")):
    if (r := _guard(request)):
        return r
    with db.connect() as conn:
        me = _me(conn, request)
        try:
            admins.stop_two_step(conn, me, code)
        except admins.AdminError as exc:
            return _team(request, conn, 422, [str(exc)])
    return RedirectResponse("/admin/team?done=two-step-off", status_code=303)
