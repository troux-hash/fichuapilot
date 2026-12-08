"""Taxes on stays (8 Dec 2026). Every tax due on a stay in Rwanda, Benin and Côte d'Ivoire is added to the host's price,
shown to the traveller line by line before they pay, collected with the payment, and paid by Fichua directly to the
authority named: hosts never have to pass it on, and travellers can see when it was paid.

The host's price is before taxes, and Fichua's fee is taken from that price only, never from the taxes. The rules live
here, in code, each with its law and the source it was checked against, so a change of rate is a reviewed change.
docs/TAXES.md lists what a tax adviser must confirm before real money moves (Gate 0).

Each booking keeps its own lines (table booking_taxes) as the traveller saw them: pending until paid, then due (or test,
when no real money was taken), then paid once the team records the payment to the authority (table tax_remittances).
"""
from __future__ import annotations

import uuid
from datetime import date

from ..db import Connection, utcnow
from .currency import country_info, normalize_country

CHECKED_ON = date(2026, 12, 8)

# Côte d'Ivoire's night tax depends on the place's class: hotels by their stars, furnished residences ("résidences
# meublées", Fichua's apartments) by the size of their town. The team sets a place's class on its review page; until
# then hotels follow the stars they list and apartments count as residences in a town of over 20,000 people.
CI_CLASSES: dict[str, dict] = {
    "hotel_0": {"amount": 500, "label": "Hotel without stars"},
    "hotel_1": {"amount": 1000, "label": "1-star hotel"},
    "hotel_2": {"amount": 1500, "label": "2-star hotel"},
    "hotel_3": {"amount": 2000, "label": "Hotel with 3 stars or more"},
    "residence": {"amount": 1000, "label": "Furnished residence in Abidjan or a town of over 20,000 people"},
    "residence_small": {"amount": 500, "label": "Furnished residence in a town of 20,000 people or fewer"},
}

_DGI_BJ = {"en": "Benin's tax office (Direction générale des impôts, DGI)",
           "fr": "Direction générale des impôts (DGI) du Bénin",
           "zh": "贝宁税务总局（DGI）", "pt": "Direção-Geral de Impostos do Benin (DGI)"}
_DGI_CI = {"en": "Côte d'Ivoire's tax office (Direction générale des impôts, DGI)",
           "fr": "Direction générale des impôts (DGI) de Côte d’Ivoire",
           "zh": "科特迪瓦税务总局（DGI）", "pt": "Direção-Geral de Impostos da Costa do Marfim (DGI)"}
_RRA = {"en": "Rwanda Revenue Authority (RRA)", "fr": "Office rwandais des recettes (Rwanda Revenue Authority, RRA)",
        "zh": "卢旺达税务局（RRA）", "pt": "Receita de Ruanda (Rwanda Revenue Authority, RRA)"}

