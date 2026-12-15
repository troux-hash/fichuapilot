"""The five kinds of place travellers choose from (Brief 3 v3), the "good for" tags, the five checks Fichua
makes before a place goes live, and the record of how a place runs.

A hotel's kind is what its owner picked and Fichua confirmed (hotels.category). Places listed before kinds
existed get one inferred from their type and name until someone sets it, so none drops out of search.
Ranking never uses price, fees or reply speed: kind first, then verification (see search.py).
"""
from __future__ import annotations

from datetime import date

from ..db import Connection

# Each kind's "photo" is a free picture (Unsplash or Wikimedia Commons; first chosen with the founder on 27 Nov 2026,
# redone on 15 Dec 2026 from the founder's notes: a city hotel wrapped in plants like Hôtel Particulier in Côte d'Ivoire,
# Tiassalé for the farms, carved art for heritage, a Vilankulo beach lodge for the water; the Okavango tents stay),
# credited under the tiles and shown until a fully checked real place of that kind has its own photo
# (routes/public.py: home). The words follow what travellers search (13 Dec 2026, the founder's "change"): to
# travellers an ecolodge is a lodge in nature, so the farms are no longer "eco"; no label makes a bare green claim
# ("eco", "green": EU rules since 27 Sep 2026); French never says « hôtel de charme ». Ids never change.
KINDS = [
    {"id": "urban",
     # Its source names no place, so the alt text names none. The original is a wide panorama: ar=1:1 crops it to
     # a square first, so the 400 and 800 px copies are tall enough for the 4:5 tile (srcset picks by width only)
     "photo": "https://images.unsplash.com/photo-1766603636766-1f4662469448?auto=format&fit=crop&ar=1:1&w=1200&q=70",
     "photo_credit": {"by": "Alef Morais", "url": "https://unsplash.com/photos/McYRvVVEliE", "source": "Unsplash", "license": ""},
     "photo_alt": {"en": "A shaded terrace with sofas and a hammock above a pool, in a lush garden",
                   "fr": "Une terrasse ombragée avec des canapés et un hamac, au-dessus d’une piscine, dans un jardin luxuriant",
                   "zh": "郁郁葱葱的花园里，泳池上方一处摆着沙发和吊床的荫凉露台",
                   "pt": "Um terraço à sombra com sofás e uma rede, sobre uma piscina, em um jardim exuberante"},
     "short": {"en": "Small, calm hotels in the city", "fr": "Petits hôtels calmes en ville",
               "zh": "城市里安静的小酒店", "pt": "Hotéis pequenos e tranquilos na cidade"},
     "name": {"en": "Urban oasis & boutique hotels", "fr": "Oasis urbaine et boutiques-hôtels",
              "zh": "都市绿洲与精品酒店", "pt": "Oásis urbano e hotéis-boutique"},
     "line": {"en": "A small, design-led hotel in the city, calm and local.",
              "fr": "Un petit hôtel de caractère en ville, calme et ancré dans son quartier.",
              "zh": "城市中一家有设计感的小酒店，安静而地道。", "pt": "Um hotel pequeno e cheio de estilo na cidade, tranquilo e com alma local."},
     "reason": {"en": "The reason to stay is the city, in a place that feels local.",
                "fr": "On y vient pour la ville, dans un lieu qui a l’âme du quartier.",
                "zh": "来这里，是为了这座城市，住进一个有当地气息的地方。", "pt": "Aqui, o que atrai é a cidade, num lugar com alma local."},
     "plural": {"en": "boutique hotels", "fr": "boutiques-hôtels en ville",
                "zh": "城市精品酒店", "pt": "hotéis-boutique na cidade"}},
    {"id": "eco",
     # Taken in Tiassalé, the founder's example; no free photo of a farm hotel there exists, so this shows its land
     "photo": "https://upload.wikimedia.org/wikipedia/commons/thumb/a/a2/Tiassal%C3%A9_-Environnement_et_Biodiversit%C3%A9_24.jpg/960px-Tiassal%C3%A9_-Environnement_et_Biodiversit%C3%A9_24.jpg",
     "photo_credit": {"by": "Durand ndri", "url": "https://commons.wikimedia.org/wiki/File:Tiassal%C3%A9_-Environnement_et_Biodiversit%C3%A9_24.jpg", "source": "Wikimedia Commons", "license": "CC BY-SA 4.0"},
     "photo_alt": {"en": "Cocoa pods ripening on the trees in Tiassalé, Côte d’Ivoire",
                   "fr": "Des cabosses de cacao qui mûrissent sur les arbres à Tiassalé, en Côte d’Ivoire",
                   "zh": "科特迪瓦 Tiassalé，树上渐渐成熟的可可果",
                   "pt": "Frutos de cacau amadurecendo nas árvores em Tiassalé, na Costa do Marfim"},
     "short": {"en": "Farms and gardens, and the food they grow", "fr": "Fermes et jardins, et ce qu’on y cultive",
               "zh": "农场与菜园，以及那里种出的食物", "pt": "Fazendas e hortas, e a comida que elas produzem"},
     "name": {"en": "Farm stays & agro-tourism", "fr": "Séjours à la ferme et agrotourisme",
              "zh": "农庄住宿与农业旅游", "pt": "Fazendas e agroturismo"},
     "line": {"en": "A stay on working land, run with care for people, place and money.",
              "fr": "Un séjour sur une terre cultivée, tenu avec soin pour les gens, le lieu et l’argent.",
              "zh": "住在仍在耕作的土地上，对人、对土地、对经营都用心。", "pt": "Uma estadia numa terra cultivada, cuidada com atenção às pessoas, ao lugar e ao dinheiro."},
     "reason": {"en": "The reason to stay is the land, the food and the way it is run.",
                "fr": "On y vient pour la terre, la table et la façon de faire.",
                "zh": "来这里，是为了这片土地、这里的食物和这里的经营方式。", "pt": "Aqui, o que atrai é a terra, a comida e o jeito de fazer as coisas."},
     "plural": {"en": "farm stays", "fr": "séjours nature à la ferme",
                "zh": "农庄住宿", "pt": "estadias em fazendas"}},
    {"id": "heritage",
     # A sculpture in a hotel garden in Abomey; the alt text does not name the hotel, which is not on Fichua
     "photo": "https://upload.wikimedia.org/wikipedia/commons/thumb/3/3a/Abomey-H%C3%B4tel_Chez_Monique_%284%29.jpg/960px-Abomey-H%C3%B4tel_Chez_Monique_%284%29.jpg",
     "photo_credit": {"by": "Ji-Elle", "url": "https://commons.wikimedia.org/wiki/File:Abomey-H%C3%B4tel_Chez_Monique_(4).jpg", "source": "Wikimedia Commons", "license": "CC BY-SA 4.0"},
     "photo_alt": {"en": "A painted wooden sculpture in a hotel garden in Abomey, Benin",
                   "fr": "Une sculpture en bois peinte dans le jardin d’un hôtel, à Abomey, au Bénin",
                   "zh": "贝宁阿波美一家酒店花园里的彩绘木雕",
                   "pt": "Uma escultura de madeira pintada no jardim de um hotel em Abomey, no Benin"},
     "short": {"en": "Historic buildings with a story", "fr": "Des lieux chargés d’histoire",
               "zh": "有故事的历史建筑", "pt": "Prédios históricos com histórias para contar"},
     "name": {"en": "History & heritage", "fr": "Histoire et patrimoine",
              "zh": "历史与文化遗产", "pt": "História e patrimônio"},
     "line": {"en": "A small hotel in a historic building, where the owner tells its story.",
              "fr": "Un petit hôtel dans un bâtiment historique, dont le propriétaire raconte l’histoire.",
              "zh": "一家位于历史建筑中的小酒店，由主人讲述它的故事。", "pt": "Um hotel pequeno num prédio histórico, cujo dono conta a sua história."},
     "reason": {"en": "The reason to stay is the building and its story.",
                "fr": "On y vient pour le bâtiment et son histoire.",
                "zh": "来这里，是为了这座建筑和它的故事。", "pt": "Aqui, o que atrai é o prédio e a sua história."},
     "plural": {"en": "heritage stays", "fr": "séjours patrimoine",
                "zh": "历史遗产住宿", "pt": "estadias históricas"}},
    {"id": "wild",
     # A tented lodge in the Okavango Delta (15 Dec 2026; the founder: it "works very well")
     "photo": "https://upload.wikimedia.org/wikipedia/commons/thumb/9/9e/Tented_Lodge_in_the_Okavango_Delta.jpg/960px-Tented_Lodge_in_the_Okavango_Delta.jpg",
     "photo_credit": {"by": "Hp.Baumeler", "url": "https://commons.wikimedia.org/wiki/File:Tented_Lodge_in_the_Okavango_Delta.jpg", "source": "Wikimedia Commons", "license": "CC BY-SA 4.0"},
     "photo_alt": {"en": "A tented lodge on a wooden deck among trees in the Okavango Delta, Botswana",
                   "fr": "Un lodge sous tente sur une terrasse en bois, parmi les arbres du delta de l’Okavango, au Botswana",
                   "zh": "博茨瓦纳奥卡万戈三角洲，林间木平台上的帐篷营地",
                   "pt": "Um lodge de tendas sobre um deck de madeira, entre as árvores do Delta do Okavango, em Botsuana"},
     "short": {"en": "Parks, forests and community-run lodges", "fr": "Parcs, forêts et lodges communautaires",
               "zh": "公园、森林与社区经营的住处", "pt": "Parques, florestas e lodges comunitários"},
     "name": {"en": "Wild nature & community", "fr": "Nature sauvage et communauté",
              "zh": "荒野自然与社区", "pt": "Natureza selvagem e comunidade"},
     "line": {"en": "A lodge beside a park or forest, or run with the local community.",
              "fr": "Un lodge au bord d’un parc ou d’une forêt, ou tenu avec la communauté locale.",
              "zh": "一处紧邻公园或森林的住处，或由当地社区共同经营。", "pt": "Um lodge ao lado de um parque ou floresta, ou administrado com a comunidade local."},
     "reason": {"en": "The reason to stay is the wild place or the community.",
                "fr": "On y vient pour la nature ou pour la communauté.",
                "zh": "来这里，是为了荒野自然或当地社区。", "pt": "Aqui, o que atrai é a natureza ou a comunidade."},
     "plural": {"en": "nature and community lodges", "fr": "lodges nature et communauté",
                "zh": "自然与社区住宿", "pt": "lodges de natureza e comunidade"}},
    {"id": "water",
     # Vilankulo, Mozambique: outside Fichua's countries, but the founder's own example of a beach lodge (15 Dec 2026)
     "photo": "https://upload.wikimedia.org/wikipedia/commons/thumb/7/71/Beach_side_villas_Mozambique_Africa_Indian_Ocean.jpg/1280px-Beach_side_villas_Mozambique_Africa_Indian_Ocean.jpg",
     "photo_credit": {"by": "Tom Corser", "url": "https://commons.wikimedia.org/wiki/File:Beach_side_villas_Mozambique_Africa_Indian_Ocean.jpg", "source": "Wikimedia Commons", "license": "CC BY-SA 3.0"},
     "photo_alt": {"en": "Thatched beach villas just above the shore in Vilankulo, Mozambique",
                   "fr": "Des villas au toit de chaume juste au-dessus de la plage, à Vilankulo, au Mozambique",
                   "zh": "莫桑比克 Vilankulo，海滩上方的茅草顶别墅",
                   "pt": "Casas de praia com telhado de palha logo acima da areia, em Vilankulo, Moçambique"},
     "short": {"en": "By the water, at a slow pace", "fr": "Au bord de l’eau, pour déconnecter",
               "zh": "临水而居，慢慢生活", "pt": "À beira d’água, sem pressa"},
     "name": {"en": "Beach, lakes & lagoons", "fr": "Plages, lacs et lagunes",
              "zh": "海滩、湖泊与潟湖", "pt": "Praias, lagos e lagoas"},
     "line": {"en": "A stay on a shore, where the water and a slow pace lead.",
              "fr": "Un séjour au bord de l’eau, au rythme lent.",
              "zh": "住在水边，跟随水的节奏慢下来。", "pt": "Uma estadia à beira d’água, no ritmo lento da água."},
     "reason": {"en": "The reason to stay is the water.", "fr": "On y vient pour l’eau.",
                "zh": "来这里，是为了水。", "pt": "Aqui, o que atrai é a água."},
     "plural": {"en": "beach, lake and lagoon hotels", "fr": "séjours au bord de l’eau",
                "zh": "水边住宿", "pt": "estadias à beira d’água"}},
]
KIND_IDS = [k["id"] for k in KINDS]
_KIND = {k["id"]: k for k in KINDS}

