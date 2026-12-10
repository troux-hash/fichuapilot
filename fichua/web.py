"""Shared template setup and view helpers (filters, query-string builders, asset URLs)."""
from __future__ import annotations

import os
import re
import time
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote, urlencode

from fastapi import Request
from fastapi.templating import Jinja2Templates

from . import i18n
from .config import settings
from .services import analytics, currency, kinds, mailer, pawapay, payments, seo, taxes

templates = Jinja2Templates(directory=str(Path(__file__).with_name("templates")))

CURRENCY_SYMBOLS = {"USD": "$", "EUR": "€", "GBP": "£", "RWF": "RWF ", "XOF": "FCFA "}


def money(value, currency_code: str = "USD", decimals: bool = False) -> str:
    code = currency_code or "USD"
    if code == "USD":
        return currency.usd(value, decimals)
    symbol = CURRENCY_SYMBOLS.get(code, f"{code} ")
    amount = float(value or 0)
    return f"{symbol}{amount:,.2f}" if decimals else f"{symbol}{amount:,.0f}"


def nice_date(value, fmt: str = "%a %d %b") -> str:
    if not value:
        return ""
    if isinstance(value, str):
        value = datetime.fromisoformat(value) if "T" in value or " " in value else date.fromisoformat(value)
    return value.strftime(fmt.replace("%d", str(value.day)))  # "Fri 4 Dec", not "Fri 04 Dec"


_WIDTH = re.compile(r"([?&])w=\d+")


def card_img(url: str | None) -> str | None:
    """A smaller copy of a photo (about 800 px) for cards and thumbnails, to save phone data.

    Partner photos have an 800 px version saved at upload (`/media/<id>?size=card`); Unsplash
    resizes on request. Anything else is returned as it is.
    """
    if not url:
        return url
    if url.startswith("/media/"):
        return f"{url}{'&' if '?' in url else '?'}size=card"
    if "images.unsplash.com" in url:
        return _WIDTH.sub(r"\1w=800", url) if _WIDTH.search(url) else f"{url}{'&' if '?' in url else '?'}w=800"
    return url


def qs(params: dict, **overrides) -> str:
    """Build a query string, dropping empty values; lists become repeated keys."""
    merged = {**params, **overrides}
    items = []
    for k, v in merged.items():
        if v in (None, "", False, []):
            continue
        if isinstance(v, (list, tuple)):
            items.extend((k, x) for x in v)
        else:
            items.append((k, v))
    return urlencode(items)


# Exchange rates change rarely; cache them briefly instead of querying on every price.
_rates: dict = {"at": 0.0, "values": {}}


def rates() -> dict[str, str]:
    if time.time() - _rates["at"] > 60:
        from .db import db
        from .services import app_settings
        with db.connect() as conn:
            _rates["values"] = app_settings.all_settings(conn)
        _rates["at"] = time.time()
    return _rates["values"]


def forget_rates() -> None:
    _rates["at"] = 0.0
    _hosts["at"] = 0.0


# How many hosts have a public page, for the Connect pillar (cached like the rates).
_hosts: dict = {"at": 0.0, "n": 0}


def hosts_shown() -> int:
    """Every page's header asks, so a database hiccup hides Connect for a minute instead of breaking the page
    (the error page itself wears this header)."""
    if time.time() - _hosts["at"] > 60:
        from .db import db
        from .services import destinations
        try:
            with db.connect() as conn:
                _hosts["n"] = destinations.count_hosts(conn)
        except Exception:
            _hosts["n"] = 0
        _hosts["at"] = time.time()
    return _hosts["n"]


def local(amount, country) -> str:
    return currency.local_text(amount, country, rates())


def base_url(request: Request) -> str:
    if settings.public_url:
        return settings.public_url
    proto = request.headers.get("x-forwarded-proto", request.url.scheme)
    host = request.headers.get("x-forwarded-host") or request.headers.get("host") or request.url.netloc
    return f"{proto}://{host}"