# One entry per tax. method: "percent" of the room price before taxes, or "room_night": an amount in the place's
# currency for each room and night (by price band, or by the place's class). only="vat": places registered for VAT.
# due_day: the day of the next month by which it is paid for the month the traveller paid.
RULES: list[dict] = [
    {"id": "RW-VAT", "country": "Rwanda", "method": "percent", "rate": 18.0, "only": "vat", "due_day": 15,
     "name": {"en": "VAT", "fr": "TVA", "zh": "增值税", "pt": "IVA"}, "official": "Value Added Tax (VAT)",
     "authority": _RRA, "short": "RRA",
     "law": "Law nº 049/2023 of 5 September 2023 establishing VAT, amended by Law nº 009/2025 of 27 May 2025",
     "source": "https://www.rra.gov.rw/fileadmin/Folder_for_2025/BASIC_INFORMATION_version_2025.pdf",
     "who": {"en": "Places registered for VAT: turnover over RWF 20 million in 12 months, or RWF 5 million in a quarter.",
             "fr": "Les établissements inscrits à la TVA : chiffre d’affaires de plus de 20 millions RWF en 12 mois, ou de 5 millions RWF en un trimestre.",
             "zh": "已登记增值税的住处：12 个月营业额超过 2,000 万卢旺达法郎，或一个季度超过 500 万卢旺达法郎。",
             "pt": "Hospedagens registradas no IVA: faturamento acima de RWF 20 milhões em 12 meses, ou de RWF 5 milhões em um trimestre."}},
    {"id": "RW-TOURISM", "country": "Rwanda", "method": "percent", "rate": 3.0, "only": None, "due_day": 15,
     "name": {"en": "Tourism tax", "fr": "Taxe touristique", "zh": "旅游税", "pt": "Taxa de turismo"},
     "official": "Tourism tax on accommodation", "authority": _RRA, "short": "RRA",
     "law": "Law nº 015/2025 of 27 May 2025 (in force since 1 July 2025)",
     "source": "https://www.rra.gov.rw/fileadmin/Folder_for_2025/TOURISM_TAX_ON_ACCOMODATION_Eng_2025_Ok.pdf",
     "who": {"en": "Every place to stay: hotels, apartments, lodges and guesthouses.",
             "fr": "Tous les hébergements : hôtels, appartements, lodges et maisons d’hôtes.",
             "zh": "所有住处：酒店、公寓、度假屋和民宿。",
             "pt": "Todas as hospedagens: hotéis, apartamentos, lodges e pousadas."}},
    {"id": "BJ-TVA", "country": "Benin", "method": "percent", "rate": 18.0, "only": "vat", "due_day": 10,
     "name": {"en": "VAT", "fr": "TVA", "zh": "增值税", "pt": "IVA"}, "official": "Taxe sur la valeur ajoutée (TVA)",
     "authority": _DGI_BJ, "short": "DGI",
     "law": "Code général des impôts du Bénin (loi nº 2021-15)",
     "source": "https://www.impots.finances.gouv.bj/",
     "who": {"en": "Places taxed on the real regime (régime du réel), which charge VAT. Small businesses that pay the TPS don’t.",
             "fr": "Les établissements soumis au régime du réel, qui facturent la TVA. Les petites entreprises qui paient la TPS n’en facturent pas.",
             "zh": "按实际税制（régime du réel）纳税、收取增值税的住处。缴纳 TPS 的小企业不收取。",
             "pt": "Hospedagens no regime real (régime du réel), que cobram IVA. Pequenas empresas que pagam a TPS não cobram."}},
    {"id": "BJ-SEJOUR", "country": "Benin", "method": "room_night", "only": None, "due_day": 10,
     "bands": [(20000, 500), (100000, 1500), (None, 2500)],  # a night, by the room's price a night in FCFA
     "name": {"en": "Stay tax", "fr": "Taxe de séjour", "zh": "住宿税", "pt": "Taxa de hospedagem"},
     "official": "Taxe de séjour", "authority": _DGI_BJ, "short": "DGI",
     "law": "Loi de finances pour 2019 (loi nº 2018-39 du 28 décembre 2018)",
     "source": "https://ivoirwebtv.com/benin-impots-voici-les-nouvelles-taxes-de-sejours-dans-les-hotels-et-etablissements-assimiles/",
     "who": {"en": "Every hotel, similar establishment and furnished residence.",
             "fr": "Tous les hôtels, établissements assimilés et résidences meublées.",
             "zh": "所有酒店、同类住宿机构和带家具的公寓。",
             "pt": "Todos os hotéis, estabelecimentos similares e residências mobiliadas."}},
    {"id": "CI-TVA", "country": "Côte d'Ivoire", "method": "percent", "rate": 18.0, "only": "vat", "due_day": 15,
     "name": {"en": "VAT", "fr": "TVA", "zh": "增值税", "pt": "IVA"}, "official": "Taxe sur la valeur ajoutée (TVA)",
     "authority": _DGI_CI, "short": "DGI",
     "law": "Code général des impôts de Côte d’Ivoire",
     "source": "https://www.dgi.gouv.ci/",
     "who": {"en": "Places taxed on the real regime (réel simplifié or réel normal), which charge VAT.",
             "fr": "Les établissements soumis au régime du réel (simplifié ou normal), qui facturent la TVA.",
             "zh": "按实际税制（简化或普通）纳税、收取增值税的住处。",
             "pt": "Hospedagens no regime real (simplificado ou normal), que cobram IVA."}},
    {"id": "CI-TDT", "country": "Côte d'Ivoire", "method": "percent", "rate": 2.5, "only": None, "due_day": 15,
     "name": {"en": "Tourism development tax", "fr": "Taxe pour le développement touristique",
              "zh": "旅游发展税", "pt": "Taxa de desenvolvimento turístico"},
     "official": "Taxe pour le développement touristique (TDT)",
     "authority": {"en": "Côte d'Ivoire's tax office (DGI), for the State and the Tourism Development Fund",
                   "fr": "Direction générale des impôts (DGI), pour l’État et le Fonds de développement touristique",
                   "zh": "科特迪瓦税务总局（DGI），用于国家预算和旅游发展基金",
                   "pt": "Direção-Geral de Impostos (DGI), para o Estado e o Fundo de Desenvolvimento Turístico"},
     "short": "DGI",
     "law": "Annexe fiscale 2026 (loi de finances nº 2025-987 du 19 décembre 2025)",
     "source": "https://blog.avocats.deloitte.fr/cote-divoire-les-principales-mesures-de-la-loi-de-finances-pour-2026/",
     "who": {"en": "Hotels, residences, lodges and every other tourism business.",
             "fr": "Les hôtels, résidences, lodges et toutes les autres entreprises touristiques.",
             "zh": "酒店、公寓式酒店、度假屋及所有其他旅游企业。",
             "pt": "Hotéis, residências, lodges e todos os outros negócios de turismo."}},
    {"id": "CI-NUITEE", "country": "Côte d'Ivoire", "method": "room_night", "only": None, "due_day": 15,
     "name": {"en": "Municipal night tax", "fr": "Taxe communale de nuitée", "zh": "市镇过夜税",
              "pt": "Taxa municipal de pernoite"},
     "official": "Taxe communale de nuitée",
     "authority": {"en": "The town council (commune) where the place is", "fr": "La commune où se trouve l’établissement",
                   "zh": "住宿所在地的市镇政府", "pt": "O município onde fica a hospedagem"},
     "short": "commune",
     "law": "Annexe fiscale 2026, article 15 (loi de finances nº 2025-987)",
     "source": "https://news.abidjan.net/articles/746131/cote-divoire-annexe-fiscale-2026-les-clients-des-hotels-et-residences-meublees-devront-sacquitter-desormais-dune-taxe-de-nuitee",
     "who": {"en": "Every hotel and furnished residence, by its class.",
             "fr": "Tous les hôtels et résidences meublées, selon leur catégorie.",
             "zh": "所有酒店和带家具的公寓，按其类别。",
             "pt": "Todos os hotéis e residências mobiliadas, conforme a categoria."}},
]
BY_ID = {r["id"]: r for r in RULES}
COUNTRIES = list(dict.fromkeys(r["country"] for r in RULES))


