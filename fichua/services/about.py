"""Who Fichua is, in the founder's words (14 Dec 2026), for travellers, search engines and AI assistants.

The definition is the founder's sentence, word for word but for "secure" (their "secured"): the home page and About
show it, Help answers "What is Fichua?" with it, the Organization data and the home page's description repeat it, and
/facts and /llms.txt quote it. It says where Fichua is open, so it moves with destinations.COUNTRIES: when a country
opens, change WHERE in all four languages (tests/test_discoverability.py checks that the two agree).

Everything here is what the product does today: the fee comes out of the host's price (services/bookings.py), taxes are
added line by line and paid by Fichua (services/taxes.py), the five checks (services/kinds.py), owner pricing as the
owners' page states it (partners/landing.html). Lines the site already has stay in templates as t() strings, so they
read the same everywhere; the new ones live here in four languages, read with i18n.pick, like kinds.py.
"""
from __future__ import annotations

from .. import i18n

LANGS = ("en", "fr", "zh", "pt")

WHAT = {
    "en": "Fichua is a safe, secure and transparent booking platform for small, independent hotels and lodges.",
    "fr": "Fichua est une plateforme de réservation sûre, sécurisée et transparente pour les petits hôtels et lodges "
          "indépendants.",
    "zh": "Fichua 是一个安全、有保障且透明的预订平台，专为小型独立酒店与民宿而设。",
    "pt": "A Fichua é uma plataforma de reservas segura, protegida e transparente para pequenos hotéis e lodges "
          "independentes.",
}
WHERE = {  # keep in step with destinations.COUNTRIES ("soon")
    "en": "Currently onboarding in Rwanda. Botswana, Benin and Côte d’Ivoire coming soon.",
    "fr": "Ouverture en cours au Rwanda. Le Botswana, le Bénin et la Côte d’Ivoire arrivent bientôt.",
    "zh": "目前卢旺达房东入驻中，博茨瓦纳、贝宁和科特迪瓦即将推出。",
    "pt": "Em fase de abertura em Ruanda. Botsuana, Benin e Costa do Marfim em breve.",
}
DEFINITION = {code: WHAT[code] + ("" if code == "zh" else " ") + WHERE[code] for code in LANGS}

# Our story, on the home page and About: the founder's own draft (15 Dec 2026), made bolder at their request. It
# replaced "Good should travel.", the four lines under it and the older mission sentence, which said the same things;
# the motto "Our currency is trust." (a t() string) is its title and "Fichua is Swahili for…" still closes it. Each
# sentence is true today: the money panel shows what the traveller pays, what the host receives and Fichua's fee, and
# the host sees the same booking; payment is in full, through Stripe, with no account; travellers can message their
# host on WhatsApp before booking. Booking itself stays on Fichua (Help: "Can I book with the host directly?").
STORY_LEDE = {
    "en": "We exist to put small, independent hotels and lodges on the map, and travellers in touch with the people who "
          "run them.",
    "fr": "Nous existons pour mettre en lumière les petits hôtels et lodges indépendants, et pour relier les voyageurs à "
          "celles et ceux qui les font vivre.",
    "zh": "我们存在的意义，是让小型独立酒店与民宿被看见，让旅客与经营它们的人直接相连。",
    "pt": "Existimos para colocar no mapa pequenos hotéis e lodges independentes, e os viajantes em contato com quem "
          "cuida deles.",
}
STORY = [
    {"en": "Booking online should hide nothing. You see what you pay, what your host receives and our fee. Your host "
           "sees the same numbers.",
     "fr": "Réserver en ligne ne devrait rien cacher. Vous voyez ce que vous payez, ce que reçoit votre hôte et notre "
           "commission. Votre hôte voit les mêmes chiffres.",
     "zh": "在线预订不该有任何隐藏。您支付多少、房东收到多少、我们的佣金是多少，都清清楚楚，房东看到的也是同样的数字。",
     "pt": "Reservar on-line não deveria esconder nada. Você vê quanto paga, quanto seu anfitrião recebe e qual é a "
           "nossa comissão. Seu anfitrião vê os mesmos números."},
    {"en": "Every payment is secure, and booking takes a few minutes. Want to talk to your host directly? Go ahead.",
     "fr": "Chaque paiement est sécurisé, et réserver ne prend que quelques minutes. Envie de parler directement à votre "
           "hôte ? Allez-y.",
     "zh": "每一笔付款都安全可靠，几分钟即可完成预订。想直接和房东沟通？没问题。",
     "pt": "Todo pagamento é seguro, e a reserva leva poucos minutos. Quer falar direto com seu anfitrião? Fique à "
           "vontade."},
    {"en": "We champion conscious, responsible tourism: good for the people who host you, and for the places they call "
           "home.",
     "fr": "Nous défendons un tourisme conscient et responsable : bon pour les personnes qui vous accueillent, et "
           "pour les lieux qu’elles habitent.",
     "zh": "我们倡导有意识、负责任的旅行：既善待接待您的人，也善待他们的家园。",
     "pt": "Defendemos um turismo consciente e responsável: bom para quem recebe você e para os lugares onde vive."},
]

