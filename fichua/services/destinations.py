"""Explore and Connect (step 2 of the December 2026 brief): the countries and the hosts who chose to be seen.

Countries carry the brief's line and only the practical facts Fichua can stand behind: the local currency, the time,
the dialling code and the official languages. Events, visas and travel advice wait until the team has verified them
(the brief's own rule: "Verify all events, travel information and bookable concepts before publishing").
Places, types of stay and hosts come from the live inventory, by country (never by city); counts only ever count
real places. A country open to travellers has an introduction (14 Dec 2026, for search engines and AI assistants): its
lasting geography and what Fichua looks for there, never seasons, prices, visas or advice.
"""
from __future__ import annotations

from ..db import Connection
from . import catalog, currency, kinds

COUNTRIES = [  # in the brief's order for the home page; "Côte d'Ivoire" as stored on hotels. "within" is translated
    # whole ("au Rwanda", "en Côte d’Ivoire", "na Costa do Marfim"), since the word before a country changes with it
    {"name": "Rwanda", "slug": "rwanda", "within": "in Rwanda", "line": "Reconnect with what matters.",
     "languages": ["Kinyarwanda", "English", "French", "Swahili"], "intro": {
         "title": {"en": "Rwanda, the land of a thousand hills", "fr": "Le Rwanda, pays des mille collines",
                   "zh": "卢旺达，千丘之国", "pt": "Ruanda, a terra das mil colinas"},
         "text": [
             {"en": "Rwanda is a small, green country of hills, forests and lakes in East Africa. Kigali, the capital, "
                    "spreads across its ridges in the middle of the country. In the north-west, the Virunga volcanoes "
                    "rise over Volcanoes National Park, home to mountain gorillas and golden monkeys. In the south-west, "
                    "Nyungwe National Park protects a vast mountain rainforest where chimpanzees live. Lake Kivu, one of "
                    "Africa’s Great Lakes, runs along the western border, and in the east, Akagera National Park opens "
                    "onto savannah, lakes and wetlands, home to the Big Five. Tea and coffee grow on the hillsides in "
                    "between.",
              "fr": "Le Rwanda est un petit pays vert de collines, de forêts et de lacs, en Afrique de l’Est. Kigali, la "
                    "capitale, s’étend sur ses crêtes au centre du pays. Au nord-ouest, les volcans des Virunga dominent "
                    "le parc national des Volcans, où vivent les gorilles de montagne et les singes dorés. Au sud-ouest, "
                    "le parc national de Nyungwe protège une vaste forêt tropicale de montagne, peuplée de chimpanzés. "
                    "Le lac Kivu, l’un des Grands Lacs africains, longe la frontière ouest ; à l’est, le parc national de "
                    "l’Akagera s’ouvre sur la savane, les lacs et les marais, domaine des Big Five. Entre ces paysages, "
                    "le thé et le café couvrent les collines.",
              "zh": "卢旺达是东非一个青翠的小国，遍布丘陵、森林与湖泊。首都基加利坐落在全国中部的山脊之上。西北部，维龙加"
                    "（Virunga）火山群耸立在火山国家公园之上，那里栖息着山地大猩猩和金丝猴。西南部的纽恩威（Nyungwe）国家公园"
                    "守护着一片广阔的山地雨林，林中生活着黑猩猩。非洲大湖之一的基伍湖沿西部边境延伸；东部的阿卡盖拉"
                    "（Akagera）国家公园则是草原、湖泊与湿地，非洲五霸都在这里。其间的山坡上种满了茶树和咖啡。",
              "pt": "Ruanda é um país pequeno e verde, de colinas, florestas e lagos, na África Oriental. Kigali, a "
                    "capital, se espalha por suas cristas no centro do país. No noroeste, os vulcões Virunga se erguem "
                    "sobre o Parque Nacional dos Vulcões, lar dos gorilas-das-montanhas e dos macacos-dourados. No "
                    "sudoeste, o Parque Nacional de Nyungwe protege uma vasta floresta tropical de montanha, onde vivem "
                    "chimpanzés. O lago Kivu, um dos Grandes Lagos africanos, acompanha a fronteira oeste, e no leste o "
                    "Parque Nacional de Akagera se abre em savana, lagos e áreas úmidas, lar dos Big Five. Entre essas "
                    "paisagens, chá e café cobrem as encostas."},
             {"en": "Fichua is onboarding its first hosts in Rwanda. We look for small, independent places run by the "
                    "people who welcome you: boutique hotels in Kigali, farm stays among the tea and coffee, lodges near "
                    "the parks and the forest, and quiet places by the lake.",
              "fr": "Fichua accueille ses premiers hôtes au Rwanda. Nous cherchons de petits établissements indépendants, "
                    "tenus par ceux qui vous reçoivent : boutiques-hôtels à Kigali, séjours à la ferme au milieu du thé "
                    "et du café, lodges près des parcs et de la forêt, lieux calmes au bord du lac, pour retrouver la "
                    "nature et déconnecter.",
              "zh": "Fichua 正在卢旺达迎来首批房东。我们寻找由主人亲自经营、亲自待客的小型独立住处：基加利的精品酒店、"
                    "茶园与咖啡园间的农庄、国家公园和森林附近的旅舍，以及湖畔的静谧居所。",
              "pt": "A Fichua está recebendo seus primeiros anfitriões em Ruanda. Procuramos acomodações pequenas e "
                    "independentes, administradas por quem recebe você: hotéis-boutique em Kigali, fazendas entre o chá "
                    "e o café, lodges perto dos parques e da floresta, e lugares tranquilos à beira do lago."}]}},
    # Benin is coming soon (8 Dec 2026): greyed out wherever countries are offered, and never a link or a choice
    # until it opens. Côte d'Ivoire joined it on 14 Dec 2026 (the founder's definition: "Currently onboarding in Rwanda.
    # Botswana, Benin and Cote d'Ivoire coming soon."), so Rwanda alone says it is onboarding its first hosts. Coming
    # soon is display only: hosts there can still sign up (currency.MARKETS), and a place the team approves still lists.
    {"name": "Benin", "slug": "benin", "within": "in Benin", "line": "Come closer to your roots.", "languages": ["French"],
     "soon": True},
    {"name": "Côte d'Ivoire", "slug": "cote-d-ivoire", "within": "in Côte d’Ivoire", "line": "Life is better together.",
     "languages": ["French"], "soon": True},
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