def rules_for(hotel: dict) -> list[dict]:
    """The taxes a stay at this place carries: its country's, with VAT only where the place is registered for it."""
    country = normalize_country(hotel.get("country"))
    return [r for r in RULES if r["country"] == country and (r["only"] != "vat" or bool(hotel.get("vat_registered")))]


def ci_class(hotel: dict) -> str:
    """The place's class for Côte d'Ivoire's night tax: the one the team set, else from its stars (hotels) or its
    type (apartments are furnished residences)."""
    chosen = hotel.get("tax_class")
    if chosen in CI_CLASSES:
        return chosen
    if (hotel.get("property_type") or "").strip().lower() == "apartment":
        return "residence"
    stars = int(hotel.get("star_rating") or 0)
    return f"hotel_{min(3, max(0, stars))}"


def fx(country: str | None, rates: dict) -> tuple[float, str] | None:
    """(1 US dollar in the place's currency, that currency's ISO code), at the team's rate in Settings."""
    info = country_info(country)
    if not info:
        return None
    from .app_settings import DEFAULTS
    key = f"rate_{info['currency']}"
    for value in (rates.get(key), DEFAULTS.get(key)):
        try:
            rate = float(value or 0)
        except ValueError:
            continue
        if rate > 0:
            return rate, info["currency"]
    return None


