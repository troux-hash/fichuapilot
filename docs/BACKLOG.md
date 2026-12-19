# Fichua Product Backlog

Prioritisation: P1 = now, P2 = later. Each item is written so it can become a GitHub Issue.
Markets: Rwanda open to travellers; Botswana, Benin and Côte d'Ivoire coming soon, listed in that order since 19 Dec
2026. Hosts can sign up in Rwanda, Benin and Côte d'Ivoire; Botswana waits for its taxes, payouts and legal review.
Master currency USD (RWF / CFA shown alongside).

## 🚦 Go-live: the 7 critical items for a beta with one hotel in Rwanda (17 Dec 2026)

Rewritten on 17 Dec 2026 from the 13 Dec list, for the founder's question: what stands between Fichua and bookings at
its first hotel. The founder decided that day that **payments in Rwanda go through PawaPay, not Stripe**: guests pay
by mobile money (MTN MoMo, Airtel Money), and Stripe stays in test mode for the beta. Checked on fichua.co the same
day: 0 places, "Test mode" on every page, no way to reach the team in Help, and terms that name no company.

| # | Item | Why it's critical (17 Dec) | Who | Done when |
|---|---|---|---|---|
| 1 | Gate 0: legal and tax sign-off, for a Rwanda-only beta | The legal risk assessment (29 Nov) puts exposure at high from the first real payment. Open: the terms and privacy policy name only "Fichua", with no company details; guests' money would sit in Fichua's PawaPay balance, in Rwandan francs, until the host is paid (R2, now about PawaPay rather than Stripe Connect): may Fichua hold and pay it out, and where does PawaPay pay out Fichua's fee and the taxes collected for the Rwanda Revenue Authority; the 10 tax-adviser questions in [TAXES.md](TAXES.md); data protection: Rwanda's NCSA for this beta (ARTCI and APDP when Côte d'Ivoire and Benin open) | Founder, with counsel | Counsel's written go, or the list of what must change first |
| 2 | PawaPay tested in its sandbox | Mobile money has never run end to end: `.env` holds only a live token, kept aside until Gate 0, and the sandbox is a separate sign-up (dashboard.sandbox.pawapay.io) | Founder (a sandbox token in `.env` as `PAWAPAY_API_TOKEN`, never in chat); Claude (the test run) | A Rwanda payment, a failed one, a refund and a payout go through with MTN's and Airtel's test numbers |
| 3 | PawaPay live for Rwanda, with no card there | The live account had no payouts on 8 Dec, and the two live tokens pasted in chat that day should be revoked. The checkout still offers the Visa card first, and both the "Test mode" notice and live payouts to hosts wait for a live Stripe key (`payments.is_live`, `payouts.mobile_ready`). Mobile money has per-payment limits, so with no card a long stay could not be paid: the clearer message for that waits with item 6 | Founder (payouts switched on by PawaPay, a new live token, where PawaPay pays out Fichua's balance); Claude (Rwanda by mobile money only, "Test mode" and payouts tied to PawaPay, the live token on Vercel, checks), after items 1 and 2 | One small real booking paid by mobile money, its refund, and a payout reaching the hotel; "Test mode" gone |
| 4 | The first hotel, live | fichua.co lists 0 places: nothing can be booked, and search engines and AI assistants have no place to show. **19 Dec:** four places in Rwanda listed (QA round 11 below); still open for them: payout numbers, the five checks (only WhatsApp done) and their room details (R11-03) | Founder and team, in Admin; the host, in the partner portal | Approved with its five dated checks, real photos, rooms and rates, tax settings and its MTN MoMo or Airtel Money number for payouts (Admin → place); the partner terms accepted; a host who knows the portal and the FCH- code at the door; the franc rate in Admin → Settings current, since guests pay in francs at that rate |
| 5 | Fichua reachable: its own WhatsApp number and contact details | Messages go out from Meta's test number, which reaches at most 5 phones: real guests and hosts would get no confirmation, replies reach nobody (the site has no inbound handling), and the token shared in chat on 26 Nov should be replaced if it hasn't been. Admin → Settings on the live site has no WhatsApp number, contact email or legal name, so no page tells a traveller how to reach Fichua and payment alerts go nowhere. Still open from P1 #26: support hours, and a complaint and escalation process | Founder (the number, Meta's checks, Admin → Settings); Claude (the switch, tests) | A confirmation reaches a phone outside the test list, replies have an owner, Help shows how to reach the team, and a test alert arrives |
| 6 | A safety net and a clean build | On Supabase's free plan the database has no automatic backups, nothing tells anyone when the site fails, and no security headers are sent (R10-01). The unsaved 9 Dec edits in the project folder (R10-02: room editing in admin, the stay and checkout pages, translations) change the files item 3 needs, so they hold back item 3's checkout change and two PawaPay fixes (its translations into fr/zh/pt.py, and the message for an amount over the mobile money limit) | Claude (a nightly copy kept off Supabase, a health check that alerts, the headers); founder (where the copy lives; finish and ship the 9 Dec edits, or set them aside) | Last night's copy restores, a failed health check sends an alert, the headers are on, and the 9 Dec edits are shipped or set aside |
| 7 | The first travellers | A listed hotel doesn't book itself. With mobile money only, guests need an MTN MoMo or Airtel Money wallet in Rwanda: residents, regional visitors, or diaspora with a Rwandan number. A guest with only a card can't book a Rwandan place: to revisit before a wider launch | Founder, with the host | The first real booking is paid, the stay happens, and the guest's feedback is in |

Next, after these seven: email confirmations (13 Dec item 7: production has no email service; choose a sender whose
DNS set-up is CNAME records only, since Lovable cuts a typed TXT value at its first "="), and Stripe live only if
cards come back (other countries, or guests without mobile money).

## ✅ Shipped

| Area | Feature |
|---|---|
| Guest site | Three-question search, date presets, one-tap cities, recent searches, instant filters, hotel pages |
| Guest site | Futuristic "Aurora" design: dark glass, gradients, Sora + Manrope; responsive phone → laptop |
| Guest site | Full payment at booking (built-in test checkout; Stripe Checkout when a key is set), refunds on cancel |
| Guest site | Prices in USD with RWF / CFA equivalents; WhatsApp number at checkout; EN / FR message language |
| Partners | Join with an access code (email + password), hotel ID `FH-xxxxx` |
| Partners | Onboarding: details + map pin, photos (shrunk on the phone, sent in batches under the host's 4.5 MB request limit), room types + prices, policies, submit |
| Partners | Hotel Manager: calendar (prices, rooms to sell, closed dates, ranges, Fri/Sat), offline bookings, bookings list with payouts |
| Admin | Approvals with automatic anti-scam checks, per-hotel commission, request changes / reject |
| Admin | Finance: filters by period / hotel / country / source, totals, by-hotel table, payouts to send, Stripe links |
| Admin | Settings: default commission (7%), payout timing (immediate / after check-in / weekly), exchange rates, admin WhatsApp |
| Admin | Access codes (free Hotel Manager licence), WhatsApp outbox, Excel bulk upload |
| Platform | WhatsApp 3-way messages (guest, hotel, Fichua) after payment, cancellations, approval decisions |
| Platform | Daily payout job (Vercel Cron), portable Postgres schema with automatic column migrations |
| Trust | "Built at MIT" section with the MIT, MIT Sandbox and MIT Kuo Sharper Center logos in the guest footer, partner landing page and partner portal ([guide](BRAND_ASSETS.md)) |
| Guest site | Brief 3 v3: search starts with the kind of stay (five kinds), then where and when with dates optional; results grouped by kind, ranked by fit then verification (never price, fees or reply speed) |
| Guest site | Each place shows the five checks with their dates, its host, price and terms, where the money goes (host's share, Fichua's fee paid by the host) and how it runs (people, place, money) |
| Guest site | "Ask your host" page before WhatsApp: the message, the traveller's question, and the rule that booking and payment stay on Fichua |
| Guest site | Every traveller page in English and French (EN/FR switch, remembered; the browser's language on a first visit) |
| Guest site | "Starting in Rwanda, Benin and Côte d'Ivoire", with "Built at MIT, for Africa first and the World" in small type below |
| Partners | Kind of place and "good for" tags on the hotel details step; a home page with this month's questions, bookings, money, next arrivals and a share kit |
| Admin | The kind of place, the five checks with dates and how the place runs, recorded on the review page; catalogue depth by kind and country on the dashboard |
| Guest site | Design review, ten changes: "Demo place" labels, a pilot notice while payments are tests, the dated Verified seal, compact host-first cards with a money bar, local money first for local visitors, laptop layouts with compare |
| Trust | The MIT, MIT Sandbox and MIT Kuo Sharper Center logos, with MIT's written OK (26 Nov 2026), in the guest footer, the owners' page and the portal |
| Guest site | Home page, top to bottom: what "Fichua" means (Swahili for "to reveal, to uncover") and the mission; "What kind of stay are you looking for?"; the five kinds, each with a very short line; then "Talk to your host directly. We take care of the rest." with five icon points (book in minutes, confirmed instantly, ask before you book, secure payment, nothing hidden). English and French |
| Guest site | A picture on each kind's tile, credited under the tiles, until a fully checked real place of that kind has its own photo (design review F06). First chosen 27 Nov 2026 from the founder's brief. Redone 15 Dec 2026 from the founder's notes: a shaded terrace over a pool in a lush garden, like Hôtel Particulier in Côte d'Ivoire (urban, Unsplash); cocoa pods on the trees in Tiassalé, Côte d'Ivoire (farm stays, Commons, CC BY-SA 4.0); a painted wooden sculpture in a hotel garden in Abomey, Benin (heritage, CC BY-SA 4.0); a tented lodge in the Okavango Delta, Botswana (wild, CC BY-SA 4.0); thatched beach villas in Vilankulo, Mozambique (water, CC BY-SA 3.0). Every source page checked for licence, photographer and place; a place is named only where the source names it |
| Guest site | Site-wide copy rewrite, 27 Nov 2026 ([voice guide](VOICE.md)): one word for one thing ("type of stay", "Manage booking", "Test mode"), buttons that say what happens next ("Next: where and when", "Search", "See rooms and book"), page titles and description written for search engines, shorter money, payment and refund lines, natural WhatsApp openers, French that counts 0 as singular ("0 lieu"). The owners' page now speaks to the owner and says "invitation code" throughout |
| Guest site | Three narrated walkthrough videos, 27 Nov 2026, on the new design: booking a stay (3 min), working with Fichua for owners (2 min 49 s; rewritten 29 Nov to start with the pain points and why Fichua, then how it works and the built-in hotel manager, and end with pricing and the pilot offer) and behind the scenes for the Fichua team (2 min). A calm voice that speaks as a partner, made on this computer (Kokoro, open source); each under WhatsApp's 16 MB, plus a one-minute cut of each (56 to 57 s, for WhatsApp Status, Reels and Shorts). Made from a clean test copy, in `qa/2026-11-27-videos` |
| Partners | The share kit's WhatsApp message wraps long links on phones (it ran off the right edge with the live address) |
| Partners | Owners' page, 29 Nov 2026: the new pricing ("We grow with you": a monthly subscription equal to one night's rate, plus 7% commission) and the pilot offer (no fees for the first 3 months and until the first 10 bookings), with the hotel manager named as part of what owners get |
| Guest site | Four languages, 29 Nov 2026: Chinese (Simplified) and Portuguese (Brazilian) beside English and French on every traveller page: a language list in the header, the browser's languages read in order, dates and prices the way each language writes them (US$118 · US$ 118), Chinese fonts after the brand fonts, the five types of stay, tags, checks and hosts' languages translated. A test keeps the four tables complete. The partner portal and admin stay in English; messages to hosts and WhatsApp messages stay in English or French |
| Guest site | Chinese and Portuguese reviewed, 29 Nov 2026 (linguist's pass): 19 Chinese and 23 Portuguese sentences made clearer or more native (民宿 for small independent places; Brazilian usage such as Carteira digital, CNPJ/NIF, Reserva confirmada); the checkout's legal line is one sentence with its links inside in every language; Chinese uses one modern typeface on every device with Chinese line spacing and no tracking; Google Fonts no longer holds the page back (blocked in mainland China) |
| Partners | "List your place" in the phone menu, the 7% on the owners' page, "No code? Ask on WhatsApp", hotel details in three short parts |
| Admin | No place goes live without a phone and the dated "WhatsApp tested" check; a "Demo place" switch on the review page |
| Platform | Own address **https://fichua.co** (3 Dec 2026): links, canonical pages, the sitemap, calendar files and Stripe's return pages use it, and so does the Stripe webhook; fichuapilot.vercel.app serves the same site |
| Guest site | The new face, 5 Dec 2026 (step 1 of 4 of the December brief's upgrade): the new Fichua logo, the brief's palette (forest, sand, linen, ink, burnt orange) and fonts (Fraunces set soft, Plus Jakarta Sans), all through `tokens.css`; a header with the first of the brief's five pillars, Book (the others appear once their pages exist), and Help & contact and Manage booking on the right; the home page in the brief's order, search first (hero and search, four promises, the five types of stay, the three countries with the brief's lines, Our story, Why Fichua); counts from real places only, never demo ones; the footer on ink; a favicon, app icons, a home-screen manifest and a link-preview picture; the search, book and pay buttons in the booking orange. Booking itself is unchanged |
| Guest site | Book with confidence, part A, 5 Dec 2026 (step 2 of the December brief): a stay page host first (the host or "Questions before you book?" with "Closer to your host. Backed by Fichua.", "Here is why we chose this place" signed and dated by the visit, the Fichua Standard with each check's date, how it was done and what was seen, the rooms with their totals, "If your plans change" with the cancellation bar, the host's places nearby, and the total in the phone's bottom bar); the seal says how: "Inspected in person" (the visit and the photos are always on site; other checks record in person or remotely, and an unrecorded one counts as remote); **Help & contact at /help**: "We are here to help.", answers from the terms on booking, changes, payment and your stay, a search box, what each seal means, and our team's WhatsApp and email once set in Admin → Settings (no hours or reply times until confirmed). Admin records each check's method and public evidence beside the team's own note, and the reasons; owners add up to three places nearby in the portal. English, French, Chinese and Portuguese |
| Guest site | Book with confidence, part B, 5 Dec 2026 (step 2 of the December brief): results at **/stays** (links to /search keep working and keep their search); **Explore · Destinations** at /destinations, the three countries with the brief's lines, and a page for each (/destinations/rwanda, /benin, /cote-d-ivoire): where to stay by type of stay, the places with their prices, the hosts there, and only the facts we can stand behind (currency, time, calling code, official languages); counts count real places only, and events, visas and travel advice wait until verified; **Connect · Meet the hosts** at /hosts and a page per host (face or initial, role, place, languages, welcome, "Ask … on WhatsApp", the place with its seal, why we chose it, their places nearby), only for hosts who ticked the box in the portal and never on a demo place. The header shows Book and Explore, and Connect from the first host who chooses to be seen; the sitemap lists the new pages. English, French, Chinese and Portuguese |
| Guest site | Destinations by country, 5 Dec 2026 (the founder's call): the search's "Where" (on the home page and on a phone), the country pages and the hosts offer Rwanda, Benin and Côte d'Ivoire, never a list of cities; links to a city from before then open its country. Place cards and stay pages say the country too (title, the line above the name, the description for search engines, similar places, compare, the host's place), never the town; the street address and the map stay under "Where you'll stay", and bookings, receipts and the door card keep the full address. Owners' own descriptions are their words and may name their town |
| Guest site | The search leads with the type of stay, then the dates, 5 Dec 2026 (the founder's calls, the same evening): the home search card opens with the question "What kind of stay are you looking for?" and the five types, each with a large photo, its short line and, once real places exist, how many (one or two, or none for every place), then check-in, check-out, guests and where. The types appear only there: the separate types section further down is gone, and its "Not sure? Ask us on WhatsApp" link and photo credits moved into the card. The tiles sit five across on a laptop and scroll sideways on a phone, where a type picked earlier is brought into view; the laptop hero is lower (400 px, 320 px on 1366 × 768 screens) so the question and the photos show on the first screen. The phone's search page reads When, Who's coming, Where ("When and where"), and the results header and its chips follow the same order |
| Guest site | My Bookings by email link, 5 Dec 2026 (step 2 of the December brief, part C): on Manage booking, "Lost your reference?" emails a link to every booking made with the address, still without an account. The link works for 24 hours, only a hash of it is stored, the address never goes in a URL, and the page answers the same whether or not the address has bookings (3 links an hour per address, 10 per connection). /my-bookings lists the stays coming up, then past and cancelled ones, each opening its booking page. Any SMTP service, through Python's standard library (nothing added to requirements.txt). **Off until SMTP_URL and MAIL_FROM are set on Vercel**, so production shows nothing new yet; local runs print the emails instead of sending them. English, French, Chinese and Portuguese |
| Payments | Mobile money through PawaPay, 8 Dec 2026 (asked for as "PawaPay for all payments"; built beside the Visa card, which stays): where a place is in Rwanda (MTN MoMo, Airtel Money), Benin (MTN MoMo, Moov Money) or Côte d'Ivoire (MTN MoMo, Orange Money, Moov Money, Wave), checkout offers mobile money with the exact amount in the place's currency: the same figure as the "≈" amount beside every dollar price, which now rounds to the nearest 100 everywhere. The traveller approves on PawaPay's page (their WhatsApp number filled in when it is from that country); the booking page updates itself, and a failed payment says why, holds the room and offers to try again or pay by card. Fichua confirms only what PawaPay says when asked (a callback just names the payment), checks the amount and currency, and sends a second payment for an already-paid booking straight back. Cancelling refunds the wallet that paid. The team records each place's mobile money number (Admin → the place → Payouts by mobile money); payouts then go by PawaPay in the place's currency, the host's share of what was paid, and return to "Send now" if PawaPay refuses one. Finance shows local amounts, "Mobile money to check" (failed refunds, amounts that differ, paid twice) and "Check mobile money now"; the daily job asks PawaPay too. Help, terms and privacy name PawaPay only while it is on. English, French, Chinese and Portuguese. Finished for Rwanda on 15 Dec 2026, against PawaPay's documentation that day: callbacks PawaPay signs are checked against its public key, and once the account signs them an unsigned one is turned away; the account's own limits decide which networks are offered for an amount, and a traveller over the limit is told to pay by card; a payment that comes through after the room's hold ran out confirms the booking if the room is still free, otherwise it goes straight back (Finance: "Paid too late" until PawaPay says the money is back); a failed try, PawaPay out of reach and a refund PawaPay refuses are each said plainly in all four languages. **Off until a PawaPay token is set** (P1 #28): checkout still says "Coming soon" on fichua.co |
| Payments | Taxes on stays, 8 Dec 2026 (the founder's ask: "for each country all relevant taxes to be collected and paid to the authorities. These should be explicit, collected and paid directly to the relevant authorities"): hosts set prices before taxes; Fichua adds every tax due on the stay and shows each before payment (Rwanda's 3% tourism tax; Benin's taxe de séjour of 500, 1,500 or 2,500 FCFA a room a night by the night's price; Côte d'Ivoire's 2.5% TDT and the commune's night tax by class; 18% VAT only where the team has marked the place registered for VAT), with its rate, the authority that receives it and the law. Prices everywhere are all-in, and the money bar shows the host's share, the taxes and Fichua's fee, which is taken from the host's price only. Checkout, the card payment page, the booking page, the receipt and the door card list each tax. Real payments make the taxes owed for the month; **Admin → Taxes** lists them by tax, month and place (CSV of the bookings for the declaration) and records each payment to the authority with its date and receipt number, which the traveller's booking page then shows. A refund cancels unpaid taxes and credits paid ones against the next payment. Test bookings owe nothing. A public page, **/taxes** ("Taxes by country"), lists every tax with its law and source; the traveller and partner terms and the privacy policy say so (dated 8 Dec 2026). English, French, Chinese and Portuguese. Rules, sources and the questions for a tax adviser before real money (Gate 0) in [TAXES.md](TAXES.md) |
| Guest site | Only approved places, Benin coming soon and the motto, 8 Dec 2026 (the founder's asks: "grey out benin and mention coming soon. Under Rwanda and Cote d'Ivoire mention currently on-boarding. Only list approved properties and remove dummy location. Also add our moto below Fichua Logo all over website. Our currency is trust."): travellers see only places the team approved (live and shown), never a demo place. The 24 synthetic places leave the results, the country pages, the API and the sitemap, and their pages are gone; they stay in the admin, where the "Demo place" switch now hides a place. The dashboard's "Live hotels" counts what travellers see. Benin is greyed out with "Coming soon" on the country cards (home and Destinations), on its page (no "Explore" button), in Other destinations and in the Where choices, where it can't be picked; Rwanda and Côte d'Ivoire say "Currently onboarding". The Where choices always list the three countries in the brief's order, with how many places match. Benin's status is shown, not enforced: a Benin place the team approves would be listed, so approve none there until it opens. "Our currency is trust." sits under the logo on every page: header, footer, partner portal and admin. English, French, Chinese and Portuguese |
| Guest site | Google Analytics 4, 9 Dec 2026 (the founder's "Yes, add GA4"): **on since 9 Dec 2026** (property G-RF0EC78XSH, set on Vercel for production only). The public pages (home, stays and places, destinations, hosts, help, taxes, terms, privacy) ask first: a banner with "Decline" and "Accept" weighing the same, remembered for 180 days, and "Cookie settings" in the footer to change it. Google's tag loads only after "Accept", with its ad features denied and Google signals off, and gets each page address cut to its path and campaign tags (utm_…), because booking links carry private keys; a referrer from a private page becomes the bare site address. Booking, payment, Manage booking, My bookings, partner and admin pages never load it. "Decline" after "Accept" removes Google's cookies. While it is on, the privacy policy names Google Analytics (what it collects, consent as the basis, Google among the recipients) and is dated from then. English, French, Chinese and Portuguese |
| Guest site | Botswana is coming soon, 9 Dec 2026 (the founder's request): a fourth country, greyed out and marked "Coming soon" like Benin, wherever countries are offered (home, Destinations, the search's Where, which can't choose it). Its own line, "Let the wild set the pace.", and a page with only the facts we can stand behind: the pula, UTC+2, +267, English as the official language (Botswana Tourism Organisation's Accommodation Directory 2024-25). Not open to hosts yet: its taxes, payouts and legal review come first. "Three countries" now reads "Four countries"; the cards sit two by two on laptops, in one row on wide screens. English, French, Chinese and Portuguese |
| Guest site | Search engines and AI assistants, 9 Dec 2026 (the founder's "Yes, fix them" after the SEO and GEO check): each language has its own address (French, Chinese and Portuguese at `?lang=fr`, `zh`, `pt`, which the site reads first), and every translated public page names its canonical address and the same page in each language (hreflang, English as the default), as does the sitemap. A language in the address carries on to the next page. Filtered lists count as their one page. The home page says who Fichua is (schema.org Organization and WebSite: name, logo, motto, languages). The sitemap adds the taxes page, and robots.txt now lets crawlers read the partner terms it listed. The legal texts and the partner page stay English only. An SEO expert may still recommend /fr/-style folders |
| Guest site | Open to search engines and AI assistants, 10 Dec 2026 (the founder's "Yes, fix them" after the bot check, in which all 16 search and AI crawlers tried got the real pages): robots.txt lists its narrowest rules first, so readers that take the first matching rule keep out of bookings, payments and the portals too. A page shown in the visitor's language at its plain address names that language's address as canonical, and says its language (Content-Language) and that it differs by visitor (Vary). The language menu links straight to each language's address. An address ending in a slash moves for good (308). Schema.org breadcrumbs on every page below the home page (a place sits under its country, never its town), the places a search or a country shows, the countries open on Destinations, and Help's answers as questions and answers. The legal texts say they are in English. Done since: the www address in DNS (10 Dec), Google Search Console (12 Dec) and Bing Webmaster Tools (13 Dec) |
| Guest site | IndexNow, 13 Dec 2026 (the founder's "Yes, add it"): when the team approves, hides or shows a place, a host edits theirs or chooses to be seen, or a place leaves, Bing and the engines that share IndexNow hear within minutes which pages are new, changed or gone, in every language, with the pages that list them; a daily check catches anything missed. Only the live site sends; Google keeps reading the sitemap. `scripts/indexnow.py` sends the whole sitemap at once |
| Reliability | Start-up schema updates, 13 Dec 2026 (the founder's "Yes, fix them" after the bot check, in which 3 of 120 crawler fetches hit a server error): each new server used to rerun the whole schema, and two starting together could block each other until the database cancelled one. Now the database keeps the schema's fingerprint, so the work runs only when the schema changed, one server at a time; requests wait for it, and a failed one is tried again. Right after the deploy, 180 of 180 requests on fresh servers were fine (OPS-01, R10-03) |
| Guest site | The five types of stay in the words travellers search, 13 Dec 2026 (the founder's "change" after the review of the types): Urban oasis & boutique hotels; Farm stays & agro-tourism ("Farms and gardens, and the food they grow"), because to travellers an ecolodge is a lodge in nature; Wild nature & community ("Parks, forests and community-run lodges") with Nyungwe's rainforest as its picture, as the Jacqueville beach read as a second water tile; page titles say "boutique hotels", "farm stays" and "beach, lake and lagoon hotels"; no label makes a bare "eco" or "green" claim (EU rules since 27 Sep 2026); French leans on « nature » and « déconnexion », never « hôtel de charme »; places without a type that call themselves ecolodges now count as wild nature ([voice guide](VOICE.md)) |
| Guest site | Search and AI discoverability, 14 Dec 2026 (the founder's SEO brief, and their definition: "Fichua is a safe, secure and transparent booking platform for small, independent hotels and lodges. Currently onboarding in Rwanda. Botswana, Benin and Côte d’Ivoire coming soon."). Côte d’Ivoire is coming soon like Benin and Botswana. The definition sits above the home page's promises and on About, answers "What is Fichua?" and describes the Organization; the home title leads with the brand ("Fichua – Independent boutique hotels & lodges in Africa"). New pages in four languages: About (/about: the story, built at MIT, the five checks, what we charge, no paid ranking, where we are) and How it works (/how-it-works); six questions about Fichua first on Help (/faq leads there); Rwanda's page introduces the country; /facts and /llms.txt in plain English. Every public page has its own description and a date in the sitemap (seo.UPDATED: set it when a page's words change; IndexNow follows). robots.txt names Googlebot, Bingbot, Google-Extended, GPTBot, OAI-SearchBot, ClaudeBot, PerplexityBot and Apple's crawlers in the one group of rules. The home photos say what they show. Later that day: breadcrumbs on every page below the home page; /facts and /llms.txt name their fichua.co address as canonical in a Link header (fichuapilot.vercel.app serves them too); the cookie card's Privacy link is underlined (PageSpeed on a phone: 100 on all four scores for the home page and About). Report and off-site texts: https://claude.ai/artifact/D8idHBzwvj3vUD4qhU7KXv. Still to do: Fichua's social profiles in the Organization data (sameAs) once the founder shares them |
| Guest site | V3, the editorial design, 15 Dec 2026, after feedback that the site looked like a standard AI-made template and did not speak to its travellers: the founder's six photographs open the home page, About, How it works and the page for hotels and lodges, and carry Our story, Why Fichua? and the hosts' band (described in four languages, never named as a place; who took them and where: [TODO: confirm]). EB Garamond and Onest instead of Fraunces and Plus Jakarta Sans (both carry the Fon and Baoulé letters ɛ ɔ ɖ). Paper ground, near-square corners, hairlines instead of shadows, small-capital labels, lists numbered on hairlines, the countries as an index. Same pages, features and order ([design/DESIGN_PRINCIPLES.md](../design/DESIGN_PRINCIPLES.md), `public/static/css/editorial.css`, `services/photos.py`) |
| Guest site | V3.1, the same day, after the founder asked for less unneeded space and better pictures of the stays: one measure between the home page's sections and lower photo bands (the home page 7 % shorter on a laptop, 11 % on a phone), the footer's links side by side on phones, a country's introduction beside its facts, Help's questions and a stay's sections on hairlines instead of boxes, and a search that finds nothing no longer ends on "Try:" when there is nothing wider to offer. A stay's photos became a gallery: a mosaic with "See all n photos" on wider screens, one photo at a time with a count on phones, each opening full screen at full size; place cards show a count and arrows (`static/js/gallery.js`) |
| Guest site | Our story, bolder (15 Dec 2026), in the founder's words: the motto **Our currency is trust.** is its title, then why Fichua exists (small, independent places on the map; travellers in touch with the people who run them), what booking shows (what you pay, what your host receives and our fee, and the host sees the same), a secure payment in a few minutes, talking to your host directly, and conscious, responsible tourism. It replaces "Good should travel.", its four lines and the older mission sentence, on the home page and About, in four languages (`services/about.py`). Booking with the host outside Fichua is not offered: the founder confirmed it the same day (talking, yes; booking, only on Fichua). |
| Guest site | The search asks the country first, 19 Dec 2026 (the founder's request: travellers pick the country before the type of stay, and the dates and guests stay after it): the home search opens with "Where would you like to go?" and the four countries, Rwanda chosen with its places counted and Benin, Côte d'Ivoire and Botswana greyed out as "Coming soon" (Anywhere comes back once a second country opens); then "What kind of stay are you looking for?" with the five types; then the dates and guests. The results' heading and chips read country, type, dates, guests (the type chip opens the home search at the types, the rest of the search kept); Where and when reads where, type of stay, when, who's coming; a country's page already leads from the country to its types. The results' browser-tab title keeps "Type of stay · Where", the words people search for. Fixed on the way: the home search woke its disabled fields once the page showed, so the coming-soon countries could be picked from its list. Four languages; `tests/test_country_first.py`; before and after screenshots, phone and laptop, in `qa/2026-12-19-country-first` |
| Guest site | The countries in the founder's order, and Botswana introduced, 19 Dec 2026 (the founder's request): Rwanda, Botswana, Benin, Côte d'Ivoire everywhere the site lists them (the home search's first step and the home page's countries, Destinations and its title, "Other destinations", Where and when, the sitemap, the installed app's description), all from `destinations.COUNTRIES`. Botswana, still coming soon, gets an introduction and its own search description in four languages, written from a review of its tourism, its visitors and what our travellers search for (`docs/research/botswana.md`): the Okavango Delta, Chobe, the Makgadikgadi Pans, the Kalahari, Tsodilo, Maun, Kasane and Gaborone, the places Fichua will look for there, and botho. Its card ("About the country →") and its row under "Other destinations" lead to its page; it still can't be booked, chosen in the search or joined by hosts. Benin and Côte d'Ivoire unchanged. `tests/test_botswana.py` |
| Guest site | "Beta" in place of "Test mode", 19 Dec 2026 (the founder's request): while payments are tests, the strip on every traveller page says "Beta · We’re currently beta testing.", and the note beside the pay button and on the booking says "We’re currently beta testing: no money is taken and no stay is booked." (that clause stays until payments go live, since a real card can't be charged before then). Four languages: Bêta, 公测, Beta; the word list in `docs/VOICE.md` follows |

## 🧪 QA findings — round 11, the first four places in Rwanda (18–19 Dec 2026)

The four places approved on 18 Dec (Akagera Rhino Lodge, Rubona Hill Lodge, Akagera Transit lodge, Rushel Kivu
Resort) had been saved with "Demo place" ticked, so travellers couldn't see them; the founder had them listed on
19 Dec, and fichua.co then showed 4 places in Rwanda, each stay page and checkout opening. Before that, each place
was booked end to end on what is live (commit d79dd07), served locally with copies of the four places (the hosts'
contact details replaced, the test checkout; WhatsApp, email and payments held back): search, the stay page,
checkout with Rwanda's tourism tax, the test payment, the door card and receipt, finding the booking again, the
host's portal, cancelling with a full refund, and Admin's finance and WhatsApp pages. 32 of 32 checks pass, with no
page errors or sideways scrolling. Not covered: a real payment (PawaPay for Rwanda, go-live items 2 and 3).

| ID | Priority | Finding | Fix | Status |
|---|---|---|---|---|
| R11-01 | P1 | Admin's note beside "Demo place" still described the labelled demo places of before 8 Dec, and the box for a live place said "Guests can find and book it" for a demo place too: the four real places were hidden by mistake | The note says a demo place is hidden everywhere and is never for a real place; a ticked place shows "Hidden from travellers", and the box says why (`tests/test_page_messages.py`) | ✅ Fixed 19 Dec |
| R11-02 | P2 | After cancelling, "Your booking is cancelled." and the card refund sentence stayed in English on French, Chinese and Portuguese pages | Translated; a test checks every sentence a page is given after an action (`tests/test_page_messages.py`) | ✅ Fixed 19 Dec |
| R11-03 | P1 | The four places' own details: rooms of 2–3 m² (Akagera Rhino Lodge, Akagera Transit lodge); three rooms all named "Standard room" (Akagera Transit lodge); a family suite for 2 guests and 3 photos (Rushel Kivu Resort); no room photos (Rushel Kivu Resort, Akagera Rhino Lodge); only the WhatsApp check done, so "Partly verified"; no payout numbers or host names; "1double bed" and "Rwinkwavu _ Kabarondo" | Correct them with the hosts, in Admin or the partner portal | Founder |

## 🧪 QA findings — round 10, end-to-end before going live (13 Dec 2026)

Run on what is live (commit 889dd7c): a clean copy of it served locally on its own port with a throw-away copy of the
local database (test checkout; WhatsApp, email and analytics held back), while unsaved edits from 9 Dec sit in the
project folder. Tools, logs and screenshots are in `qa/2026-12-13-round10/` (kept out of git).

| Run | Scope | Result |
|---|---|---|
| Tests | 214 unit and flow tests | All pass |
| `e2e.py` | 74 steps: admin 14, owner 22, traveller 38. Sign-up and listing, approval with the five checks, every language, search, the stay page, asking the host, booking with the test payment, the door card and receipt, finding and cancelling a booking, compare, Explore, Connect, Help, the owner's portal, admin | 53 of 54 checks pass; no script errors, failed requests or sideways scrolling. The one failure was the test's: it still expected three open countries, and Benin and Botswana are "Coming soon" by design. Corrected for the next run |
| `crawl.py` (local) | Public pages, the partner portal and admin, signed in, on a phone and a laptop | 186 page views, no problems |
| `prod_crawl.py` (fichua.co, read-only) | 50 pages at both widths, then 59 more same-site links | No real problems. Two flags, both checked: an old Kigali address whose language links keep its old query (the page itself shows Anywhere), and the language links on the crawler's own 404 test pages |
| Live security | Headers, cookies, private pages, webhooks | Private pages ask to sign in; the payment webhook and the daily job refuse unsigned calls; no secret file is reachable; sign-in cookies are Secure, HttpOnly and SameSite; sign-ins, sign-up codes, checkouts, asks and the My Bookings link are rate-limited. Missing: the headers that stop other sites framing Fichua's pages and browsers guessing file types (R10-01) |
| Go-live settings (read-only) | Vercel's settings and the live pages | Stripe on a test key; WhatsApp from Meta's test number; no email service; mobile money off; no team WhatsApp number or contact email; 0 places live (go-live items 2 to 7) |
| Search and analytics | Google, Bing, GA4 | The home page and Rwanda's page are indexed in Google and Bing, and Côte d'Ivoire's in Google; the sitemap's 40 addresses were read. GA4 has counted visits since 9 Dec, none from search yet |

Not checked: counts in the live database (places waiting for approval, WhatsApp messages that failed). They need a
look in Admin by the founder, or the founder's OK for a read-only query.

Other findings, after the seven above:

| ID | Priority | Finding | Fix | Status |
|---|---|---|---|---|
| R10-01 | P1 | No security headers: another site could show Fichua's pages in a frame (clickjacking, admin and checkout included), and browsers may guess file types | `X-Frame-Options: DENY` (or `frame-ancestors 'none'`), `X-Content-Type-Options: nosniff`, `Referrer-Policy` and `Permissions-Policy` on every response | Open (Claude, about an hour) |
| R10-02 | P1 | Unsaved edits from 9 Dec sit in the project folder: room editing in admin, the stay and checkout pages, the schema, translations and styles. They are untested and not live | Finish, test and ship them, or set them aside, so the go-live build is the tested one | Founder's call |
| R10-03 | P1 | Cold starts could clash over schema updates and fail a request (3 of 120 crawler fetches on 13 Dec) | Schema updates run once per version, one server at a time (889dd7c) | ✅ Fixed 13 Dec |
| R10-04 | P2 | The home page title is 75 characters (Bing flags over 70) and names Benin, which is "Coming soon" | A shorter title in the four languages | Open |
| R10-05 | P2 | Seven home photos have empty descriptions (a Bing notice) | Describe the photos that carry meaning | Open |

## 🧪 QA findings — end-to-end test, 21 Nov 2026

Traveler, hotel operator and admin journeys tested on the local copy (videos in `qa/2026-11-21/`, kept out of git).
Full list with status tracking: [Fichua QA Backlog](https://claude.ai/artifact/HKnXLZX4Q9WQNiXj2Ct9ab) (34 items).

All 3 P0 and 12 P1 fixes shipped on 21 Nov 2026:

| ID | Priority | Fix | Status |
|---|---|---|---|
| FIX-01 | **P0** | Public `/api/search` returns public hotel and room fields only | ✅ Shipped |
| FIX-02 | **P0** | Terms of service, privacy policy and partner terms, linked at checkout, join, policies step and footer (company details in Admin → Settings; lawyer review still to do) | ✅ Shipped |
| FIX-03 | **P0** | WhatsApp sends approved EN / FR utility templates (create them with `scripts/whatsapp_templates.py`) | ✅ Shipped |
| FIX-04 | P1 | Partner review step fits a phone | ✅ Shipped |
| FIX-05 | P1 | Partner room list fits a phone | ✅ Shipped |
| FIX-06 | P1 | Walk-in "Guests" is the group total, shared over the rooms, with the real reason when it can't fit | ✅ Shipped |
| FIX-07 | P1 | Cancelling redirects to the booking page (reload-safe) | ✅ Shipped |
| FIX-08 | P1 | Friendly 404 / 405 / 400 / 500 pages; `/api` keeps JSON | ✅ Shipped |
| FIX-09 | P1 | Plurals fixed ("1 booking", "1 room type", "1 guest") | ✅ Shipped |
| FIX-10 | P1 | Partner calendar on phones: stays on the calendar while picking a range; nights with bookings marked | ✅ Shipped |
| FIX-11 | P1 | Partner bookings as cards on phones | ✅ Shipped |
| FIX-12 | P1 | Hotel page: sticky "See rooms" bar hides while the rooms are on screen | ✅ Shipped |
| FIX-13 | P1 | Admin tables fit a 1280 px laptop | ✅ Shipped |
| FIX-14 | P1 | Named admin accounts, two-step login (TOTP), rate limits on sign-in, sign-up and checkout | ✅ Shipped |
| FIX-15 | P1 | Big-group searches explain that no room fits that many guests | ✅ Shipped |

P2 improvements:

| ID | Improvement | Status |
|---|---|---|
| IMP-01 | Search, hotel and checkout pages say "We changed your dates to …" when a link asked for impossible dates | ✅ Shipped |
| IMP-02 | Booking page: directions, call or WhatsApp the hotel, add to calendar (.ics and Google Calendar) | ✅ Shipped |
| IMP-03 | Hotel page: full address (area, city) and a map from the hotel's pin | ✅ Shipped |
| IMP-04 | "Free cancellation until 29 Nov" everywhere; the guest's Cancel button follows the same date | ✅ Shipped |
| IMP-05 | Checkout errors clear as soon as the guest fixes the field | ✅ Shipped |
| IMP-06 | Refund timing in the cancel message | ✅ Shipped |
| IMP-07 | Result cards and thumbnails load an ~800 px photo (partner uploads keep a small copy) | ✅ Shipped |
| IMP-08 | Wording: "2 nights × $65", reference on one line, "Tap or click" map, "Pin set" | ✅ Shipped |
| IMP-09 | Partner sign-up and log-in errors scroll into view and put the cursor in the field to fix | ✅ Shipped |
| IMP-10 | Photos: styled "Choose photos" button, upload starts on choosing, "Continue" is the main button from 3 photos | ✅ Shipped |
| IMP-11 | A walk-in for several rooms is one booking (one row, one Cancel), with "× 3" on the room | ✅ Shipped |
| IMP-12 | A live hotel's admin page offers "Save commission" and "Hide from guests" / "Show to guests again" | ✅ Shipped |
| IMP-13 | On submit, the hotel gets "Listing received" and Fichua gets "New hotel to review" (two new WhatsApp templates) | ✅ Shipped |
| IMP-14 | Admin hotels list: search by name, city or ID; filter by status, country and group | ✅ Shipped |
| IMP-15 | Access codes: "WhatsApp" link opens a chat with the code and partner link written (English and French) | ✅ Shipped |
| IMP-16 | French number formats in WhatsApp | ✅ Shipped |
| IMP-17 | Settings error wording | ✅ Shipped |
| IMP-18 | Several rooms of one type in one booking: "Rooms" in search and on the hotel page, prices for every room, big groups get a "5 guests in 3 rooms" search | ✅ Shipped |

All 18 improvements are shipped. Still open: one setup task (SET-01: Fichua's WhatsApp number in Admin → Settings, once WhatsApp is connected).
Not covered by IMP-18: mixing room types in one booking (e.g. 1 Double + 1 Family), which needs a booking-lines table.

## 🎨 Persona-led redesign — 21 Nov 2026

From the operator and traveller briefs and the 18 premium-tier personas. Recommendations and decisions for the founders:
[Fichua — Persona-led experience and go-to-market](https://claude.ai/artifact/LJyFZLKbs8hfWLJH58t8rG).

Shipped now (needed no decision):

| Area | Change |
|---|---|
| Look | Editorial theme: white pages, Ink / Clay / Verified green / Surface, Newsreader headings; the dark Aurora look stays at `?theme=aurora` |
| Trust | No generated guest ratings or review counts anywhere (cards, hotel page, checkout, API, "Top rated" sort, rating filter); no "Only N left"; no unprovable claims |
| Home | "Know who's behind the door": ways in by trip purpose, "What we check before a place goes live", how booking works, a line for owners |
| Hotel page | "Reviewed by the Fichua team" strip, "Good to know", price and cancellation rules first on phones, the rules drawn as a bar with dates and dollars (also at checkout) |
| Ask the hotel | "Ask the hotel on WhatsApp" before booking, with the dates and an `ASK-` reference recorded in `enquiries` (needs the hotel's reception phone) |
| Confirmation | "You're booked. {Hotel} is expecting you on {date}." |
| Search and AI | schema.org Hotel data (no ratings), canonical address, link previews for WhatsApp and social, `/sitemap.xml`, `/robots.txt` |
| Partners | Landing rewritten for owners: their story and control first, agents and tour operators kept; reception-phone hint says guests may call or WhatsApp |
| Addresses | Readable hotel addresses, e.g. `/stays/rwanda/musanze/volcano-view-lodge-mus-002`; the id at the end keeps them unique and rename-proof; old `/hotels/<id>` links redirect |
| Hosts | Optional "Host profile" in the partner portal (first name, role, languages, welcome, photo), shown only while the owner's consent box is ticked: "Your host" on the hotel page, "With Eric" on result cards, the host's name on the confirmation |
| Business travel | "I need an invoice" at checkout (company, tax number, address, PO), shown to the hotel in its bookings list; a printable payment receipt; the hotel's registered name and tax number (optional, in Hotel details) printed on it |
| Arrival | "Show at the door": the booking on one screen, big enough to read across a desk, and plainly void when cancelled |

Decided on 21 Nov 2026: Fichua is built from Africa for the world, and the pilot starts in Rwanda, Benin and Côte d'Ivoire
together, each market with its own lead (Rwanda: park lodges and Kigali boutiques; Côte d'Ivoire: the largest premium pool
and Abidjan weekenders; Benin: heritage and diaspora travel around the January Vodun festival).

Waiting on founder decisions: money flow ("Fichua never holds your money" or "held until you arrive"), cancellation presets
(7 / 14 / 30 days), one pricing rule for owners, the founding properties (real photos, host portraits and stories to replace
the demo catalogue). Waiting on WhatsApp: the build-first "reveal" flow for owners.

## 🎯 Design review: the ten changes, and the rest (26 Nov 2026)

The [design review](https://claude.ai/artifact/4AU219MSDEKxqcKK4JK1r7) of 25 Nov 2026 found 30 issues (F01–F30) and
ranked ten changes by impact for effort. All ten are built. 101 automated tests pass (12 new in
`tests/test_review.py`); a fifth end-to-end run (58 steps, owner sign-up in three parts, approval with the WhatsApp
check, booking, compare on a laptop) found no errors, failed requests or sideways scrolling.

| # | Change | What is live | Findings | Status |
|---|---|---|---|---|
| 1 | Only real, checked places in public | The 24 synthetic places are flagged and say "Demo place" on the photo, the card, the page and at checkout; "Fichua Verified" only with five dated checks; "We check each place" only once a real place has them, else "Reviewed by our team". When payments go live, demo places can't be booked | F01, F04 | ✅ Live 26 Nov |
| 2 | Honest pilot signals | "Pilot · Bookings are tests for now" under the header while payments are tests, and in full at checkout, payment and confirmation; MIT shown in words until the written OK, which arrived the same day: the three logos are on | F02, F03 | ✅ Live 26 Nov |
| 3 | WhatsApp on every card | No place goes live without a phone and the dated "WhatsApp tested" check; "Ask on WhatsApp" on cards and in the booking box | F18 | ✅ Live 26 Nov |
| 4 | A home page that shows | The question, one proof line, then a 2 × 3 grid: five kind tiles (a real photo from the best-checked real place of that kind, else its colour) and "Not sure? Ask us on WhatsApp"; all within 760 px on a phone; the button always works | F05, F06, F07 | ✅ Live 26 Nov |
| 5 | Compact, host-first card | 4:3 photo with the seal, serif name, kind and town on one line, host face, total, cancellation, dated check, a 4 px money bar ("Host gets $215.76 of $232"); 530 to 580 px on a phone instead of 653 | F12, F14, F21, F25 | ✅ Live 26 Nov |
| 6 | Local money, both methods | Visitors in Rwanda, Benin or Côte d'Ivoire see RWF or FCFA first and dollars second ("One price for everyone"); checkout offers Visa or card, and mobile money marked "Coming soon" until a provider is chosen | F19, F20 | ✅ Live 26 Nov (mobile money: built 8 Dec through PawaPay, P1 #28) |
| 7 | The seal and the receipt | "Fichua Verified · 5/5 · 25 Nov 2026" on the photo, opening the dated checks; the money panel as a receipt on the place page, checkout and confirmation | F22, F21 | ✅ Live 26 Nov |
| 8 | Laptop layouts | Results in three columns; place page with a sticky booking box beside it; tick up to three places and compare them side by side | F15, F16 | ✅ Live 26 Nov |
| 9 | A way in for owners | "Menu" on phones with "List your place"; "7% of the bookings Fichua brings. Nothing else." on the owners' page; "No code? Ask on WhatsApp" (shows once Fichua's number is in Settings); step 1 in three short screens with "Save and finish later" | F08, F28, F29 | ✅ Live 26 Nov |
| 10 | Speed for slow phones | Cards load at most 800 px photos (400 px on small screens), with width, height and a colour placeholder, so nothing jumps | F27 | ✅ Live 26 Nov (EU region: DR-07) |

Also done on the way: 44 px header targets and 48 px footer rows (F09, F10).

Logged from the review, not built yet:

| ID | Priority | Finding | Change | Needs |
|---|---|---|---|---|
| DR-01 | P1 | F11 Field borders are 1.7:1 on white (WCAG asks 3:1) | Field border #8A7D76 (4.0:1) and a 2 px ink focus ring | — |
| DR-02 | P1 | F13 Stock photos; a heritage place shows a resort pool | Real photos only; "Photo matches the kind" on the review checklist | Team process |
| DR-03 | P1 | F17 A place page opened from a shared link doesn't say what Fichua is | One line under the photos: "On Fichua: a verified host, one total, book here, talk on WhatsApp" | — |
| DR-04 | P1 | The review's test plan | Five-second test (10 people per version) and six moderated sessions before the next build | People to test with |
| DR-05 | P1 | The review's checklist: alt text, focus order, text at 200 %, layout shift not yet measured | Measure each, fix what fails | — |
| DR-06 | P1 | Open decision: which five checks (the brief's list or the site's) | Decide, then align the checks | Decision |
| DR-07 | P1 | F26 1.8 s to the first byte; servers in US West | Move the database and the functions to an EU region together; cache anonymous pages for 60 s | Supabase migration (owner's account) |
| DR-08 | P2 | F23 The mission is stated once; no story of how money reaches the host | A "How Fichua works" page: four steps and the money | — |
| DR-09 | P2 | F24 Clay is used for buttons, links, labels and badges | Clay for the one action per screen; ink underlined links; green only for verified facts | Direction A tokens (DR-10) |
| DR-10 | P2 | Direction A, "Open house" | The starter design system: paper and sand backgrounds, one job per colour | — |
| DR-11 | P2 | F27 remainder | AVIF copies of uploads | An image encoder on the server (a new dependency) |
| DR-12 | P2 | Page notes: home sections and kind pages | "How Fichua works" with a money-bar example and three verified hosts on the home page; a landing page per kind and country | Real places to show |
| DR-13 | P2 | Imagery guide | The twelve-shot list taken during the team's visit; "Photos taken on site" check | Team process |
| DR-14 | P2 | Open: "what big platforms take" | Compare Fichua's 7 % with other platforms' fees | Sourced figures |

French for the owner pages (F30) stays B3-07; mobile money (F20) stays B3-04.

## 🧪 QA findings — round 6, after the design review and WhatsApp (26 Nov 2026)

The first full run with everything from the review in place, including what came after round 5 (the dated seal,
"reviewed" wording until a real place has five dated checks, demo places unbookable once payments are live, 48 × 44 px
header targets and 48 px footer rows, the seal on compare). 58 steps in headless Edge on the local copy (owner sign-up
in three parts, approval only after the dated "WhatsApp tested" check, booking and payment, compare on a laptop, owner
and admin follow-up): no JavaScript errors, no failed requests, no sideways scrolling. 101 automated tests pass.
Local runs can't send WhatsApp messages: `scripts/dev.py` blanks the token, and the local health check says
"whatsapp: not connected" while the live one says "connected". No new bugs.

## 🐛 QA findings — round 7, owner photo upload and older phones (26 Nov 2026)

An owner reported that choosing photos did nothing. Reproduced on the real page: on browsers without
`form.requestSubmit()` (iPhones before iOS 16, older Android browsers) the page threw as soon as photos were chosen,
showed no message, and the Upload button was hidden. The fix went live the same day; then the owner side was tested
again: 58 end-to-end steps, a 130-page crawl at phone and laptop sizes, and the real upload path (the page's own
script, not a direct post) for hotel, room and host photos as an older phone. 108 automated tests pass (7 new in
`tests/test_photos.py`).

| ID | Priority | Bug | Fix | Status |
|---|---|---|---|---|
| R7-B1 | P0 | Choosing photos did nothing on older phones: no upload, no message, and the Upload button was hidden | Submits through a hidden button where `requestSubmit` is missing; the Upload button stays visible; any error is shown | ✅ Live 26 Nov |
| R7-B2 | P1 | Real photos labelled "image/jpg", empty or "octet-stream" by the phone were refused | The server reads the file's first bytes: a real JPEG, PNG or WebP is accepted whatever its label | ✅ Live 26 Nov |
| R7-B3 | P2 | An iPhone HEIC photo was refused only after uploading, with a generic message | Stopped before sending, saying how to fix it (Safari, or Camera › Formats › Most Compatible) | ✅ Live 26 Nov |
| R7-B4 | P1 | On iPhones before iOS 15.4 (no CSS `:has()`), chosen chips, cards and tiles didn't look chosen, and rules mixing `:has()` with plain selectors were dropped whole | `:has()` rules stand alone; app.js marks checked labels `.is-checked`, styled the same | ✅ Live 26 Nov |
| R7-B5 | P2 | The site scripts used `?.` and `??`, which very old phones can't read, so they skipped the whole file | Plain checks instead | ✅ Live 26 Nov |
| R7-B6 | P2 | "Save and finish later" promised to carry on from there, but logging in reopened part 1 | Hotel details open on the first part still missing something | ✅ Live 26 Nov |
| R7-B7 | P3 | Host page: uploading greyed out "Remove photo" instead of "Save profile" | The form's own button | ✅ Live 26 Nov |

QA tooling: e2e.py still posts photos directly (headless Edge can freeze resizing photos in long runs); the real
click-to-upload path is now checked by `photo_check.py` and `room_host_check.py`, and chips without `:has()` by
`has_check.py` (in `qa/2026-11-26-round7/tools/`).

## 🧪 QA findings — round 8, after step 2 of the December brief (5 Dec 2026)

Every feature after "book with confidence" (parts A to C) and destinations by country.

- **The run:** 72 steps in headless Edge on the local copy, with 39 content checks. It covered:
  - owner sign-up, with the host profile and three places nearby
  - approval, with each check's method and evidence and "why we chose it"
  - the search by country in four languages, and the stay page host first
  - asking on WhatsApp, booking and the test payment, the door card and the receipt
  - finding the booking again, My Bookings by email link, and cancelling
  - compare, Explore, Connect and Help
  - the owner's calendar and a walk-in, and admin money and messages
- **Result:** no failed checks, JavaScript errors, failed requests or sideways scrolling.
- **Crawls:** nothing found by the local crawl (146 page views at phone and laptop width, partner portal and admin
  signed in) or by a read-only crawl of fichua.co (45 pages at two widths, plus 96 more links).
- **One fix:** on the admin approval page, the "how it was done" menu had no styling and the evidence and team-note
  boxes were squeezed. Each now has its own full-width line, and a sentence says which one travellers read.

The run, screenshots and tools are in `qa/2026-12-05-step2/` (kept out of git).

## 🧭 Brief 3 v3 build and decisions (25 Nov 2026)

The traveller, operator and admin prototypes were built into the sites, with three decisions taken the same day:

- **Countries:** say only "Starting in Rwanda, Benin and Côte d'Ivoire", with "Built at MIT, for Africa first and the World"
  in small type below (home page, footer, video end cards).
- **Payment:** Fichua secures the payment (today's card checkout; the money panel says the fee is paid by the host).
- **Ranking by reply speed:** removed for good, not a feature to build. Results rank by fit, then verification.
  The "I reply within …" host promise (R2-O6) is dropped with it: no reply-speed features at all.

Places listed before kinds existed get a kind inferred from their type and name (owners and the team can change it).
Places reviewed before the five checks show "Reviewed by Fichua" until the team records the checks.

Still in the prototypes, not built (each needs a decision or a service first):

| ID | Priority | Side | From the prototypes | Needs |
|---|---|---|---|---|
| B3-01 | P2 | Owners | Sign in with a code sent on WhatsApp, no password | WhatsApp connected (SET-02) |
| B3-02 | P2 | Owners | Fichua drafts the page from what the owner shared; the owner approves each item ("Looks right" / "Change") | Decision on concierge onboarding |
| B3-03 | P2 | Travellers | Partly verified places take booking requests, paid once the host accepts | Decision, then a request flow |
| B3-04 | P2 | Travellers | 30% deposit (mobile money: built 8 Dec 2026 through PawaPay, P1 #28) | Payment decision |
| B3-05 | P2 | Travellers | "Tell me when one joins" for searches with no place yet, listed for the team | — |
| B3-06 | P2 | Travellers | Facts with their source, "Nearby", and "Why you haven't seen it elsewhere" on each page | Owner and team content |
| B3-07 | P2 | Everyone | Partner portal and admin in French (the traveller pages already are) | — |
| B3-08 | P3 | Admin | Search health: the friction map from Brief 3 with targets | Analytics (R2-T1) |
| B3-09 | P3 | Owners | First 10 bookings free, then 7–12% | Pricing decision |

## 🧪 QA findings — round 4, the Brief 3 v3 build (25 Nov 2026)

A fourth end-to-end run on the local copy, rewritten for the new journeys: 55 steps in headless Edge (the traveller
picks a kind of stay, then where and when, reads the dated checks and the money panel, asks the host, books, pays and
cancels a second stay; the owner picks a kind of place and opens the new home; the team records the five checks and
approves). No JavaScript errors, no failed requests and no sideways scrolling. 88 automated tests pass (9 new in
`tests/test_kinds.py`). Narrated walkthrough videos are in `qa/2026-11-25-round4/`, kept out of git.

| ID | Priority | Bug | Fix | Status |
|---|---|---|---|---|
| R4-B1 | P1 | The redesign dropped the big-group help ("no single room sleeps 12", with a one-tap search for enough rooms) | Restored on the new results page (caught by the tests before release) | ✅ Live 25 Nov |
| R4-B2 | P2 | French header on phones: "Gérer une réservation" was cut off next to the EN/FR switch | Header links hide under 480 px; both are in the footer | ✅ Live 25 Nov |
| R4-B3 | P2 | Owner home and bookings: three number tiles squeezed into one row on phones (also R2-O4) | Two tiles per row on phones | ✅ Live 25 Nov |
| R4-B4 | P2 | The new owner-home and dashboard counts compared timestamps with text: fine on SQLite, risky on Postgres | Real timestamps in the queries | ✅ Live 25 Nov |
| R4-B5 | P3 | French "why it matches" read with two colons in a row | "Kind. Reason." in both languages | ✅ Live 25 Nov |
| R4-B6 | P3 | Admin check dates and notes used the browser's plain inputs | Styled like every other field | ✅ Live 25 Nov |

## 🧪 QA findings — round 3, before going live (25 Nov 2026)

A third end-to-end run on the local copy with the round-2 fixes in: the same 44 steps in headless Edge (phones at
390 × 844, admin at 1280 × 800), then a page-by-page check of the guest site, the partner portal and admin at phone and
laptop widths (124 page views). No JavaScript errors, no failed requests and no sideways scrolling, and each round-2 fix
was checked on screen. The one bug below shows only on the live host, so it was confirmed there with a test upload sent
without signing in, which stored nothing. Walkthrough videos (traveller, operator, admin) are in `qa/2026-11-25-round3/`,
kept out of git. Tests are in `tests/test_round3.py`.

| ID | Priority | Bug | Fix | Status |
|---|---|---|---|---|
| R3-B1 | **P1** | Photos and room pages sent every chosen photo in one request. Vercel refuses requests over 4.5 MB (on the live site a 4 MB upload got through and a 5 MB one was refused), so choosing a handful of phone photos at once (roughly 6 to 15, depending on the photos) ended on a bare "Request Entity Too Large" page | Photos go up in batches under 3.5 MB, each with its card copy. A new room's later batches go to the room the first batch created. Each photo is decoded once instead of twice, and a phone that stalls while resizing gets 20 seconds before the photo goes as it is; a photo still over 3 MB is stopped before sending, with a plain message. Checked in a normal browser: 12 photos went in 3 batches, 9 room photos in 3, and a host photo in 1 | ✅ Live 25 Nov |

Test tool, not the product: in long headless sessions the test browser froze while resizing photos, which never happened
in single runs or a normal browser. The test now sends its photos directly, and the batch upload above was checked
separately in a normal browser.

## 🧪 QA findings — round 2, after the redesign (21 Nov 2026)

A second end-to-end run on the local copy after the persona-led redesign: 44 steps in headless Edge (phones at
390 × 844, admin at 1280 × 800). It ran from the admin's invitation through the owner's listing, approval, a traveller's
booking, door card, receipt and refund, then the owner's and the admin's follow-up. Automatic checks on every step found no
JavaScript errors, no failed requests and no sideways scrolling; the bugs below came from reviewing each screen.
Walkthrough videos (traveller, operator, admin) are in `qa/2026-11-21-round2/`, kept out of git. Tracking:
[Fichua QA Backlog](https://claude.ai/artifact/HKnXLZX4Q9WQNiXj2Ct9ab) (62 items after round 3).

Bugs, fixed in commit `96412ac` (tests in `tests/test_round2.py`), checked again in round 3 and live since 25 Nov 2026:

| ID | Priority | Bug | Fix | Status |
|---|---|---|---|---|
| R2-B1 | P1 | Hotel page on phones: the sticky bar grows to a third of the screen once the WhatsApp button is there | Two rows: total and dates, then WhatsApp and See rooms side by side | ✅ Live 25 Nov |
| R2-B2 | P1 | Multi-night prices with cents and a misleading "From $178.33 / night" (an average, not a minimum) | The total for the stay first; the nightly figure in whole dollars, "avg" when nights differ | ✅ Live 25 Nov |
| R2-B3 | P2 | The photos step claims "8 or more photos get more bookings" with no data behind it | Plain guidance on what to photograph | ✅ Live 25 Nov |
| R2-B4 | P2 | Room list: the RWF figure follows the Fri–Sat price, so it reads as the weekend price | RWF sits next to the standard price it converts | ✅ Live 25 Nov |
| R2-B5 | P2 | The calendar reopens on the current month after saving another month's prices | It reopens on the month that changed | ✅ Live 25 Nov |
| R2-B6 | P1 | The approval page hides the host profile and the business details, though both reach guests | Both shown before approving, with the host's consent state | ✅ Live 25 Nov |
| R2-B7 | P3 | Admin sign-in still sets the old navy browser colour on phones | Ink | ✅ Live 25 Nov |

Improvements to build (not started):

| ID | Priority | Side | Improvement | Why |
|---|---|---|---|---|
| R2-T1 | **P1** | Travellers | Funnel analytics: search → hotel view → ask → checkout → paid, with the channel (`utm_source`), stored in Fichua's own database and shown in admin; no third-party tracker | No go-to-market decision can rest on data today |
| R2-T2 | **P1** | Travellers | Destination pages ("Where to stay near Volcanoes National Park", "Lake Kivu", "Ouidah") listing reviewed places with plain facts, in the sitemap with schema.org data | Travellers decide in AI answers and search before they reach a booking site |
| R2-O1 | **P1** | Owners | Owners see their "Ask on WhatsApp" enquiries (`ASK-` codes) and a monthly count (the count is on the new owner home; the list is still to do) | The first proof of value, before any booking |
| R2-A1 | **P1** | Admin | Dashboard: enquiries, enquiry-to-booking rate, hotels with a host profile, approvals as a list (enquiries and verified places are on the dashboard; the rate and the list are still to do) | The numbers that run the pilot |
| R2-T3 | P2 | Travellers | One WhatsApp button per phone screen (the sticky bar); the others become text links | Three equal calls to action dilute the path to booking |
| R2-T4 | P2 | Travellers | "Share with family" on WhatsApp, with the dates and the total | Many trips are decided with family on WhatsApp |
| R2-T5 | P2 | Travellers | Shortlist and compare up to three places, no account | Travellers compare in tabs and lose track |
| R2-T6 | P2 | Travellers | Confirmation email matching the booking page (same as P1 #6; needs a domain) | Today the booking lives on a bookmarked page |
| R2-T7 | P2 | Travellers | Search suggestions for regions, parks and lakes | People type "Lake Kivu", not "Rubavu" |
| R2-O2 | P2 | Owners | The review step suggests the optional host profile | Owners may submit without ever seeing it |
| R2-O3 | P2 | Owners | A caption on each photo, also used as alt text | Guests and search engines read captions |
| R2-O4 | P2 | Owners | Bookings totals two per row on phones (✅ done in round 4) | "after commission" wraps over three lines |
| R2-O5 | P2 | Owners | A "Join with my code" button at the top of the partner page on phones | The form starts below a full screen of pitch |
| R2-O6 | ~~P2~~ | Owners | ~~"I reply within …", shown to guests once reply times are measured~~ **Dropped 25 Nov 2026** with ranking by reply speed: no reply-speed features | — |
| R2-A2 | P2 | Admin | Finance export (CSV) | Month-end work happens in a spreadsheet |
| R2-A3 | P2 | Admin | Audit trail for approvals, commission changes and hiding a hotel | Needed once several people use admin |
| R2-T8 | P3 | Travellers | An occasion at checkout (anniversary, birthday), passed to the host | A personal touch the host can act on |

Setup still blocking (SET-02 to SET-04 in the sheet): the WhatsApp access token (messages wait in the outbox), the
founder decisions above, and real photos and host stories for the founding properties.

## 🔜 P1 — next

| # | Feature | Needs |
|---|---|---|
| 1 | Switch Stripe from test mode to live (test mode is connected and working). Go-live item 5 (13 Dec 2026), after Gate 0. Not needed for the Rwanda beta: payments in Rwanda go through PawaPay, not Stripe (the founder, 17 Dec 2026) | US company, Stripe account activation, `sk_live_` key |
| 2 | Connect WhatsApp: connected 26 Nov 2026 on Meta's test number (a first test message reached the founder's phone); 19 template versions sent to Meta for approval. Next: add Fichua's real number, verify it and switch to it (+1 201-435-6758 was added by mistake and removed). Go-live item 4 (13 Dec 2026): still on the test number, and replies reach nobody | A real number for Fichua |
| 3 | French for the partner portal and guest site (Benin, Côte d'Ivoire) | — |
| 4 | Automatic payouts to hotel bank accounts (Stripe Global Payouts: Benin + CI; Rwanda on request) | Stripe access |
| 5 | Map view on the guest results page (hotels already have pins) | — |
| 6 | Email confirmations (needs a verified domain). Go-live item 7 (13 Dec 2026): production has no email service | An email-sending service, its records added in Lovable beside Forward Email's (fichua.co is live since 3 Dec 2026, #25) |
| 7 | ✅ Done 26 Nov 2026: MIT's written OK arrived and the three logos show (mit.png rebuilt from MIT's official black lock-up; `MIT_LOGOS_APPROVED=0` turns them off). Swap in official SVG files if MIT sends them | ([guide](BRAND_ASSETS.md)) |
| 18 | Paradise Camp (Jacqueville) photos, now for the "Beach, lakes & lagoons" tile (the wild tile shows Nyungwe's forest since 13 Dec 2026): its photos online are copyrighted, so ask the owner for written permission, or invite Paradise Camp to join (a fully checked place's own photo replaces the tile picture automatically) | The owner's OK |
| 21 | WhatsApp messages in Chinese and Portuguese for travellers who book in those languages: new template versions need Meta's approval; until then they choose English or French at checkout | Meta approval |
| 22 | Native speakers sign off the Chinese and Portuguese pages (home, search, place, checkout, booking) before they are promoted | A Chinese and a Brazilian reader |
| 23 | Reaching travellers in mainland China: *.vercel.app addresses and Wikimedia images are blocked there, and Google Fonts too (now non-blocking). fichua.co is live since 3 Dec 2026 (#25) and every link the site sends uses it (whether it opens in mainland China is untested); still to do: host the two Wikimedia tile photos on Fichua, and consider serving Fichua's fonts from its own address | OK to download |
| 25 | ✅ Done 3 Dec 2026: Fichua's own address, **https://fichua.co** (chosen that day over fichuabooking.com), live with its certificate. Its A records were added in Lovable, where fichua.co was bought ([DEPLOYMENT.md](DEPLOYMENT.md#own-address-fichuaco)). `PUBLIC_URL` points links, canonical pages, the sitemap, calendar files and Stripe's return pages at it; the Stripe webhook moved there; the CLAUDE.md smoke check uses it; fichuapilot.vercel.app serves the same site; the reels' end card says fichua.co/partners. Still waiting: www.fichua.co (its CNAME in Lovable) and fichuabooking.com (on "client hold" at Name.com), which send visitors on to fichua.co once their records are in (`python scripts/vercel_domains.py`) | www CNAME in Lovable; fichuabooking.com's hold lifted |
| 24 | WeChat for Chinese travellers: WhatsApp is blocked in mainland China, so "ask your host" and confirmations need another channel for them | Decision on channel |
| 20 | Owner pricing (decided 29 Nov 2026): ✅ the owners' page shows it since 29 Nov ("We grow with you": a monthly subscription equal to one night's rate, plus 7% commission; pilot: no fees for the first 3 months and until the first 10 bookings; a hotel manager built in). Decided 29 Nov: during the pilot the founder sets each pilot partner's commission to 0% by hand (Admin → the place's review page → Commission for this hotel), and back to 7% once both conditions are met; not the default commission in Settings, which the owners' page shows. Still to do: bill the subscription after the pilot (P2 #10, Admin → Settings has a Hotel Manager fee) and give 30 days' notice as partner terms §6 require | — |
| 19 | WhatsApp messages in the voice of [VOICE.md](VOICE.md): the next template version can shorten them; keep "Manage booking" (the menu says it too) | Meta re-approval |
| 26 | The December brief, steps 2 to 4 (design canvas of 5 Dec 2026): 2 book with confidence (part A shipped 5 Dec: Help & contact, the seal that says how, the stay page host first; part B shipped 5 Dec: results at /stays, Explore with the three country pages, Meet the hosts and a page per host; part C, My Bookings by email link, built 5 Dec and waiting for an email service: an SMTP account for fichua.co (for example bookings@fichua.co), its SPF and DKIM records in Lovable's DNS, SMTP_URL and MAIL_FROM on Vercel, and the service named in the privacy policy). Country pages: events, visas, travel advice and practical tips once the team has verified them; no host has ticked the box in production yet, so Connect is not in the header. Before real bookings: Fichua's WhatsApp number and email in Admin → Settings (production still had neither on 13 Dec 2026, go-live item 3, so "Talk to our team" stays hidden), confirmed support hours, and a published complaint and escalation process. "Verified remotely" can't appear yet: two of the five checks are the visit and photos taken on site, so remote versions of them would be needed (the founder's call); 3 reasons to go (Special offers, collections, Compass), 4 belong (hosts' stories, True Connections, My Fichua accounts). Each pillar joins the header once its page exists. The home page's hosts (03, 06), True Connections (07), collections and press wait for real content; a desktop search bar that stays at the top is still to build | Host portraits and stories with consent; a go-ahead for each step |
| 28 | Mobile money through PawaPay (built 8 Dec 2026, see Shipped): connect the sandbox (a sandbox API token in `.env` and on Vercel; `https://fichua.co/api/pawapay/callback` for Checkouts, Deposits, Refunds and Payouts in PawaPay's dashboard), test with PawaPay's test numbers ([DEPLOYMENT.md](DEPLOYMENT.md#mobile-money-pawapay)), and record each host's mobile money number in Admin. The sandbox is its own PawaPay account (sign-up at dashboard.sandbox.pawapay.io/#/merchant-signup); tokens from dashboard.pawapay.io are live ones, refused by the sandbox. Live only after Gate 0: PawaPay's production account (active since 8 Dec 2026, deposits and refunds only: no payouts in our three countries, no Wave), a fresh production token and `PAWAPAY_ENVIRONMENT=live`. Payouts by PawaPay pay real money only once cards are live too. 8 Dec: a request PawaPay turns away with an HTTP error now counts as refused, so a payout it won't make goes back to the team instead of staying at "Sending". 15 Dec: finished for Rwanda (signed callbacks, the account's limits, late payments, every failure in four languages; see Shipped). The only token in `.env` is still the live one from 8 Dec, so the sandbox run waits for a sandbox token; then turn on signed callbacks in PawaPay's dashboard | A sandbox token (the separate sandbox account); PawaPay to enable payouts on the live account; Gate 0 before live |
| 27 | Logo: vector masters (SVG) of the wordmark and the icon, to replace the PNGs traced from the logo pictures (same names, no code change, [BRAND_ASSETS.md](BRAND_ASSETS.md#the-fichua-logo)); set the new WhatsApp profile picture (`design/brand/whatsapp-profile-640.png`) on Fichua's WhatsApp Business account | SVG files from the designer; an OK to change the WhatsApp profile |

## 💡 P2 — later

| # | Feature |
|---|---|
| 8 | Deposit / pay-at-hotel options per hotel |
| 9 | ✅ Built 8 Dec 2026: mobile money (MTN MoMo, Orange Money, Moov, Wave, Airtel) through PawaPay, one regional aggregator; connecting it is P1 #28 |
| 10 | Hotel Manager subscription billing (monthly fee, deducted from payouts) |
| 11 | Several users per hotel; one login for hotel groups |
| 12 | Rate options: non-refundable discount, minimum stay, promotions |
| 13 | Calendar sync with Booking.com / Airbnb (iCal) |
| 14 | Reviews after stay, wishlists, guest accounts. Reviews were designed on 13 Dec 2026 and parked (the founder's "Not now"): one review per paid, completed stay, asked on WhatsApp the morning after check-out, covering the place, the host's welcome and booking with Fichua; shown from 3 reviews, never refused for being negative, and added to the place's search data; built in three steps once real stays exist |
| 15 | Request-to-book for hotels with unreliable calendars |
| 16 | Photos to object storage (Supabase Storage / S3) instead of the database |
| 17 | Password reset by email / WhatsApp code; Google sign-in |

## Tech debt / ops

- ✅ OPS-01, fixed 13 Dec 2026 (889dd7c): schema changes ran on every cold start and could wait on database locks
  (the first place page after the 26 Nov deploy took 193 s). They now run once per schema version, one server at a
  time (R10-03).
- ✅ Rate limits on admin and partner sign-ins, sign-up codes, checkouts, asks and the My Bookings link (checked
  13 Dec 2026).
- Automated database backups (Supabase free tier has none): nightly `pg_dump` via GitHub Actions. Go-live item 6.
- Browser end-to-end tests for the booking and onboarding funnels: the headless-Edge runs in `qa/` (round 10,
  13 Dec 2026) cover them locally, but nothing runs them on each push.