TAGS = [
    {"id": "family", "name": {"en": "Family & homecoming", "fr": "Famille et retour au pays",
                              "zh": "家庭与返乡", "pt": "Família e volta às raízes"},
     "typical": ["heritage", "urban", "water"]},
    {"id": "work", "name": {"en": "Work & meetings", "fr": "Travail et réunions",
                            "zh": "工作与会议", "pt": "Trabalho e reuniões"}, "typical": ["urban", "water"]},
    {"id": "slow", "name": {"en": "Slow & long stays", "fr": "Longs séjours, rythme lent",
                            "zh": "慢节奏长住", "pt": "Estadias longas e sem pressa"},
     "typical": ["urban", "eco", "heritage"]},
    {"id": "rest", "name": {"en": "Rest & disconnect", "fr": "Repos et déconnexion",
                            "zh": "休息与放空", "pt": "Descanso e desconexão"}, "typical": ["eco", "wild", "water"]},
    {"id": "culture", "name": {"en": "Culture, food & creativity", "fr": "Culture, cuisine et création",
                               "zh": "文化、美食与创意", "pt": "Cultura, comida e criatividade"},
     "typical": ["urban", "eco", "heritage"]},
]
TAG_IDS = [t["id"] for t in TAGS]
_TAG = {t["id"]: t for t in TAGS}
MAX_TAGS = 3