def _night_amount(rule: dict, hotel: dict, price_local: float) -> int:
    if rule.get("bands"):
        for limit, amount in rule["bands"]:
            if limit is None or price_local <= limit:
                return amount
    return CI_CLASSES[ci_class(hotel)]["amount"] if rule["id"] == "CI-NUITEE" else 0


def stay_lines(hotel: dict, nightly: list[float], rooms: int, rates: dict) -> list[dict]:
    """The taxes on a stay: one line per tax, in US dollars (what the traveller pays) and in the place's currency (what
    the authority receives). `nightly` is one room's price for each night, before taxes."""
    rules = rules_for(hotel)
    money = fx(hotel.get("country"), rates)
    if not rules or not money or not nightly:
        return []
    rate, code = money
    rooms = max(1, int(rooms or 1))
    room_total = round(sum(float(p) for p in nightly) * rooms, 2)
    lines = []
    for rule in rules:
        line = {"rule_id": rule["id"], "country": rule["country"], "name": rule["name"]["en"],
                "authority": rule["authority"]["en"], "method": rule["method"], "rate": None, "unit_local": None,
                "nights": len(nightly), "rooms": rooms, "local_currency": code}
        if rule["method"] == "percent":
            amount = round(room_total * rule["rate"] / 100.0, 2)
            line.update(rate=rule["rate"], amount=amount, local_amount=float(round(amount * rate)))
        else:
            per_night = [_night_amount(rule, hotel, float(p) * rate) for p in nightly]
            local = sum(per_night) * rooms
            line.update(unit_local=float(per_night[0]) if len(set(per_night)) == 1 else None,
                        amount=round(local / rate, 2), local_amount=float(local))
        if line["amount"] > 0:
            lines.append(line)
    return lines


def total(lines: list[dict]) -> float:
    return round(sum(float(line["amount"]) for line in lines), 2)


def priced(offer: dict, hotel: dict, rates: dict) -> dict:
    """An availability offer (catalog.availability) with its taxes: room_total is the host's price, total_price what
    the traveller pays."""
    room_total = round(float(offer["total_price"]), 2)
    lines = stay_lines(hotel, offer.get("nightly") or [], offer.get("rooms") or 1, rates)
    taxes = total(lines)
    return {**offer, "room_total": room_total, "taxes": lines, "tax_total": taxes,
            "total_price": round(room_total + taxes, 2)}


def night_with_taxes(hotel: dict, price: float, rooms: int, rates: dict) -> float:
    """A night's price with its taxes ("From $X a night" without dates)."""
    return round(float(price) + total(stay_lines(hotel, [float(price) / max(1, rooms)], rooms, rates)), 2)


# ------------------------------------------------------------------ a booking's lines

def save(conn: Connection, booking_id: str, lines: list[dict]) -> None:
    conn.run_many(
        "INSERT INTO booking_taxes (id, booking_id, rule_id, country, name, authority, method, rate, unit_local, nights, "
        "rooms, amount, local_amount, local_currency, status) VALUES (:id, :b, :rule_id, :country, :name, :authority, "
        ":method, :rate, :unit_local, :nights, :rooms, :amount, :local_amount, :local_currency, 'pending')",
        [{**line, "id": str(uuid.uuid4()), "b": booking_id} for line in lines])