STATIC_DIR = Path(__file__).resolve().parent.parent / "public"
_DEPLOY_ID = (os.getenv("VERCEL_GIT_COMMIT_SHA") or "")[:8]


def asset(path: str) -> str:
    """Cache-busted static URL: file mtime locally, commit SHA on Vercel."""
    file = STATIC_DIR / path.lstrip("/")
    version = _DEPLOY_ID or (str(int(file.stat().st_mtime)) if file.exists() else "1")
    return f"{path}?v={version}"


# "Built at MIT" trust section. Official logo files go in public/static/img/trust/ (only with
# permission; see docs/BRAND_ASSETS.md). Without a file, the name is shown as text.
TRUST_PARTNERS = [
    {"key": "mit", "name": "MIT", "full": "Massachusetts Institute of Technology", "href": "https://www.mit.edu"},
    {"key": "mit-sandbox", "name": "MIT Sandbox", "full": "MIT Sandbox Innovation Fund", "href": "https://sandbox.mit.edu"},
    {"key": "kuo-sharper", "name": "MIT Kuo Sharper Center", "full": "MIT Kuo Sharper Center for Prosperity and Entrepreneurship",
     "href": "https://kuosharper.mit.edu"},
]
TRUST_LOGO_EXTS = ("svg", "png", "webp")


def trust_partners() -> list[dict]:
    """`<key>.svg|png|webp` shows on a white plate; `<key>-white.<ext>` (a reversed logo) on a dark plate."""
    folder = STATIC_DIR / "static" / "img" / "trust"
    out = []
    for p in TRUST_PARTNERS:
        logo, plate = None, "light"
        if not settings.mit_logos_approved:  # words only until MIT's written OK is on file (design review F02)
            out.append({**p, "logo": None, "plate": plate})
            continue
        for name, tone in ((p["key"], "light"), (f"{p['key']}-white", "dark")):
            ext = next((e for e in TRUST_LOGO_EXTS if (folder / f"{name}.{e}").exists()), None)
            if ext:
                logo, plate = asset(f"/static/img/trust/{name}.{ext}"), tone
                break
        out.append({**p, "logo": logo, "plate": plate})
    return out


def local_price(amount, country) -> str:
    """'≈ 232,000 RWF' beside a dollar price, with French spacing in French."""
    found = currency.local_amount(amount, country, rates())
    if not found:
        return ""
    value, code = found
    return f"≈ {i18n.number(value)} {code}"


def local_money(amount, code: str | None) -> str:
    """An exact amount in francs, as mobile money charges it, in the page's number style: '168,200 RWF', or
    '82 500 FCFA' in French. `code` is the ISO currency (XOF is written FCFA). A no-break space keeps the figure and
    its currency on one line, as local_price does."""
    return f"{i18n.number(amount)} {'FCFA' if code == 'XOF' else code}"


def money_pair(amount, country) -> dict:
    """A price as two lines: the traveller's own currency first when they are in the place's country (design
    review F19, for local travellers), else dollars first with the local amount beside it."""
    usd = i18n.money(amount)
    found = currency.local_amount(amount, country, rates()) if amount is not None else None
    if not found:
        return {"main": usd, "sub": "", "local_first": False}
    value, code = found
    local = f"{i18n.number(value)} {code}"
    info = currency.country_info(country)
    if info and i18n.visitor() == info["iso"]:
        return {"main": local, "sub": usd, "local_first": True}
    return {"main": usd, "sub": "≈ " + local, "local_first": False}


def img_srcset(url: str | None, card: bool = True) -> str:
    """Smaller copies for phones (design review F27). Cards never load more than 800 px; the first photo of a
    place may use the full 1,600 px upload on large screens. Unsplash resizes on request."""
    if not url:
        return ""
    if url.startswith("/media/"):
        base = url.split("?")[0]
        return "" if card else f"{base}?size=card 800w, {base} 1600w"
    if "images.unsplash.com" in url:
        def at(width: int) -> str:
            return _WIDTH.sub(rf"\g<1>w={width}", url) if _WIDTH.search(url) else f"{url}{'&' if '?' in url else '?'}w={width}"
        return ", ".join(f"{at(w)} {w}w" for w in ((400, 800) if card else (800, 1200, 1600)))
    return ""