CHECKS = [
    {"id": "identity", "name": {"en": "Owner’s identity", "fr": "Identité du propriétaire",
                                "zh": "业主身份", "pt": "Identidade do proprietário"}},
    {"id": "licence", "name": {"en": "Business licence", "fr": "Licence d’exploitation",
                               "zh": "营业执照", "pt": "Alvará de funcionamento"}},
    {"id": "location", "name": {"en": "Location visited", "fr": "Lieu visité",
                                "zh": "实地探访", "pt": "Local visitado"}},
    {"id": "photos", "name": {"en": "Photos taken on site", "fr": "Photos prises sur place",
                              "zh": "现场拍摄照片", "pt": "Fotos tiradas no local"}},
    {"id": "whatsapp", "name": {"en": "WhatsApp tested", "fr": "WhatsApp testé",
                                "zh": "WhatsApp 已测试", "pt": "WhatsApp testado"}},
]
CHECK_IDS = [c["id"] for c in CHECKS]

# How a check was done (step 2 of the December brief: "distinguish physical inspections from remote verification").
# A visit and photos taken on site are in person by definition; a check with no method on record counts as remote,
# so the page never claims more than the team wrote down.
METHODS = ("in_person", "remote")
ON_SITE = ("location", "photos")


def method_of(check_id: str, recorded: str | None) -> str:
    if check_id in ON_SITE:
        return "in_person"
    return recorded if recorded in METHODS else "remote"