# The home page in search results (title under 60 characters, description under 160) and in link previews.
HOME_TITLE = {
    "en": "Fichua – Independent boutique hotels & lodges in Africa",
    "fr": "Fichua – Boutiques-hôtels et lodges indépendants en Afrique",
    "zh": "Fichua – 非洲独立精品酒店与民宿",
    "pt": "Fichua – Hotéis-boutique e lodges independentes na África",
}
SHORT = {
    "en": "Safe, secure and transparent booking for small, independent hotels and lodges. Now onboarding in Rwanda; "
          "Botswana, Benin and Côte d’Ivoire coming soon.",
    "fr": "Réservation sûre, sécurisée et transparente de petits hôtels et lodges indépendants. Ouverture au Rwanda ; "
          "Botswana, Bénin et Côte d’Ivoire bientôt.",
    "zh": "安全、有保障且透明地预订小型独立酒店与民宿。卢旺达房东入驻中；博茨瓦纳、贝宁和科特迪瓦即将推出。",
    "pt": "Reservas seguras, protegidas e transparentes de pequenos hotéis e lodges independentes. Abrindo em Ruanda; "
          "Botsuana, Benin e Costa do Marfim em breve.",
}
STAYS_DESC = {
    "en": "Find small, independent hotels and lodges by type of stay: urban oasis, farm stays, history and heritage, "
          "wild nature, and beaches, lakes and lagoons.",
    "fr": "Trouvez de petits hôtels et lodges indépendants par type de séjour : oasis urbaine, ferme, histoire et "
          "patrimoine, nature, plages, lacs et lagunes.",
    "zh": "按住宿类型查找小型独立酒店与民宿：都市绿洲、农庄住宿、历史与遗产、荒野自然，以及海滩、湖泊与潟湖。",
    "pt": "Encontre pequenos hotéis e lodges independentes por tipo de estadia: oásis urbano, fazendas, história e "
          "patrimônio, natureza, praias, lagos e lagoas.",
}