def is_pilot() -> bool:
    """Payments are tests (no Stripe key, or a test key): pages that take or confirm a booking say so (F03)."""
    return not payments.is_live()


def money_split(total, commission_pct, taxes=0) -> dict:
    """Where the traveller's money goes (Brief 3 v3): what the host receives, the taxes Fichua pays to the authorities
    (services/taxes.py) and Fichua's fee. The fee comes out of the host's price (`total - taxes`), never the taxes.
    The *_share figures are parts of the total, for the bars; without a total they follow the host's price alone."""
    pct = float(commission_pct if commission_pct is not None else 7)
    if not total:
        return {"pct": pct, "host_pct": round(100 - pct, 2), "total": total, "fee": None, "host": None, "taxes": 0,
                "room": None, "host_share": round(100 - pct, 2), "tax_share": 0, "fee_share": pct}
    total = float(total)
    tax = round(float(taxes or 0), 2)
    room = round(total - tax, 2)
    fee = round(room * pct / 100, 2)
    host = round(room - fee, 2)
    return {"pct": pct, "host_pct": round(100 - pct, 2), "total": total, "fee": fee, "host": host, "taxes": tax,
            "room": room, "host_share": round(host / total * 100, 2), "tax_share": round(tax / total * 100, 2),
            "fee_share": round(fee / total * 100, 2)}


def tax_name(line: dict) -> str:
    """A tax's name in the page's language ('Tourism tax', 'Taxe touristique'), from its rule in services/taxes.py."""
    rule = taxes.BY_ID.get(line.get("rule_id") or line.get("id"))
    return i18n.pick(rule["name"]) if rule else (line.get("name") or "")


def tax_authority(line: dict) -> str:
    """Who Fichua pays the tax to, in the page's language."""
    rule = taxes.BY_ID.get(line.get("rule_id") or line.get("id"))
    return i18n.pick(rule["authority"]) if rule else (line.get("authority") or "")


def tax_basis(line: dict) -> str:
    """How a stay's tax is worked out: '3% of the price before taxes', '1,500 FCFA a room a night'."""
    if line.get("rate") is not None:
        return i18n.t("{rate} of the price before taxes", rate=i18n.pct(float(line["rate"])))
    if line.get("unit_local"):
        return i18n.t("{amount} a room a night", amount=local_money(float(line["unit_local"]), line.get("local_currency")))
    return i18n.t("by each night’s price")


def help_link() -> str | None:
    """Fichua's own team on WhatsApp, for "Talk to our team" on /help: from Settings (cached like the rates), or None
    while no number is set."""
    number = currency.international_phone(rates().get("admin_whatsapp"), None)
    if not number:
        return None
    return f"https://wa.me/{number}?" + urlencode({"text": i18n.t("Hello Fichua, I have a question.")}, quote_via=quote)


def here(request: Request) -> str:
    """This page's path and query without ?lang=, for the language switch to come back to."""
    items = [(k, v) for k, v in request.query_params.multi_items() if k != "lang"]
    return request.url.path + (("?" + urlencode(items)) if items else "")


def lang_href(request: Request, code: str) -> str:
    """This page in another language, for the language menu (10 Dec 2026): its own address with ?lang=, which shows the
    page in that language and remembers the choice (render), so the switch needs no redirect and crawlers reach every
    language's address from any page. The English-only portals go through /lang/, which remembers the choice."""
    page = here(request)
    if request.url.path.startswith(i18n.ENGLISH_PATHS):
        return f"/lang/{code}?" + urlencode({"next": page})
    return f"{page}{'&' if '?' in page else '?'}lang={code}"


