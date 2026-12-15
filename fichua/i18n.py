"""English, French, Chinese and Portuguese for the traveller pages (Brief 3 v3: complete and written by people).

Templates write the English sentence and wrap it: {{ t("Type of stay") }}, or with values,
{{ t("Ask {name}", name=host.name) }}. The other languages come from their tables (fr.py, zh.py, pt.py); a sentence
missing there shows in English. Chinese is Simplified (zh-Hans) and Portuguese is Brazilian (pt-BR), added
29 Nov 2026. The language is the visitor's choice (the switch sets a cookie), else ?lang=, else the browser's
languages in order. The partner portal and admin stay in English for now, and WhatsApp messages come in English or
French (Meta-approved templates).
"""
from __future__ import annotations

from contextvars import ContextVar
from datetime import date, datetime

from . import i18n_mobile_money
from .fr import FR, _typo
from .pt import PT
from .zh import ZH

# The mobile money lines of 15 Dec 2026 join the tables as if they were in fr.py, zh.py and pt.py (see their file).
FR.update({en: _typo(text) for en, text in i18n_mobile_money.FR.items()})
ZH.update(i18n_mobile_money.ZH)
PT.update(i18n_mobile_money.PT)

LANGS = ("en", "fr", "zh", "pt")
# Each language as it names itself in the switcher, its short label, and the code browsers use for fonts and speech.
NAMES = {"en": "English", "fr": "Français", "zh": "中文", "pt": "Português"}
SHORT = {"en": "EN", "fr": "FR", "zh": "中文", "pt": "PT"}
HTML_LANG = {"en": "en", "fr": "fr", "zh": "zh-Hans", "pt": "pt-BR"}
TABLES = {"fr": FR, "zh": ZH, "pt": PT}
ENGLISH_PATHS = ("/partners", "/admin")  # the partner portal and admin: English, whatever the visitor chose
_current: ContextVar[str] = ContextVar("lang", default="en")

_MONTHS = {"en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
           "fr": ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."],
           "zh": [f"{m}月" for m in range(1, 13)],
           "pt": ["jan.", "fev.", "mar.", "abr.", "maio", "jun.", "jul.", "ago.", "set.", "out.", "nov.", "dez."]}
_MONTHS_LONG = {"en": ["January", "February", "March", "April", "May", "June", "July", "August", "September",
                       "October", "November", "December"],
                "fr": ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
                       "octobre", "novembre", "décembre"],
                "zh": [f"{m}月" for m in range(1, 13)],
                "pt": ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro",
                       "outubro", "novembro", "dezembro"]}
_DAYS = {"en": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
         "fr": ["lun.", "mar.", "mer.", "jeu.", "ven.", "sam.", "dim."],
         "zh": ["周一", "周二", "周三", "周四", "周五", "周六", "周日"],
         "pt": ["seg.", "ter.", "qua.", "qui.", "sex.", "sáb.", "dom."]}
_DAYS_LONG = {"en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
              "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"],
              "zh": ["星期一", "星期二", "星期三", "星期四", "星期五", "星期六", "星期日"],
              "pt": ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado",
                     "domingo"]}
NBSP = " "  # thin no-break space before French ; : ! ? and %


def from_address(request) -> bool:
    """Whether the address alone sets the page's language (a ?lang= Fichua speaks, or an English-only portal), so the
    address shows everyone the same page; otherwise the page follows the visitor's cookie or browser."""
    return request.url.path.startswith(ENGLISH_PATHS) or request.query_params.get("lang") in LANGS


def lang_of(request) -> str:
    path = request.url.path
    if path.startswith(ENGLISH_PATHS):
        return "en"
    asked = request.query_params.get("lang")
    if asked in LANGS:
        return asked
    saved = request.cookies.get("lang")
    if saved in LANGS:
        return saved
    # The browser's languages in its own order ("zh-CN,zh;q=0.9,en;q=0.8"): the first one Fichua speaks.
    for part in (request.headers.get("accept-language") or "").split(","):
        code = part.split(";")[0].strip().lower()[:2]
        if code in LANGS:
            return code
    return "en"


def use(lang: str) -> str:
    lang = lang if lang in LANGS else "en"
    _current.set(lang)
    return lang


def current() -> str:
    return _current.get()


_visitor: ContextVar[str] = ContextVar("visitor", default="")


def set_visitor(country_iso: str | None) -> None:
    """The visitor's country (two letters), to show prices in their own currency first."""
    _visitor.set((country_iso or "").strip().upper()[:2])


def visitor() -> str:
    return _visitor.get()


