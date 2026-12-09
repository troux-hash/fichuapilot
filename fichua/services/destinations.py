"""Explore and Connect (step 2 of the December 2026 brief): the countries and the hosts who chose to be seen.

Countries carry the brief's line and only the practical facts Fichua can stand behind: the local currency, the time,
the dialling code and the official languages. Events, visas and travel advice wait until the team has verified them
(the brief's own rule: "Verify all events, travel information and bookable concepts before publishing").
Places, types of stay and hosts come from the live inventory, by country (never by city); counts only ever count
real places.
"""
from __future__ import annotations

from ..db import Connection
from . import catalog, currency, kinds

COUNTRIES = [  # in the brief's order for the home page; "Côte d'Ivoire" as stored on hotels. "within" is translated
    # whole ("au Rwanda", "en Côte d’Ivoire", "na Costa do Marfim"), since the word before a country changes with it
    {"name": "Rwanda", "slug": "rwanda", "within": "in Rwanda", "line": "Reconnect with what matters.",
     "languages": ["Kinyarwanda", "English", "French", "Swahili"]},
    # Benin is coming soon (8 Dec 2026): greyed out wherever countries are offered, and never a link or a choice
    # until it opens; Rwanda and Côte d'Ivoire say they are onboarding their first hosts.
    {"name": "Benin", "slug": "benin", "within": "in Benin", "line": "Come closer to your roots.", "languages": ["French"],
     "soon": True},
    {"name": "Côte d'Ivoire", "slug": "cote-d-ivoire", "within": "in Côte d’Ivoire", "line": "Life is better together.",
     "languages": ["French"]},
    # Botswana is coming soon too (9 Dec 2026), shown like Benin; the line is ours, not the brief's. English is its only
    # official language; Setswana is the national one (Botswana Tourism Organisation, Accommodation Directory 2024-25).
    {"name": "Botswana", "slug": "botswana", "within": "in Botswana", "line": "Let the wild set the pace.",
     "languages": ["English"], "soon": True},
]
CURRENCY_NAMES = {"RWF": "Rwandan franc (RWF)", "XOF": "West African CFA franc (FCFA)", "BWP": "Botswana pula (BWP)"}


def country(slug: str) -> dict | None:
    return next((c for c in COUNTRIES if c["slug"] == slug.lower()), None)


def country_of(hotel: dict) -> dict | None:
    """The country a place is in, as one of the three destinations."""
    return next((c for c in COUNTRIES if c["name"] == hotel.get("country")), None)


def path(c: dict) -> str:
    return f"/destinations/{c['slug']}"


def facts(c: dict) -> dict:
    """Currency, time, dialling code and official languages, from currency.py and the list above."""
    info = currency.country_info(c["name"]) or {}
    offset = info.get("utc_offset", 0)
    return {"currency": CURRENCY_NAMES.get(info.get("currency"), info.get("currency") or ""),
            "utc": f"UTC{offset:+d}", "dial": f"+{info['dial']}" if info.get("dial") else "",
            "languages": c["languages"]}


def host_path(h: dict) -> str:
    """/hosts/divine-fh-00012: the host's first name, then the place's id, so the address stays unique."""
    name, key = catalog.slugify((h.get("host") or {}).get("name")), catalog.slugify(h["id"])
    return f"/hosts/{name}-{key}" if name else f"/hosts/{key}"


def public_hosts(hotels: list[dict]) -> list[dict]:
    """Places whose host chose to show their profile, on real places only (a demo has no real host)."""
    out = [h for h in hotels if h.get("host") and not h.get("demo")]
    for h in out:
        h["host_path"] = host_path(h)
    return out


def count_hosts(conn: Connection) -> int:
    """How many hosts have a public page: the Connect pillar appears once there is one."""
    return conn.scalar(f"SELECT COUNT(*) FROM hotels h WHERE {catalog.LISTED} "
                       "AND host_consent_at IS NOT NULL AND TRIM(COALESCE(host_name, '')) <> ''") or 0


def overview(c: dict, hotels: list[dict]) -> dict:
    """A country's places as one destination: its types of stay (counting real places only) and its public hosts.
    No breakdown by city (5 Dec 2026)."""
    here = [h for h in hotels if h.get("country") == c["name"]]
    real = [h for h in here if not h.get("demo")]
    types = [{"id": k, "count": sum(1 for h in real if kinds.matches(h, [k]))}
             for k in kinds.KIND_IDS if any(kinds.matches(h, [k]) for h in here)]
    return {"total": len(here), "real": len(real), "types": types, "hosts": public_hosts(here)}
