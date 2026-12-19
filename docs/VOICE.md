# How Fichua speaks

Written 27 Nov 2026, with the site-wide copy rewrite. Use it for every new sentence, in English and French.

## Who reads us, and when

Travellers decide in steps: **where (the country) → what kind of stay → when and how many → which place → can I
trust it → book** (the country first since 19 Dec 2026, the founder's call; the kind of stay led before).
Each page answers the question of its step, and nothing else. The doubt that stops a booking (the total,
the fee, the refund, "is this real?") is answered where it comes up, in one sentence.

Owners read us between guests, often on a phone. They want to know: will it bring bookings, what does it
cost, what do I keep control of, how much work is it.

## Rules

1. **Travellers' words, not ours.** Hotel, lodge, stay, room, price, booking. Never inventory, listing,
   OTA, conversion. Travellers see "Fichua’s fee"; owners see "commission".
2. **One word for one thing** (table below). A second word makes people think it is a second thing.
3. **Buttons say what happens next**: verb + object. "See rooms and book", "Pay $160 and confirm",
   "Next: where and when". Never "Submit", "Continue" or "Click here".
4. **Short.** One idea per sentence, about 20 words at most. Contractions are fine (you’re, it’s,
   don’t). No "please", "simply", "just", "seamless", "unique".
5. **We is the Fichua team; your host is the person who runs the place.** Speak to "you".
6. **Only promise what is live.** Mobile money says "coming soon". No urgency we can’t prove, no claim
   about ranking beyond the rule: best match first, then the most checked, and no one can pay to rank higher.
7. **Typography.** Curly apostrophes and quotes (’ “ ”). British spelling (travellers, cancelled). Prices
   as $160. In `fr.py`, the space before : ; ? ! is typed as an ordinary space; the table adds the thin
   no-break space French needs.
8. **French uses vous**, and the same one-word-per-thing rule: séjour, hôte, réservation, référence Fichua,
   commission de Fichua.
9. **Chinese (Simplified, since 29 Nov 2026) uses 您**, full-width punctuation (，。：？“”), and a space between
   Chinese and Latin words or numbers ("Fichua 认证", "3 晚"). Small independent places are 酒店与民宿 in titles
   and promises (民宿 is what Chinese travellers search for), 住处 when counting or naming one. Type: one modern
   Chinese typeface for headings and text on every device (PingFang, Microsoft YaHei, Noto Sans CJK; no serif that
   only some devices have), line spacing 1.3 for headings and 1.7 for text, no tracking, no slanted characters.
10. **Portuguese (Brazilian, since 29 Nov 2026) speaks to você** without saying it, and "a Fichua" is
   feminine, like "a empresa". Amounts read "US$ 118"; dates "qui., 10 de dez.".
11. **Sentences with links stay whole**: write "By paying, you accept the {terms}…" with the links as values,
   never fragments around them, so each language keeps its own word order.
12. **Every new sentence goes into all four tables** (`fichua/fr.py`, `zh.py`, `pt.py`): a test fails if
   one is missing or loses a {value}. Messages to hosts and the WhatsApp messages stay in English or French,
   the languages hosts read and Meta has approved.

## Vocabulary

| Say | Not | French | Chinese | Portuguese |
|---|---|---|---|---|
| type of stay (the five) | kind of place, category | type de séjour | 住宿类型 | tipo de estadia |
| place (a hotel or lodge) | property, listing | lieu | 住处 (titles: 酒店与民宿) | acomodação |
| host | operator, owner (to travellers) | hôte | 房东 | anfitrião |
| Manage booking (menu, WhatsApp) | My trips, Bookings | Gérer ma réservation | 管理预订 | Gerenciar reserva |
| Find your booking (the form) | Look up | Retrouver votre réservation | 查找您的预订 | Encontre sua reserva |
| Fichua reference | booking code, PNR | référence Fichua | Fichua 预订号 | código Fichua |
| total price, all-in | rate, from-price | prix total, tout compris | 总价、全包价格 | preço total, com tudo incluído |
| Fichua’s fee | commission, service charge | commission de Fichua | Fichua 佣金 | comissão da Fichua |
| Beta: “We’re currently beta testing” (since 19 Dec 2026, the founder’s words) | Test mode, pilot, sandbox, demo | Bêta : « Nous sommes actuellement en phase de test bêta » | 公测：我们目前正处于公测阶段 | Beta: “No momento, estamos em fase de testes beta” |
| Inspected in person, Verified remotely (the seals, since 5 Dec 2026), the five checks | vetted, certified, Fichua Verified | Inspecté sur place, Vérifié à distance, les cinq contrôles | 实地检查、远程核验、五项核查 | Inspecionado pessoalmente, Verificado a distância, as cinco verificações |
| Help & contact; "We are here to help." (the brief's line, word for word) | support centre, FAQ | Aide et contact ; « Nous sommes là pour vous aider. » | 帮助与联系；“我们在这里为您提供帮助。” | Ajuda e contato; "Estamos aqui para ajudar." |
| The pillars: Book · Hotels & stays; Explore · Destinations; Connect · Meet the hosts (since 5 Dec 2026). A country's name keeps its own little word in each language: "in Rwanda" is translated whole | Discover, Community | Réserver · Hôtels et séjours ; Explorer · Destinations ; Rencontrer · Nos hôtes (au Rwanda, au Bénin, en Côte d’Ivoire) | 预订 · 酒店与民宿；探索 · 目的地；交流 · 认识房东 | Reservar · Hotéis e estadias; Explorar · Destinos; Conectar · Conheça os anfitriões (em Ruanda, no Benin, na Costa do Marfim); a named host is "quem recebe você", never a gendered anfitrião |
| My bookings (the page a link by email opens, since 5 Dec 2026); "Lost your reference?" | My trips, account, log in | Mes réservations ; « Vous avez perdu votre référence ? » | 我的预订；“忘记预订号了？” | Minhas reservas; "Perdeu o seu código?" |
| taxes, paid to the authorities; "price before taxes" (the host's price); the tax's own name (Tourism tax, Stay tax, Municipal night tax) and the authority by name | levies, fees, surcharges, taxes and fees | taxes, versées aux autorités ; prix hors taxes ; taxes comprises | 税费，缴纳给政府机关；税前价格；已含税费 | impostos, pagos às autoridades; preço sem impostos; impostos incluídos |
| invitation code (owners) | access code | — (owner pages are English) | — | — |

## Search and sharing

Page titles lead with what people type into a search engine; a place is "Name, City"; results are "Type of stay ·
Where" (the results' own heading and chips follow the search: the country first). The home page puts the brand
first, since people look for Fichua by name: "Fichua – Independent boutique hotels & lodges in Africa". Titles stay
under 60 characters and descriptions under 160, in every language.

**The definition** (the founder, 14 Dec 2026), word for word wherever Fichua says what it is (the home page, About,
Help, the Organization data, /facts and /llms.txt; off-site profiles too): "Fichua is a safe, secure and transparent
booking platform for small, independent hotels and lodges. Currently onboarding in Rwanda. Botswana, Benin and
Côte d’Ivoire coming soon." Its four languages live in `fichua/services/about.py`; when a country opens, change its
second half there and the country's "soon" in `services/destinations.py` (a test checks they agree).

The five types of stay use the words travellers search (13 Dec 2026): Urban oasis & boutique hotels, Farm stays &
agro-tourism, History & heritage, Wild nature & community, Beach, lakes & lagoons. No bare green claim ("eco",
"green", "eco-friendly", "sustainable" as a label: EU rules since 27 Sep 2026); say what the team saw instead,
and call a place an ecolodge only on its own page, when it holds a recognised eco-label or shows its evidence.
French uses the words French speakers search: « nature », « déconnexion », « séjour à la ferme », « lodges
communautaires »; never « hôtel de charme » (the founder, 13 Dec 2026).

## Change with care

- **WhatsApp messages are Meta-approved templates** (`fichua/services/whatsapp_templates.py`). New wording
  needs a new template version and Meta’s approval (`scripts/whatsapp_templates.py`). That is why the menu
  says "Manage booking": the cancellation message points travellers there.
- **The founder’s lines stay word for word**: our story ("Our currency is trust." and the lines under it, in
  `services/about.py` since 15 Dec 2026; it took over from the older mission sentence, which /facts still quotes),
  "Fichua is Swahili for…", "What kind of stay
  are you looking for?", "Talk to your host directly. We take care of the rest.", "Built at MIT, for Africa
  first and the World", "Starting in Rwanda, Benin and Côte d’Ivoire", and the 7% line for owners.
