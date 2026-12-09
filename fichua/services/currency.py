"""USD is Fichua's master currency. Guests and hotels also see their local equivalent.

Also the other facts Fichua needs per market: WhatsApp language, phone country code, time zone.
"""
from __future__ import annotations

import re

# Country (as stored on hotels) → ISO code, local currency, label, WhatsApp language, dialling code,
# and UTC offset in hours (none of them changes clocks in summer).
COUNTRIES = {
    "Rwanda": {"iso": "RW", "currency": "RWF", "label": "RWF", "lang": "en", "dial": "250", "utc_offset": 2},
    "Benin": {"iso": "BJ", "currency": "XOF", "label": "FCFA", "lang": "fr", "dial": "229", "utc_offset": 1},
    "Côte d'Ivoire": {"iso": "CI", "currency": "XOF", "label": "FCFA", "lang": "fr", "dial": "225", "utc_offset": 0},
    # Coming soon (9 Dec 2026): its facts for its destination page. No rate is set for the pula, so no local amounts.
    "Botswana": {"iso": "BW", "currency": "BWP", "label": "BWP", "lang": "en", "dial": "267", "utc_offset": 2},
}
ALIASES = {"cote d'ivoire": "Côte d'Ivoire", "côte d’ivoire": "Côte d'Ivoire", "ivory coast": "Côte d'Ivoire",
           "bénin": "Benin", "rwanda": "Rwanda", "benin": "Benin", "côte d'ivoire": "Côte d'Ivoire",
           "botswana": "Botswana"}
# Countries partners can register in. Not Botswana: it is only coming soon (9 Dec 2026), and hosts there would
# first need its taxes, payouts and the legal review.
MARKETS = ["Rwanda", "Benin", "Côte d'Ivoire"]


def normalize_country(name: str | None) -> str | None:
    if not name:
        return name
    return ALIASES.get(name.strip().lower(), name.strip())


def country_info(name: str | None) -> dict | None:
    return COUNTRIES.get(normalize_country(name) or "")


def language_for(country: str | None) -> str:
    info = country_info(country)
    return info["lang"] if info else "en"


def utc_offset(country: str | None) -> int:
    info = country_info(country)
    return info["utc_offset"] if info else 0


def international_phone(phone: str | None, country: str | None = None) -> str:
    """Digits with the country code, as WhatsApp needs ('250788000000'), from what a hotel typed.

    '+250 788 000 000' and '00250…' are already international. A local number gets its country's code:
    Rwanda drops the leading 0 ('0788…' → '250788…'); Benin and Côte d'Ivoire keep it, because their
    10-digit numbers start with 0 after the code ('01 97…' → '2290197…').
    """
    raw = (phone or "").strip()
    digits = re.sub(r"\D", "", raw)
    if not digits or raw.startswith("+"):
        return digits
    if digits.startswith("00"):
        return digits[2:]
    info = country_info(country)
    if not info:
        return digits
    dial = info["dial"]
    if digits.startswith(dial) and len(digits) >= len(dial) + 8:
        return digits
    if info["iso"] == "RW":
        return dial + digits.lstrip("0")
    return dial + digits


def usd(amount, decimals: bool = False) -> str:
    value = float(amount or 0)
    if decimals or value != int(value):
        return f"${value:,.2f}"
    return f"${value:,.0f}"


def round_local(value) -> int:
    """Francs as people quote them: to the nearest 100 (RWF and CFA have no cents, nor coins that small)."""
    return int(round(float(value) / 100.0) * 100)


def local_amount(amount, country: str | None, rates: dict[str, str]) -> tuple[float, str] | None:
    """A dollar amount in the place's money at the team's rate, to the nearest 100: the figure the site shows beside a
    dollar price, and exactly what mobile money charges for it (services/mobile_money.quote)."""
    info = country_info(country)
    if not info:
        return None
    try:
        rate = float(rates.get(f"rate_{info['currency']}") or 0)
    except ValueError:
        return None
    if rate <= 0:
        return None
    return float(round_local(float(amount or 0) * rate)), info["label"]


def local_text(amount, country: str | None, rates: dict[str, str]) -> str:
    """'≈ 116,000 RWF' / '≈ 45 200 FCFA' (French spacing for CFA), or '' if no local currency."""
    converted = local_amount(amount, country, rates)
    if not converted:
        return ""
    value, label = converted
    return "≈ " + local_figure(int(value), label)


def local_figure(value: int, label: str) -> str:
    """An exact local amount: '116,000 RWF', or '45 200 FCFA' with French spacing for CFA."""
    if label == "FCFA":
        return f"{int(value):,}".replace(",", " ") + " FCFA"
    return f"{int(value):,} {label}"
