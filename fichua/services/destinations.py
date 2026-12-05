"""Explore and Connect (step 2 of the December 2026 brief): the three countries and the hosts who chose to be seen.

Countries carry the brief's line and only the practical facts Fichua can stand behind: the local currency, the time,
the dialling code and the official languages. Events, visas and travel advice wait until the team has verified them
(the brief's own rule: "Verify all events, travel information and bookable concepts before publishing").
Places, cities, types of stay and hosts come from the live inventory; counts only ever count real places.
"""
from __future__ import annotations

from ..db import Connection
from . import catalog, currency, kinds

COUNTRIES = [  # in the brief's order for the home page; "Côte d'Ivoire" as stored on hotels. "within" is translated
    # whole ("au Rwanda", "en Côte d’Ivoire", "na Costa do Marfim"), since the word before a country changes with it
    {"name": "Rwanda", "slug": "rwanda", "within": "in Rwanda", "line": "Reconnect with what matters.",
     "languages": ["Kinyarwanda", "English", "French", "Swahili"]},
    {"name": "Benin", "slug": "benin", "within": "in Benin", "line": "Come closer to your roots.", "languages": ["French"]},
    {"name": "Côte d'Ivoire", "slug": "cote-d-ivoire", "within": "in Côte d’Ivoire", "line": "Life is better together.",
     "languages": ["French"]},
]
CURRENCY_NAMES = {"RWF": "Rwandan franc (RWF)", "XOF": "West African CFA franc (FCFA)"}


def country(slug: str) -> dict | None:
    return next((c for c in COUNTRIES if c["slug"] == slug.lower()), None)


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
    return conn.scalar("SELECT COUNT(*) FROM hotels WHERE is_active = TRUE AND COALESCE(is_demo, FALSE) = FALSE "
                       "AND host_consent_at IS NOT NULL AND TRIM(COALESCE(host_name, '')) <> ''") or 0


def overview(c: dict, hotels: list[dict]) -> dict:
    """A country's places: its cities and types of stay (with counts of real places only), and its public hosts."""
    here = [h for h in hotels if h.get("country") == c["name"]]
    real = [h for h in here if not h.get("demo")]
    cities: dict[str, dict] = {}
    for h in here:
        city = (h.get("city") or "").strip()
        if city:
            entry = cities.setdefault(city, {"name": city, "where": f"city:{city}", "count": 0})
            entry["count"] += 0 if h.get("demo") else 1
    types = [{"id": k, "count": sum(1 for h in real if kinds.matches(h, [k]))}
             for k in kinds.KIND_IDS if any(kinds.matches(h, [k]) for h in here)]
    return {"total": len(here), "real": len(real), "cities": sorted(cities.values(), key=lambda x: x["name"]),
            "types": types, "hosts": public_hosts(here)}