templates.env.globals["here"] = here
templates.env.globals["lang_href"] = lang_href
templates.env.globals["help_link"] = help_link
templates.env.globals["hosts_shown"] = hosts_shown
templates.env.globals["email_ready"] = mailer.configured
templates.env.globals["mobile_money_on"] = pawapay.configured
templates.env.globals["analytics_on"] = analytics.configured
templates.env.globals["analytics_id"] = analytics.for_request
templates.env.globals["base_url"] = base_url
templates.env.globals["asset"] = asset
templates.env.globals["trust_partners"] = trust_partners
templates.env.globals.update(
    t=i18n.t, tn=i18n.tn, pick=i18n.pick, fdate=i18n.fdate, frange=i18n.frange, price=i18n.money,
    number=i18n.number, pct=i18n.pct, join_words=i18n.join, local_price=local_price, local_money=local_money,
    money_split=money_split, tax_name=tax_name, tax_authority=tax_authority, tax_basis=tax_basis,
    money_pair=money_pair, img_srcset=img_srcset, is_pilot=is_pilot,
    kinds=kinds, KINDS=kinds.KINDS, TAGS=kinds.TAGS,
    langs=i18n.LANGS, lang_names=i18n.NAMES, lang_short=i18n.SHORT, html_langs=i18n.HTML_LANG,
    kind_name=lambda k: kinds.kind_name(k, i18n.current()), tag_name=lambda tg: kinds.tag_name(tg, i18n.current()))
templates.env.filters["money"] = money
templates.env.filters["usd"] = currency.usd
templates.env.filters["local"] = local
templates.env.filters["nice_date"] = nice_date
templates.env.filters["card_img"] = card_img
templates.env.globals["qs"] = qs
templates.env.globals["app_name"] = settings.app_name


def structured_data(request: Request, base: str, context: dict) -> list[dict]:
    """schema.org data for search engines and AI assistants (10 Dec 2026): who Fichua is on the home page, the way down
    to every other page that has a place in the site, and what a list page lists. A route gives its own `trail` (the
    steps after the home page) and `listed` (the (name, path) of what it shows); pages one step down get their step
    from seo.SECTIONS. Places add their own description (pages/hotel.html), and Help its answers (pages/help.html)."""
    path = request.url.path
    if not seo.indexed(path):
        return []
    lang = context["lang"]
    data = []
    if path == "/":
        data.append(seo.site(base, i18n.t(
            "Book small, independent hotels and lodges in Rwanda, Benin and Côte d’Ivoire. Talk to your host on "
            "WhatsApp, pay securely, see every fee."), i18n.t("Our currency is trust.")))
    trail = context.get("trail") or seo.section(path)
    if trail:
        data.append(seo.breadcrumbs(base, lang, trail))
    if context.get("listed"):
        data.append(seo.item_list(base, lang, context["listed"]))
    return data


def render(request: Request, name: str, status_code: int = 200, **context):
    # Templates render right here, so every t() in them (and in their macros) sees this page's language.
    context["lang"] = i18n.use(context.get("lang") or i18n.lang_of(request))
    # Where the visitor is (Vercel's own header; ?visitor=RW to try it locally): prices in their currency first.
    i18n.set_visitor(request.headers.get("x-vercel-ip-country") or request.query_params.get("visitor"))
    if status_code == 200:  # for search engines and AI assistants: one address per page and language (9 Dec 2026)
        base = base_url(request)
        context.setdefault("seo_links", seo.head_links(request, base, context["lang"], context.get("canonical")))
        context.setdefault("structured_data", structured_data(request, base, context))
    response = templates.TemplateResponse(request, name, context, status_code=status_code)
    asked = request.query_params.get("lang")
    if asked == context["lang"] and asked != request.cookies.get("lang"):
        # A language in the address (a search result's ?lang=fr) carries on to the next page, like the switch.
        response.set_cookie("lang", asked, max_age=365 * 86400, samesite="lax")
    # The page's language, and, where the visitor's cookie or browser chose it, that the same address differs by visitor,
    # so no cache hands one visitor's language to another (10 Dec 2026).
    response.headers["Content-Language"] = i18n.HTML_LANG[context["lang"]]
    if not i18n.from_address(request):
        response.headers["Vary"] = "Accept-Language, Cookie"
    return response