def on_paid(conn: Connection, booking_id: str, live: bool) -> None:
    """The traveller paid: the taxes are owed for this month (or, on a test payment, nothing is owed)."""
    conn.run("UPDATE booking_taxes SET status = :s, period = :p WHERE booking_id = :b AND status = 'pending'",
             {"s": "due" if live else "test", "p": utcnow().strftime("%Y-%m"), "b": booking_id})


def on_refund(conn: Connection, booking_id: str, reference: str) -> None:
    """The traveller got everything back: taxes not yet paid are no longer owed; taxes already paid to an authority
    are taken off Fichua's next payment to it."""
    paid = conn.all("SELECT * FROM booking_taxes WHERE booking_id = :b AND status = 'paid' AND amount > 0",
                    {"b": booking_id})
    conn.run("UPDATE booking_taxes SET status = 'void' WHERE booking_id = :b AND status IN ('pending', 'due', 'test')",
             {"b": booking_id})
    period = utcnow().strftime("%Y-%m")
    for row in paid:
        conn.run(
            "INSERT INTO booking_taxes (id, booking_id, rule_id, country, name, authority, method, rate, unit_local, "
            "nights, rooms, amount, local_amount, local_currency, status, period, note) VALUES (:id, :b, :rule, :country, "
            ":name, :authority, :method, :rate, :unit, :nights, :rooms, :amount, :local, :cur, 'due', :p, :note)",
            {"id": str(uuid.uuid4()), "b": booking_id, "rule": row["rule_id"], "country": row["country"],
             "name": row["name"], "authority": row["authority"], "method": row["method"], "rate": row["rate"],
             "unit": row["unit_local"], "nights": row["nights"], "rooms": row["rooms"],
             "amount": -float(row["amount"]), "local": -float(row["local_amount"]), "cur": row["local_currency"],
             "p": period, "note": f"Refund of {reference}: already paid, so taken off the next payment"})


def due_date(rule_id: str, period: str | None) -> date | None:
    """When a month's tax is due: the rule's day of the following month."""
    rule = BY_ID.get(rule_id)
    if not rule or not period:
        return None
    year, month = (int(x) for x in period.split("-"))
    year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return date(year, month, rule["due_day"])


def booking_lines(conn: Connection, booking_id: str) -> list[dict]:
    """A booking's taxes for its pages, each with when it is due or when Fichua paid it (and the authority's
    reference). Refund adjustments are left out: they concern Fichua's next payment, not this traveller."""
    rows = conn.all(
        "SELECT t.*, r.paid_on, r.reference AS paid_reference FROM booking_taxes t "
        "LEFT JOIN tax_remittances r ON r.id = t.remittance_id WHERE t.booking_id = :b AND t.amount > 0 "
        "ORDER BY t.created_at, t.id", {"b": booking_id})
    order = {r["id"]: i for i, r in enumerate(RULES)}
    for row in rows:
        row["due_on"] = due_date(row["rule_id"], row.get("period"))
        row["rule"] = BY_ID.get(row["rule_id"])
    return sorted(rows, key=lambda r: order.get(r["rule_id"], 99))


# ------------------------------------------------------------------ what Fichua owes, and paying it

def owed(conn: Connection) -> list[dict]:
    """Taxes Fichua owes, one group per tax, month and place (with the place's business name and tax number, to pay
    on its account), the oldest first."""
    rows = conn.all(
        "SELECT t.rule_id, t.period, t.local_currency, b.hotel_id, h.name AS hotel_name, h.legal_name, h.tax_id, "
        "COUNT(DISTINCT t.booking_id) AS bookings, SUM(t.amount) AS amount, SUM(t.local_amount) AS local_amount "
        "FROM booking_taxes t JOIN bookings b ON b.id = t.booking_id JOIN hotels h ON h.id = b.hotel_id "
        "WHERE t.status = 'due' GROUP BY t.rule_id, t.period, t.local_currency, b.hotel_id, h.name, h.legal_name, h.tax_id "
        "ORDER BY t.period, h.name, t.rule_id")
    today = date.today()
    for row in rows:
        row["rule"] = BY_ID.get(row["rule_id"])
        row["due_on"] = due_date(row["rule_id"], row["period"])
        row["late"] = bool(row["due_on"] and row["due_on"] < today)
        row["amount"], row["local_amount"] = float(row["amount"] or 0), float(row["local_amount"] or 0)
    return rows