# About (/about)
ABOUT_NAME = {"en": "About Fichua", "fr": "À propos de Fichua", "zh": "关于 Fichua", "pt": "Sobre a Fichua"}
ABOUT_TITLE = {
    "en": "About Fichua · Independent hotels & lodges, built at MIT",
    "fr": "À propos de Fichua · Hôtels indépendants, conçu au MIT",
    "zh": "关于 Fichua · 诞生于麻省理工学院的独立酒店与民宿平台",
    "pt": "Sobre a Fichua · Hotéis independentes, criado no MIT",
}
ABOUT_DESC = {
    "en": "Fichua is a safe, secure and transparent booking platform for small, independent hotels and lodges, built "
          "at MIT. Our checks, our fees, and where we are.",
    "fr": "Fichua, plateforme de réservation sûre, sécurisée et transparente pour petits hôtels et lodges "
          "indépendants, conçue au MIT. Nos vérifications, nos frais.",
    "zh": "Fichua 是一个安全、有保障且透明的预订平台，专为小型独立酒店与民宿而设，诞生于麻省理工学院。了解我们的审核、收费和所在地区。",
    "pt": "A Fichua é uma plataforma de reservas segura, protegida e transparente para pequenos hotéis e lodges "
          "independentes, criada no MIT. Verificações e taxas.",
}
FEES_TITLE = {"en": "What we charge", "fr": "Ce que nous facturons", "zh": "我们如何收费", "pt": "O que cobramos"}
HOST_FEES = {  # {pct}: the commission the owners' page shows (Admin → Settings)
    "en": "Hosts pay a monthly subscription equal to one night’s rate at their place, plus {pct} commission on the "
          "bookings Fichua brings them. In the pilot phase, hosts pay nothing for their first three months, and nothing "
          "until we’ve delivered their first ten bookings.",
    "fr": "Les hôtes paient un abonnement mensuel égal au prix d’une nuit chez eux, plus une commission de {pct} sur les "
          "réservations que Fichua leur apporte. Pendant la phase pilote, ils ne paient rien les trois premiers mois, "
          "et rien tant que nous ne leur avons pas apporté leurs dix premières réservations.",
    "zh": "房东每月支付相当于其住处一晚房价的订阅费，另加 Fichua 为其带来的预订的 {pct} 佣金。试点阶段，房东头三个月"
          "无需付费，并且在我们为其带来前十笔预订之前也无需付费。",
    "pt": "Os anfitriões pagam uma assinatura mensal igual a uma diária em sua acomodação, mais {pct} de comissão sobre "
          "as reservas que a Fichua traz. Na fase piloto, não pagam nada nos três primeiros meses, nem até entregarmos "
          "as dez primeiras reservas.",
}
RANKING_TITLE = {"en": "How places are ordered", "fr": "Comment les lieux sont classés", "zh": "住处如何排序",
                 "pt": "Como as acomodações são ordenadas"}
# Under a search that finds nothing when there is no wider search to offer (15 Dec 2026): the same words as the
# results page's note, without its "Try:".
CHECKED_ONLY = {
    "en": "We only list places our team has checked, so the choice is smaller.",
    "fr": "Nous ne listons que des lieux vérifiés par notre équipe : le choix est plus restreint.",
    "zh": "我们只上架经团队核查的住处，所以选择会少一些。",
    "pt": "Só anunciamos acomodações verificadas pela nossa equipe, por isso há menos opções.",
}
WHERE_TITLE = {"en": "Where we are", "fr": "Où nous sommes", "zh": "我们所在的地区", "pt": "Onde estamos"}
FACTS_NAME = {"en": "Fichua in facts", "fr": "Fichua en faits", "zh": "Fichua 事实一览", "pt": "A Fichua em fatos"}
FACTS_LINE = {"en": "Plain text in English, for AI assistants and the press",
              "fr": "Texte brut en anglais, pour les assistants IA et la presse",
              "zh": "英文纯文本，供 AI 助手和媒体参考",
              "pt": "Texto simples em inglês, para assistentes de IA e imprensa"}

# How it works (/how-it-works)
HOW_NAME = {"en": "How it works", "fr": "Comment ça marche", "zh": "使用方式", "pt": "Como funciona"}
HOW_H1 = {"en": "How Fichua works", "fr": "Comment fonctionne Fichua", "zh": "Fichua 如何运作",
          "pt": "Como a Fichua funciona"}