PRACTICE = [  # "How this place runs": each line is evidence Fichua saw, with its date in the words
    {"id": "people", "field": "practice_people", "name": {"en": "People", "fr": "Les personnes",
                                                          "zh": "人员", "pt": "Pessoas"}},
    {"id": "place", "field": "practice_place", "name": {"en": "Place", "fr": "Le lieu",
                                                        "zh": "场所", "pt": "Lugar"}},
    {"id": "money", "field": "practice_money", "name": {"en": "Money", "fr": "L’argent",
                                                        "zh": "资金", "pt": "Dinheiro"}},
]

_WATER_WORDS = ("beach", "plage", "lagoon", "lagune", "lake", "lac ", "bungalow", "shore", "island")


def pick(value: dict, lang: str) -> str:
    return value.get(lang) or value["en"]


def kind(kind_id: str | None) -> dict | None:
    return _KIND.get(kind_id or "")


def kind_name(kind_id: str | None, lang: str = "en") -> str:
    k = kind(kind_id)
    return pick(k["name"], lang) if k else ""


def tag_name(tag_id: str, lang: str = "en") -> str:
    t = _TAG.get(tag_id)
    return pick(t["name"], lang) if t else tag_id


def typical_tags(kind_id: str) -> list[str]:
    return [t["id"] for t in TAGS if kind_id in t["typical"]]