def t(text: str, **values) -> str:
    table = TABLES.get(current())
    out = table.get(text, text) if table else text
    return out.format(**values) if values else out


def tn(n: int, one: str, many: str, **values) -> str:
    """'1 night' / '3 nights', translated: t(one or many) with n filled in. French counts 0 as singular
    ('0 lieu', English '0 places') wherever its singular has an {n} to fill."""
    singular = n == 1 or (n == 0 and current() == "fr" and "{n}" in FR.get(one, ""))
    return t(one if singular else many, n=n, **values)


def pick(value: dict) -> str:
    """{'en': …, 'fr': …} in the current language."""
    return value.get(current()) or value.get("en", "")


def fdate(value, style: str = "week") -> str:
    """week 'Thu 17 Dec' · short '17 Dec' · long '17 Dec 2026' · weeklong 'Thu 17 Dec 2026' · full 'Thursday 17 December'."""
    if not value:
        return ""
    if isinstance(value, str):
        value = date.fromisoformat(value[:10])
    if isinstance(value, datetime):
        value = value.date()
    lang = current()
    day, month = value.day, _MONTHS[lang][value.month - 1]
    wk = _DAYS[lang][value.weekday()]
    if lang == "zh":  # 12月17日 周四 · 2026年12月17日
        md = f"{value.month}月{day}日"
        return {"short": md, "long": f"{value.year}年{md}", "weeklong": f"{value.year}年{md} {wk}",
                "full": f"{md} {_DAYS_LONG[lang][value.weekday()]}"}.get(style, f"{md} {wk}")
    if lang == "pt":  # qui., 17 de dez. · 17 de dez. de 2026
        dm = f"{day} de {month}"
        return {"short": dm, "long": f"{dm} de {value.year}", "weeklong": f"{wk}, {dm} de {value.year}",
                "full": f"{_DAYS_LONG[lang][value.weekday()]}, {day} de {_MONTHS_LONG[lang][value.month - 1]}"
                }.get(style, f"{wk}, {dm}")
    if style == "short":
        return f"{day} {month}"
    if style == "long":
        return f"{day} {month} {value.year}"
    if style == "weeklong":
        return f"{wk} {day} {month} {value.year}"
    if style == "full":
        return f"{_DAYS_LONG[lang][value.weekday()]} {day} {_MONTHS_LONG[lang][value.month - 1]}"
    return f"{wk} {day} {month}"


def frange(start, end) -> str:
    """'17–20 Dec' in one month, '30 Dec – 2 Jan' across two (French: '17–20 déc.')."""
    if not start or not end:
        return ""
    if isinstance(start, str):
        start, end = date.fromisoformat(start[:10]), date.fromisoformat(end[:10])
    if (start.year, start.month) == (end.year, end.month):
        if current() == "zh":
            return f"{start.month}月{start.day}日–{end.day}日"
        return f"{start.day}–{fdate(end, 'short')}"
    return f"{fdate(start, 'short')} – {fdate(end, 'short')}"


def money(value, cents: bool | None = None) -> str:
    """'$1,280' or '$455.40'; in French '1 280 $' or '455,40 $'."""
    if value is None:
        return ""
    amount = float(value)
    whole = abs(amount - round(amount)) < 0.005
    digits = 0 if (whole if cents is None else not cents) else 2
    text = f"{amount:,.{digits}f}"
    lang = current()
    if lang == "fr":
        return text.replace(",", " ").replace(".", ",") + " $"
    if lang == "pt":  # US$ 1.280,50
        return "US$ " + text.replace(",", "_").replace(".", ",").replace("_", ".")
    if lang == "zh":  # US$1,280.50: a bare $ could be read as another dollar
        return "US$" + text
    return "$" + text


def number(value) -> str:
    text = f"{int(round(float(value))):,}"
    lang = current()
    if lang == "fr":
        return text.replace(",", " ")
    return text.replace(",", ".") if lang == "pt" else text


def pct(value) -> str:
    value = float(value)
    text = f"{value:g}"
    lang = current()
    if lang == "fr":
        return text.replace(".", ",") + NBSP + "%"
    return (text.replace(".", ",") + "%") if lang == "pt" else text + "%"


def join(items: list[str]) -> str:
    items = [i for i in items if i]
    if len(items) < 2:
        return "".join(items)
    lang = current()
    if lang == "zh":  # 甲、乙和丙
        return "、".join(items[:-1]) + "和" + items[-1]
    return ", ".join(items[:-1]) + {"fr": " et ", "pt": " e "}.get(lang, " and ") + items[-1]
