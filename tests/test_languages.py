"""Chinese (Simplified) and Portuguese (Brazilian) beside English and French, added 29 Nov 2026: every French
sentence has both, the values in braces survive, the switcher offers all four, browsers are read in order, and
dates and money read the way each language writes them."""
import re

from fastapi.testclient import TestClient

from fichua import i18n
from fichua.fr import FR
from fichua.main import app
from fichua.pt import PT
from fichua.services import kinds
from fichua.zh import ZH

PLACE = re.compile(r"\{(\w+)\}")


def client(lang: str) -> TestClient:
    c = TestClient(app)
    c.cookies.set("lang", lang)
    return c


def test_every_french_sentence_has_chinese_and_portuguese():
    assert set(ZH) == set(FR) == set(PT)
    for table in (ZH, PT):
        for en, text in table.items():
            assert text.strip(), en
            need = set(PLACE.findall(en))
            if en.startswith("1 ") or en == "Sleeps 1":  # a singular may write the number itself
                need.discard("n")
            assert need <= set(PLACE.findall(text)), (en, text)


def test_types_of_stay_tags_and_checks_in_four_languages():
    for group in (kinds.KINDS, kinds.TAGS, kinds.CHECKS, kinds.PRACTICE):
        for item in group:
            for field in ("name", "short", "line", "reason", "plural"):
                if field in item:
                    assert set(item[field]) == {"en", "fr", "zh", "pt"}, (item["id"], field)


def test_home_in_chinese_and_portuguese():
    zh = client("zh").get("/").text
    assert '<html lang="zh-Hans"' in zh and "您想找哪种住宿？" in zh and "都市绿洲与精品酒店" in zh
    assert "找到您出发的理由。" in zh and "查找住处" in zh and "我们目前正处于公测阶段。" in zh  # beta, 19 Dec 2026
    pt = client("pt").get("/").text
    assert '<html lang="pt-BR"' in pt and "Que tipo de estadia você procura?" in pt and "Praias, lagos e lagoas" in pt
    assert "Encontre seu motivo para ir." in pt and "Encontrar sua estadia" in pt and "Gerenciar reserva" in pt


def test_the_switcher_offers_four_languages_in_their_own_words():
    page = client("en").get("/").text
    for code, name in (("en", "English"), ("fr", "Français"), ("zh", "中文"), ("pt", "Português")):
        assert f'href="/?lang={code}"' in page and f">{name}</a>" in page  # straight to the address (10 Dec 2026)
    # Old switch links still work.
    r = TestClient(app).get("/lang/zh", params={"next": "/where?kind=water"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/where?kind=water" and "lang=zh" in r.headers["set-cookie"]


def test_the_browser_languages_are_read_in_order():
    def first_language(header: str) -> str:
        page = TestClient(app).get("/", headers={"accept-language": header}).text
        return re.search(r'<html lang="([^"]+)"', page).group(1)
    assert first_language("zh-CN,zh;q=0.9,en;q=0.8") == "zh-Hans"
    assert first_language("pt-BR,pt;q=0.9") == "pt-BR"
    assert first_language("de-DE,fr;q=0.8") == "fr"
    assert first_language("de-DE") == "en"


def test_dates_money_and_lists_in_each_language():
    try:
        i18n.use("zh")
        assert i18n.money(1280.5) == "US$1,280.50" and i18n.fdate("2026-12-10", "weeklong") == "2026年12月10日 周四"
        assert i18n.frange("2026-12-23", "2026-12-26") == "12月23日–26日" and i18n.join(["英语", "法语", "斯瓦希里语"]) == "英语、法语和斯瓦希里语"
        assert i18n.tn(3, "1 night", "{n} nights") == "3 晚" and i18n.t("Speaks {langs}", langs="英语") == "会说英语"
        i18n.use("pt")
        assert i18n.money(1280.5) == "US$\xa01.280,50" and i18n.number(66670) == "66.670" and i18n.pct(7.5) == "7,5%"
        assert i18n.fdate("2026-12-10", "weeklong") == "qui., 10 de dez. de 2026" and i18n.frange("2026-12-23", "2026-12-26") == "23–26 de dez."
        assert i18n.tn(1, "1 night", "{n} nights") == "1 noite" and i18n.join(["inglês", "francês"]) == "inglês e francês"
    finally:
        i18n.use("en")


def test_messages_to_hosts_stay_in_a_language_they_read():
    # Hosts in Rwanda, Benin and Côte d'Ivoire read English or French; a Chinese or Portuguese visitor's opening
    # line to the host is written in English (they can add their own words).
    from datetime import date, timedelta

    from fichua.services.dates import Stay
    from fichua.services import enquiries
    stay = Stay(check_in=date.today() + timedelta(days=10), check_out=date.today() + timedelta(days=12), guests=2, rooms=1)
    for lang in ("zh", "pt"):
        text = enquiries.message({"name": "Kivu Lodge"}, stay, "FCH-TEST01", lang=lang)
        assert text.startswith("Hello") and "Kivu Lodge" in text


def test_review_of_29_nov_legal_line_and_fonts():
    # The checkout's legal line is one sentence per language, links inside, in each language's word order.
    from pathlib import Path
    legal = "By paying, you accept the {terms} and this room’s cancellation policy. The {privacy} explains how we use your details."
    assert 't("' + legal + '", terms=terms_link, privacy=privacy_link)|safe' in Path("fichua/templates/pages/checkout.html").read_text(encoding="utf-8")
    try:
        i18n.use("zh")
        assert i18n.t(legal, terms="<a>T</a>", privacy="<a>P</a>") == "付款即表示您接受<a>T</a>以及此客房的取消政策。<a>P</a>说明了我们如何使用您的信息。"
        i18n.use("pt")
        assert i18n.t(legal, terms="<a>T</a>", privacy="<a>P</a>").startswith("Ao pagar, você aceita os <a>T</a> e a política")
    finally:
        i18n.use("en")
    # Google Fonts never holds the page back (it is blocked in mainland China); Chinese uses one typeface family.
    page = client("zh").get("/").text
    assert 'media="print" onload="this.media=\'all\'"' in page
    tokens = Path("public/static/css/tokens.css").read_text(encoding="utf-8")
    assert '--font-display: "EB Garamond", var(--font-cjk-sans), sans-serif;' in tokens and "--tracking-display: 0;" in tokens