def guess_kind(hotel: dict) -> str:
    """A kind for places listed before kinds existed, from their type and name (an owner or admin can change it)."""
    name = f" {(hotel.get('name') or '').lower()} "
    text = f"{name} {(hotel.get('description') or '').lower()}"
    ptype = (hotel.get("property_type") or "").lower()
    if "heritage" in text or "historic" in text:
        return "heritage"
    if " farm" in name:
        return "eco"
    water = any(w in name for w in _WATER_WORDS)
    ecolodge = " eco " in name or "eco lodge" in text or "ecolodge" in text  # to travellers, a lodge in nature
    if ecolodge or ptype in ("lodge", "resort", "camp", "bungalow") or (water and ptype not in ("hotel", "apartment")):
        return "water" if water else "wild"
    if (hotel.get("city") or "").lower() in ("ouidah", "nyanza") and ptype in ("guesthouse", "boutique"):
        return "heritage"
    return "urban"


def guess_tags(hotel: dict) -> list[str]:
    ptype = (hotel.get("property_type") or "").lower()
    return {"apartment": ["family", "slow"], "hotel": ["work"], "boutique": ["culture", "work"],
            "guesthouse": ["family", "culture"], "lodge": ["rest", "family"], "resort": ["rest", "family"],
            }.get(ptype, ["rest"])


def clean_kind(value) -> str | None:
    value = (value or "").strip()
    return value if value in _KIND else None


def clean_tags(values) -> list[str]:
    out = []
    for v in values or []:
        if v in _TAG and v not in out:
            out.append(v)
    return out[:MAX_TAGS]


def apply(hotel: dict) -> dict:
    """Add kind, second kind, tags and the practice record to a hydrated hotel row."""
    hotel["kind"] = clean_kind(hotel.get("category")) or guess_kind(hotel)
    also = clean_kind(hotel.get("category_also"))
    hotel["kind_also"] = also if also != hotel["kind"] else None
    tags = clean_tags((hotel.get("good_for") or "").split(","))
    hotel["tags"] = tags or guess_tags(hotel)
    lines = {p["id"]: (hotel.get(p["field"]) or "").strip() for p in PRACTICE}
    hotel["practice"] = {**lines, "any": any(lines.values()), "badge": all(lines.values())}
    return hotel


def matches(hotel: dict, kinds: list[str]) -> int:
    """2 when the place's main kind was picked, 1 when its second kind was, 0 otherwise (or nothing picked)."""
    if not kinds:
        return 0
    if hotel["kind"] in kinds:
        return 2
    return 1 if hotel.get("kind_also") in kinds else 0


# ------------------------------------------------------------------ the five checks

def checks_by_hotel(conn: Connection, hotel_ids: list[str]) -> dict[str, dict[str, dict]]:
    if not hotel_ids:
        return {}
    marks, params = conn.in_params(hotel_ids, "c")
    rows = conn.all(f"SELECT hotel_id, check_id, done_on, note, method, evidence FROM hotel_checks "
                    f"WHERE hotel_id IN ({marks})", params)
    out: dict[str, dict[str, dict]] = {}
    for r in rows:
        done = r["done_on"]
        if isinstance(done, str):
            done = date.fromisoformat(done[:10])
        out.setdefault(r["hotel_id"], {})[r["check_id"]] = {
            "done_on": done, "note": r["note"] or "", "method": r["method"], "evidence": r["evidence"] or ""}
    return out