HOW_TITLE = {
    "en": "How Fichua works · Book independent hotels and lodges",
    "fr": "Comment fonctionne Fichua · Réserver un hôtel indépendant",
    "zh": "Fichua 如何运作 · 预订小型独立酒店与民宿",
    "pt": "Como a Fichua funciona · Reserve hotéis independentes",
}
HOW_DESC = {
    "en": "How booking on Fichua works for travellers and hosts: ask your host on WhatsApp, pay in full securely, see "
          "every tax and our fee, no account needed.",
    "fr": "Comment réserver sur Fichua, pour les voyageurs et les hôtes : écrire à l’hôte sur WhatsApp, payer en toute "
          "sécurité, voir chaque taxe, sans compte.",
    "zh": "旅客和房东如何使用 Fichua：预订前在 WhatsApp 上询问房东，安全地全额付款，每项税费和我们的费用一目了然，无需注册账户。",
    "pt": "Como reservar na Fichua, para viajantes e anfitriões: fale com o anfitrião no WhatsApp, pague com segurança, "
          "veja cada taxa, sem precisar de conta.",
}
TRAVELLER_STEPS = [
    {"title": {"en": "Choose your kind of stay", "fr": "Choisissez votre type de séjour", "zh": "选择住宿类型",
               "pt": "Escolha seu tipo de estadia"},
     "text": {"en": "Pick one or two of the five types of stay, and your dates if you know them.",
              "fr": "Choisissez un ou deux des cinq types de séjour, et vos dates si vous les connaissez.",
              "zh": "从五种住宿类型中选一到两种，知道日期的话也可以填上。",
              "pt": "Escolha um ou dois dos cinco tipos de estadia e, se já souber, suas datas."},
     "then": "Our team reviews every place before it can take bookings."},
    {"title": {"en": "Ask your host", "fr": "Posez vos questions à l’hôte", "zh": "询问房东",
               "pt": "Pergunte ao anfitrião"},
     "then": "Ask your host on WhatsApp before you book."},
    {"title": {"en": "Book and pay in full", "fr": "Réservez et payez en une fois", "zh": "预订并全额付款",
               "pt": "Reserve e pague o total"},
     "text": {"en": "No account needed: just your name, email and WhatsApp number. You see each tax and the refund "
                    "rules for your dates before you pay.",
              "fr": "Sans compte : votre nom, votre e-mail et votre numéro WhatsApp suffisent. Vous voyez chaque taxe et "
                    "les conditions de remboursement pour vos dates avant de payer.",
              "zh": "无需注册账户：只需姓名、电子邮箱和 WhatsApp 号码。付款前即可看到每一项税费以及您所选日期的退款规则。",
              "pt": "Sem conta: basta seu nome, e-mail e número de WhatsApp. Você vê cada taxa e as regras de reembolso "
                    "para suas datas antes de pagar."}},
    {"title": {"en": "Arrive", "fr": "Arrivez", "zh": "入住", "pt": "Chegue"},
     "then": "Check-in and check-out times and house rules are on the place’s page and on your booking. On your "
             "booking page, Show at the door puts your booking on one screen."},
]
HOST_STEPS = [
    {"title": {"en": "Join with an invitation", "fr": "Rejoignez-nous sur invitation", "zh": "受邀加入",
               "pt": "Entre com um convite"},
     "text": {"en": "Fichua invites each hotel and lodge personally, with a code.",
              "fr": "Fichua invite chaque hôtel et lodge personnellement, avec un code.",
              "zh": "Fichua 亲自邀请每一家酒店和民宿，并提供邀请码。",
              "pt": "A Fichua convida cada hotel e lodge pessoalmente, com um código."}},
    {"title": {"en": "Tell your story", "fr": "Racontez votre histoire", "zh": "讲述您的故事", "pt": "Conte sua história"},
     "text": {"en": "Your page, in your words and with your photos. You set your prices, rooms, closed dates and "
                    "cancellation rules.",
              "fr": "Votre page, avec vos mots et vos photos. Vous fixez vos prix, vos chambres, vos dates de fermeture "
                    "et vos conditions d’annulation.",
              "zh": "用您自己的文字和照片打造专属页面。价格、房型、停业日期和取消规则都由您设定。",
              "pt": "Sua página, com suas palavras e suas fotos. Você define preços, quartos, datas fechadas e regras de "
                    "cancelamento."}},
    {"title": {"en": "We review your place", "fr": "Nous examinons votre établissement", "zh": "我们审核您的住处",
               "pt": "Revisamos sua acomodação"},
     "then": "Our team reviews every place before it can take bookings: five checks, each with its date and how it "
             "was done, in person or from a distance."},
    {"title": {"en": "Welcome your guests", "fr": "Accueillez vos voyageurs", "zh": "迎接您的客人",
               "pt": "Receba seus hóspedes"},
     "text": {"en": "Guests pay in full when they book, so a no-show never costs you the room. Fichua pays you your "
                    "share and pays the taxes to the authorities.",
              "fr": "Les voyageurs paient tout à la réservation : une absence ne vous coûte jamais la chambre. Fichua "
                    "vous verse votre part et paie les taxes aux autorités.",
              "zh": "客人预订时即全额付款，因此即使客人未到，您也不会损失房费。Fichua 向您支付您应得的部分，并向有关部门缴纳税费。",
              "pt": "Os hóspedes pagam o total ao reservar, então um não comparecimento nunca lhe custa o quarto. A Fichua "
                    "repassa sua parte e paga os impostos às autoridades."}},
]
PRICE_TITLE = {"en": "What a booking costs", "fr": "Ce que coûte une réservation", "zh": "预订费用如何构成",
               "pt": "Quanto custa uma reserva"}

