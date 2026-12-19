"""Explore and Connect (step 2 of the December 2026 brief): the countries and the hosts who chose to be seen.

Countries carry the brief's line and only the practical facts Fichua can stand behind: the local currency, the time,
the dialling code and the official languages. Events, visas and travel advice wait until the team has verified them
(the brief's own rule: "Verify all events, travel information and bookable concepts before publishing").
Places, types of stay and hosts come from the live inventory, by country (never by city); counts only ever count
real places. A country open to travellers has an introduction (14 Dec 2026, for search engines and AI assistants): its
lasting geography and what Fichua looks for there, never seasons, prices, visas or advice. Botswana has one while it is
still coming soon (19 Dec 2026, the founder's request), written from docs/research/botswana.md.
"""
from __future__ import annotations

from ..db import Connection
from ..fr import _typo
from . import catalog, currency, kinds

COUNTRIES = [  # in the founder's order (19 Dec 2026): Rwanda, Botswana, Benin, Côte d'Ivoire, everywhere countries show
    # (home page, Destinations, the search, "Other destinations"). "Côte d'Ivoire" as stored on hotels. "within" is
    # translated whole ("au Rwanda", "en Côte d’Ivoire", "na Costa do Marfim"), since the word before a country changes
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
              "fr": _typo("Le Rwanda est un petit pays vert de collines, de forêts et de lacs, en Afrique de l’Est. Kigali, la "
                    "capitale, s’étend sur ses crêtes au centre du pays. Au nord-ouest, les volcans des Virunga dominent "
                    "le parc national des Volcans, où vivent les gorilles de montagne et les singes dorés. Au sud-ouest, "
                    "le parc national de Nyungwe protège une vaste forêt tropicale de montagne, peuplée de chimpanzés. "
                    "Le lac Kivu, l’un des Grands Lacs africains, longe la frontière ouest ; à l’est, le parc national de "
                    "l’Akagera s’ouvre sur la savane, les lacs et les marais, domaine des Big Five. Entre ces paysages, "
                    "le thé et le café couvrent les collines."),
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
              "fr": _typo("Fichua accueille ses premiers hôtes au Rwanda. Nous cherchons de petits établissements indépendants, "
                    "tenus par ceux qui vous reçoivent : boutiques-hôtels à Kigali, séjours à la ferme au milieu du thé "
                    "et du café, lodges près des parcs et de la forêt, lieux calmes au bord du lac, pour retrouver la "
                    "nature et déconnecter."),
              "zh": "Fichua 正在卢旺达迎来首批房东。我们寻找由主人亲自经营、亲自待客的小型独立住处：基加利的精品酒店、"
                    "茶园与咖啡园间的农庄、国家公园和森林附近的旅舍，以及湖畔的静谧居所。",
              "pt": "A Fichua está recebendo seus primeiros anfitriões em Ruanda. Procuramos acomodações pequenas e "
                    "independentes, administradas por quem recebe você: hotéis-boutique em Kigali, fazendas entre o chá "
                    "e o café, lodges perto dos parques e da floresta, e lugares tranquilos à beira do lago."}]}},
    # Botswana is coming soon (9 Dec 2026); its line is ours, not the brief's. English is its only official language;
    # Setswana is the national one (Botswana Tourism Organisation, Accommodation Directory 2024-25). Its introduction
    # and search description (19 Dec 2026, the founder's request) name what travellers search for there (the Okavango
    # Delta, Chobe, the Kalahari, the Makgadikgadi Pans, Maun, Kasane, safari lodges) and keep to checked, lasting
    # facts, each sourced in docs/research/botswana.md: UNESCO (the Delta, 1,000th World Heritage Site in 2014; Tsodilo,
    # over 4,500 paintings, sacred to local people), the 38% of the land in parks, reserves and wildlife areas
    # (Botswana Tourism), botho (a national principle since Vision 2016). Fichua isn't there yet, so the second
    # paragraph says what we will look for. With an introduction, its card and its name under "Other destinations"
    # lead to its page; it still can't be chosen in the search until it opens.
    {"name": "Botswana", "slug": "botswana", "within": "in Botswana", "line": "Let the wild set the pace.",
     "languages": ["English"], "soon": True, "intro": {
         "title": {"en": "Botswana, where the Kalahari meets the Okavango",
                   "fr": "Le Botswana, là où le Kalahari rencontre l’Okavango",
                   "zh": "博茨瓦纳，卡拉哈里与奥卡万戈交汇之地", "pt": "Botsuana, onde o Kalahari encontra o Okavango"},
         "text": [
             {"en": "Botswana is a vast, peaceful country at the heart of southern Africa, and the sands of the Kalahari "
                    "cover most of it. In the north-west, the Okavango River fans out across the sand into the Okavango "
                    "Delta, a maze of channels, lagoons and islands whose waters never reach the sea. A mokoro, the "
                    "traditional dugout canoe, is the quiet way through it. In 2014 the Delta became the 1,000th site on "
                    "UNESCO’s World Heritage List. Along the northern border, Chobe National Park and the Chobe River are "
                    "known for their great herds of elephants. East of the Delta, the Makgadikgadi Pans are among the "
                    "largest salt flats in the world, all that remains of an ancient lake. In the far north-west, the "
                    "Tsodilo Hills hold more than 4,500 rock paintings, a World Heritage Site that local people hold "
                    "sacred. Nearly two-fifths of the country is set aside for parks, reserves and wildlife areas, most "
                    "of them unfenced. Maun and Kasane are the gateways to the Delta and to Chobe; Gaborone, the capital, "
                    "lies in the south-east.",
              "fr": _typo("Le Botswana est un vaste pays paisible au cœur de l’Afrique australe, et les sables du "
                          "Kalahari en couvrent la plus grande partie. Au nord-ouest, le fleuve Okavango s’étale sur le "
                          "sable pour former le delta de l’Okavango, un dédale de chenaux, de lagunes et d’îles dont les "
                          "eaux n’atteignent jamais la mer. Le mokoro, la pirogue traditionnelle, y glisse en silence. En "
                          "2014, le delta est devenu le millième site inscrit sur la Liste du patrimoine mondial de "
                          "l’UNESCO. Le long de la frontière nord, le parc national de Chobe et la rivière Chobe sont "
                          "connus pour leurs grands troupeaux d’éléphants. À l’est du delta, les pans de Makgadikgadi "
                          "comptent parmi les plus grandes étendues de sel du monde, vestiges d’un lac immense. À "
                          "l’extrême nord-ouest, les collines de Tsodilo abritent plus de 4\u00a0500 peintures rupestres, "
                          "un site du patrimoine mondial que les habitants tiennent pour sacré. Près des deux cinquièmes "
                          "du pays sont consacrés aux parcs, aux réserves et aux zones de faune sauvage, pour la plupart "
                          "sans clôtures. Maun et Kasane sont les portes d’entrée du delta et de Chobe ; Gaborone, la "
                          "capitale, se trouve au sud-est."),
              "zh": "博茨瓦纳是南部非洲中心一个辽阔而宁静的国家，国土大部分被卡拉哈里沙漠的沙地覆盖。西北部，奥卡万戈河在"
                    "沙地上散开，形成奥卡万戈三角洲：河道、潟湖与岛屿交错如迷宫，河水从不流入大海。传统独木舟 mokoro "
                    "是穿行其间最安静的方式。2014 年，三角洲成为联合国教科文组织《世界遗产名录》上的第 1000 处遗产地。"
                    "北部边境沿线的乔贝国家公园和乔贝河以庞大的象群闻名。三角洲以东的马卡迪卡迪盐沼是世界上最大的盐田"
                    "之一，也是一座远古大湖仅存的遗迹。在遥远的西北角，措迪洛山保存着 4500 多幅岩画，这处世界遗产被当地"
                    "人视为圣地。全国近五分之二的土地划为国家公园、保护区和野生动物管理区，大多没有围栏。马翁和卡萨内是"
                    "前往三角洲和乔贝的门户；首都哈博罗内位于东南部。",
              "pt": "Botsuana é um país vasto e tranquilo no coração da África Austral, e as areias do Kalahari cobrem a "
                    "maior parte dele. No noroeste, o rio Okavango se espalha pela areia e forma o Delta do Okavango, um "
                    "labirinto de canais, lagoas e ilhas cujas águas nunca chegam ao mar. O mokoro, a canoa tradicional "
                    "escavada em tronco, é o jeito silencioso de percorrê-lo. Em 2014, o Delta se tornou o milésimo sítio "
                    "da Lista do Patrimônio Mundial da UNESCO. Ao longo da fronteira norte, o Parque Nacional de Chobe e o "
                    "rio Chobe são conhecidos por suas grandes manadas de elefantes. A leste do Delta, as salinas de "
                    "Makgadikgadi estão entre as maiores do mundo, tudo o que resta de um antigo lago. No extremo "
                    "noroeste, os montes Tsodilo guardam mais de 4.500 pinturas rupestres, um Patrimônio Mundial que a "
                    "população local considera sagrado. Quase dois quintos do país são reservados a parques, reservas e "
                    "áreas de vida selvagem, a maioria sem cercas. Maun e Kasane são as portas de entrada para o Delta e "
                    "para Chobe; Gaborone, a capital, fica no sudeste."},
             {"en": "Fichua is coming soon to Botswana. We will look for small, independent places run by the people "
                    "who welcome you: safari lodges on the edges of the Delta and along the Chobe River, community-owned "
                    "camps, guest houses in Maun, Kasane and Gaborone, and quiet places on the pans and in the Kalahari. "
                    "Batswana have a word for the spirit we look for: botho, respect and kindness towards every person.",
              "fr": _typo("Fichua arrive bientôt au Botswana. Nous chercherons de petits établissements indépendants, "
                          "tenus par ceux qui vous reçoivent : lodges de safari aux portes du delta et le long de la "
                          "rivière Chobe, camps et lodges communautaires, maisons d’hôtes à Maun, Kasane et Gaborone, "
                          "lieux calmes sur les pans et dans le Kalahari, pour retrouver la nature et déconnecter. Les "
                          "Batswana ont un mot pour l’esprit que nous recherchons : le botho, le respect et la "
                          "bienveillance envers chacun."),
              "zh": "Fichua 即将进入博茨瓦纳。我们将寻找由主人亲自经营、亲自待客的小型独立住处：三角洲边缘和乔贝河沿岸的 "
                    "safari 旅舍、社区所有的营地、马翁、卡萨内和哈博罗内的民宿，以及盐沼与卡拉哈里沙漠中的静谧居所。"
                    "博茨瓦纳人用一个词来形容我们所寻找的精神：botho，即尊重并善待每一个人。",
              "pt": "A Fichua chega em breve a Botsuana. Vamos procurar acomodações pequenas e independentes, "
                    "administradas por quem recebe você: lodges de safári às margens do Delta e ao longo do rio Chobe, "
                    "acampamentos comunitários, pousadas em Maun, Kasane e Gaborone, e lugares tranquilos nas salinas e "
                    "no Kalahari. O povo de Botsuana tem uma palavra para o espírito que procuramos: botho, o respeito e "
                    "a gentileza com cada pessoa."}]},
     # Its description in search results (under 160 characters in every language), led by what people type.
     "meta": {"en": "Safari lodges, camps and guest houses in Botswana, run by the people who welcome you: Okavango "
                    "Delta, Chobe, Kalahari, Makgadikgadi. Coming soon to Fichua.",
              "fr": _typo("Lodges de safari, camps et maisons d’hôtes au Botswana, tenus par ceux qui vous reçoivent : "
                          "Okavango, Chobe, Kalahari, Makgadikgadi. Bientôt sur Fichua."),
              "zh": "博茨瓦纳的 safari 旅舍、营地与民宿，由主人亲自待客：奥卡万戈三角洲、乔贝、卡拉哈里、马卡迪卡迪。"
                    "即将登陆 Fichua。",
              "pt": "Lodges de safári, acampamentos e pousadas em Botsuana, administrados por quem recebe você: Okavango, "
                    "Chobe, Kalahari, Makgadikgadi. Em breve na Fichua."}},
    # Benin is coming soon (8 Dec 2026): greyed out wherever countries are offered, and never a link or a choice
    # until it opens. Côte d'Ivoire joined it on 14 Dec 2026 (the founder's definition: "Currently onboarding in Rwanda.
    # Botswana, Benin and Cote d'Ivoire coming soon."), so Rwanda alone says it is onboarding its first hosts. Coming
    # soon is display only: hosts there can still sign up (currency.MARKETS), and a place the team approves still lists.
    {"name": "Benin", "slug": "benin", "within": "in Benin", "line": "Come closer to your roots.", "languages": ["French"],
     "soon": True},
    {"name": "Côte d'Ivoire", "slug": "cote-d-ivoire", "within": "in Côte d’Ivoire", "line": "Life is better together.",
     "languages": ["French"], "soon": True},
]
CURRENCY_NAMES = {"RWF": "Rwandan franc (RWF)", "XOF": "West African CFA franc (FCFA)", "BWP": "Botswana pula (BWP)"}


def country(slug: str) -> dict | None:
    return next((c for c in COUNTRIES if c["slug"] == slug.lower()), None)


def country_of(hotel: dict) -> dict | None:
    """The country a place is in, as one of the destinations."""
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