def verification(hotel: dict, done: dict[str, dict] | None) -> dict:
    """What travellers see: each check with its date, how it was done and its evidence; how many of five are done;
    and the seal. All five done with a visit: "Inspected in person", dated by the visit. All five without one:
    "Verified remotely". Fewer: "Partly verified". None: "Reviewed" (places approved before the checks)."""
    done = done or {}
    items = []
    for c in CHECKS:
        row = done.get(c["id"]) or {}
        on = row.get("done_on")
        items.append({"id": c["id"], "name": c["name"], "done_on": on, "note": row.get("note", ""),
                      "method": method_of(c["id"], row.get("method")) if on else None,
                      "evidence": (row.get("evidence") or "") if on else ""})
    dates = [i["done_on"] for i in items if i["done_on"]]
    count = len(dates)
    groups = {m: [i for i in items if i["done_on"] and i["method"] == m] for m in METHODS}
    seen = {m: max((i["done_on"] for i in g), default=None) for m, g in groups.items()}
    full = count == len(CHECKS)
    seal = ("inspected" if full and groups["in_person"] else "remote" if full
            else "partly" if count else "reviewed")
    approved = hotel.get("approved_at")
    if isinstance(approved, str) and approved:
        approved = date.fromisoformat(approved[:10])
    elif approved is not None and hasattr(approved, "date"):
        approved = approved.date()
    return {"items": items, "count": count, "full": full, "latest": max(dates) if dates else None,
            "reviewed_on": approved, "seal": seal, "groups": groups, "inspected_on": seen["in_person"],
            "remote_on": seen["remote"], "pending": [i for i in items if not i["done_on"]]}


def save_checks(conn: Connection, hotel_id: str, form: dict) -> list[str]:
    """Record or clear each check from the admin form: check_<id> = a date, method_<id> = in_person or remote,
    evidence_<id> = what travellers read, note_<id> = what the team keeps for itself."""
    errors = []
    for c in CHECKS:
        raw = (form.get(f"check_{c['id']}") or "").strip()
        note = (form.get(f"note_{c['id']}") or "").strip()[:200]
        method = method_of(c["id"], (form.get(f"method_{c['id']}") or "").strip())
        evidence = " ".join((form.get(f"evidence_{c['id']}") or "").split())[:200]
        conn.run("DELETE FROM hotel_checks WHERE hotel_id = :h AND check_id = :c", {"h": hotel_id, "c": c["id"]})
        if not raw:
            continue
        try:
            done = date.fromisoformat(raw)
        except ValueError:
            errors.append(f"{c['name']['en']}: pick a valid date.")
            continue
        if done > date.today():
            errors.append(f"{c['name']['en']}: the date can't be in the future.")
            continue
        conn.run("INSERT INTO hotel_checks (hotel_id, check_id, done_on, note, method, evidence) "
                 "VALUES (:h, :c, :d, :n, :m, :e)",
                 {"h": hotel_id, "c": c["id"], "d": done, "n": note, "m": method, "e": evidence or None})
    return errors


def save_why(conn: Connection, hotel_id: str, form: dict) -> list[str]:
    """"Here is why we chose this place": up to three reasons (why_1..3), who wrote them (why_by) and the visit
    they follow (why_on). Travellers read them on the place's page, so only what the team saw goes here."""
    reasons = [" ".join((form.get(f"why_{n}") or "").split())[:160] for n in (1, 2, 3)]
    by = " ".join((form.get("why_by") or "").split())[:40]
    raw = (form.get("why_on") or "").strip()
    on = None
    if raw:
        try:
            on = date.fromisoformat(raw)
        except ValueError:
            return ["Why we chose this place: pick a valid visit date."]
        if on > date.today():
            return ["Why we chose this place: the visit date can't be in the future."]
    conn.run("UPDATE hotels SET why_chosen = :w, why_by = :b, why_on = :o WHERE id = :id",
             {"w": "\n".join(r for r in reasons if r) or None, "b": by or None, "o": on, "id": hotel_id})
    return []


def depth(hotels: list[dict]) -> dict:
    """Live places by kind and country, for the admin's catalogue-depth table."""
    countries = sorted({h.get("country") or "" for h in hotels if h.get("country")})
    rows = []
    for k in KINDS:
        counts = {c: sum(1 for h in hotels if h["kind"] == k["id"] and h.get("country") == c) for c in countries}
        rows.append({"kind": k, "counts": counts, "total": sum(counts.values())})
    return {"countries": countries, "rows": rows}