# Help: questions about Fichua itself, first on the page (and in its FAQPage data).
FAQ = {
    "what": {"en": "What is Fichua?", "fr": "Qu’est-ce que Fichua ?", "zh": "Fichua 是什么？", "pt": "O que é a Fichua?"},
    "checks": {"en": "How are places checked?", "fr": "Comment les établissements sont-ils vérifiés ?",
               "zh": "住处是如何审核的？", "pt": "Como as acomodações são verificadas?"},
    "safe": {"en": "Is it safe to book on Fichua?", "fr": "Est-il sûr de réserver sur Fichua ?",
             "zh": "在 Fichua 上预订安全吗？", "pt": "É seguro reservar na Fichua?"},
    "where": {"en": "Where can I book with Fichua?", "fr": "Où peut-on réserver avec Fichua ?",
              "zh": "可以在哪些地方通过 Fichua 预订？", "pt": "Onde posso reservar com a Fichua?"},
    "money": {"en": "How does Fichua make money?", "fr": "D’où viennent les revenus de Fichua ?",
              "zh": "Fichua 如何盈利？", "pt": "Como a Fichua ganha dinheiro?"},
    "list": {"en": "Can I list my hotel or lodge on Fichua?", "fr": "Puis-je proposer mon hôtel ou mon lodge sur Fichua ?",
             "zh": "我可以在 Fichua 上发布我的酒店或民宿吗？", "pt": "Posso anunciar meu hotel ou lodge na Fichua?"},
}
LIST_ANSWER = {
    "en": "Yes, if you run a small, independent hotel or lodge. Fichua invites each place personally, with a code, and "
          "nothing goes live until our team has reviewed it.",
    "fr": "Oui, si vous tenez un petit hôtel ou un lodge indépendant. Fichua invite chaque établissement personnellement, "
          "avec un code, et rien n’est publié avant que notre équipe l’ait examiné.",
    "zh": "可以，只要您经营的是小型独立酒店或民宿。Fichua 会亲自邀请每一家住处并提供邀请码；在我们的团队审核之前，任何内容都不会上线。",
    "pt": "Sim, se você administra um pequeno hotel ou lodge independente. A Fichua convida cada acomodação "
          "pessoalmente, com um código, e nada entra no ar antes que nossa equipe a revise.",
}

FACTS_CHECKED = "14 December 2026"  # change it whenever facts_text() changes


def host_fees(pct_text: str) -> str:
    return i18n.pick(HOST_FEES).replace("{pct}", pct_text)