def test_summary(conn: Connection) -> dict:
    """What test bookings would have owed: shown so the team sees the sums work, never as money to pay."""
    row = conn.one("SELECT COUNT(DISTINCT booking_id) AS bookings, COUNT(*) AS lines, SUM(amount) AS amount "
                   "FROM booking_taxes WHERE status = 'test'")
    return {"bookings": int(row["bookings"] or 0), "lines": int(row["lines"] or 0), "amount": float(row["amount"] or 0)}


def remittances(conn: Connection, limit: int = 50) -> list[dict]:
    rows = conn.all("SELECT r.*, h.name AS hotel_name FROM tax_remittances r LEFT JOIN hotels h ON h.id = r.hotel_id "
                    "ORDER BY r.paid_on DESC, r.created_at DESC LIMIT :n", {"n": limit})
    for row in rows:
        row["rule"] = BY_ID.get(row["rule_id"])
    return rows


def record_payment(conn: Connection, rule_id: str, period: str, hotel_id: str, paid_on: str, reference: str,
                   note: str = "", by: str | None = None) -> str | None:
    """The team paid an authority one tax for one month and one place: every line still due for it is marked paid,
    with the authority's reference. Returns the problem, if any."""
    reference = (reference or "").strip()
    if not reference:
        return "Enter the authority's receipt or payment reference."
    try:
        day = date.fromisoformat(paid_on)
    except ValueError:
        return "Enter the date the tax was paid."
    if day > date.today():
        return "The date the tax was paid can't be in the future."
    lines = conn.all(
        "SELECT t.id, t.local_amount, t.local_currency FROM booking_taxes t JOIN bookings b ON b.id = t.booking_id "
        "WHERE t.status = 'due' AND t.rule_id = :rule AND t.period = :p AND b.hotel_id = :h",
        {"rule": rule_id, "p": period, "h": hotel_id})
    if not lines:
        return "Nothing is left to pay for this tax, month and place."
    remittance_id = str(uuid.uuid4())
    conn.run("INSERT INTO tax_remittances (id, rule_id, period, hotel_id, amount, currency, paid_on, reference, note, "
             "recorded_by) VALUES (:id, :rule, :p, :h, :a, :c, :d, :ref, :note, :by)",
             {"id": remittance_id, "rule": rule_id, "p": period, "h": hotel_id,
              "a": round(sum(float(line["local_amount"]) for line in lines), 2), "c": lines[0]["local_currency"],
              "d": day, "ref": reference[:80], "note": (note or "").strip()[:300] or None, "by": by})
    marks, params = conn.in_params([line["id"] for line in lines], "l")
    conn.run(f"UPDATE booking_taxes SET status = 'paid', remittance_id = :r WHERE id IN ({marks})",
             {**params, "r": remittance_id})
    return None


def export_rows(conn: Connection, rule_id: str, period: str, hotel_id: str) -> list[dict]:
    """The bookings behind one group, for the declaration: what was paid, when, and the tax on each."""
    return conn.all(
        "SELECT b.reference, b.paid_at, b.check_in, b.check_out, b.nights, b.rooms, b.room_total, t.amount, "
        "t.local_amount, t.local_currency, t.status, t.note FROM booking_taxes t JOIN bookings b ON b.id = t.booking_id "
        "WHERE t.rule_id = :rule AND t.period = :p AND b.hotel_id = :h AND t.status IN ('due', 'paid') "
        "ORDER BY b.paid_at", {"rule": rule_id, "p": period, "h": hotel_id})