def facts_text(base: str, kinds_list: list[dict], checks: list[dict], commission: str) -> str:
    """/facts: who Fichua is, in plain English, one fact a line, for AI assistants, the press and anyone quoting us.
    Only what the site itself says and does."""
    types = "; ".join(k["name"]["en"] for k in kinds_list)
    five = "; ".join(c["name"]["en"] for c in checks)
    lines = [
        "Fichua: facts",
        f"Checked: {FACTS_CHECKED}. Source: {base}/facts",
        "",
        f"What Fichua is: {DEFINITION['en']}",
        "Name: Fichua is Swahili for “to reveal, to uncover”.",
        "Motto: Our currency is trust.",
        f"Website: {base}",
        "Built at: the Massachusetts Institute of Technology (MIT), with support from the MIT Sandbox Innovation Fund "
        "and the MIT Kuo Sharper Center for Prosperity and Entrepreneurship.",
        "Mission: we put small, independent hotels and lodges on the map, connect them with conscious travellers, bring "
        "them more bookings and champion sustainable, responsible tourism.",
        f"Where: {WHERE['en']}",
        f"Types of stay: {types}.",
        f"How places are checked: the Fichua team reviews every place before it can take bookings. The Fichua Standard "
        f"has five checks, each dated on the place’s page: {five}. Visiting the place and taking its photos are always "
        "done on site; the owner’s identity, the business licence and the WhatsApp number may be checked from a "
        "distance.",
        "Booking: no account needed (name, email and WhatsApp number). Travellers can message the host on WhatsApp "
        "before they book. Bookings and payments go through Fichua only. Travellers pay in full when they book; Stripe "
        "processes card payments, and Fichua never sees or stores the full card number.",
        "Price: one total price in US dollars: the host’s price plus each tax due on the stay, shown line by line "
        "before paying. Fichua collects the taxes and pays them to the authorities. Fichua’s fee is paid by the host "
        "and never added to the traveller’s price.",
        f"Hosts’ fees: a monthly subscription equal to one night’s rate at the place, plus {commission} commission on "
        "the bookings Fichua brings. Pilot phase: no fees for the first three months, and none until Fichua has "
        "delivered the first ten bookings.",
        "Ranking: best match first, then the most checked. No one can pay to rank higher.",
        "Reviews and ratings: none are shown yet.",
        "Languages: English, French, Chinese (Simplified) and Portuguese.",
        "",
        f"About: {base}/about",
        f"How it works: {base}/how-it-works",
        f"Help and questions: {base}/help",
        f"Destinations: {base}/destinations",
        f"Taxes on stays: {base}/taxes",
        f"For hotels and lodges: {base}/partners",
        "",
    ]
    return "\n".join(lines)


def llms_text(base: str) -> str:
    """/llms.txt (llmstxt.org): what Fichua is and where its key pages are, for AI assistants."""
    return "\n".join([
        "# Fichua",
        "",
        f"> {DEFINITION['en']}",
        "",
        "Fichua is built at MIT. Fichua is Swahili for “to reveal, to uncover”; the motto is “Our currency is trust.” "
        "Travellers book at one total price with every tax shown, can message their host on WhatsApp before booking, "
        "and pay in full through Fichua. The Fichua team reviews every place before it can take bookings (five dated "
        "checks), and no one can pay to rank higher. Traveller pages are in English, French (?lang=fr), Chinese "
        "(?lang=zh) and Portuguese (?lang=pt).",
        "",
        "## Key pages",
        "",
        f"- [Facts]({base}/facts): Fichua in plain-text facts, one a line",
        f"- [About Fichua]({base}/about): who we are, built at MIT, the five checks, what we charge, no paid ranking",
        f"- [How it works]({base}/how-it-works): booking for travellers, joining for hosts, what a booking costs",
        f"- [Help and questions]({base}/help): booking, changes and cancelling, payment, what we check and how",
        f"- [Destinations]({base}/destinations): {WHERE['en']}",
        f"- [Places to stay]({base}/stays): every place open for bookings",
        f"- [Taxes on stays]({base}/taxes): every tax by country, who receives it and how Fichua pays it",
        f"- [For hotels and lodges]({base}/partners): how independent places join Fichua",
        "",
        "## Optional",
        "",
        f"- [Terms]({base}/terms)",
        f"- [Privacy]({base}/privacy)",
        f"- [Sitemap]({base}/sitemap.xml)",
        "",
    ])
