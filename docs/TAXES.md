# Taxes on stays

Since 8 Dec 2026, every tax due on a stay in Rwanda, Benin and Côte d'Ivoire is:

- **explicit**: added to the host's price and shown line by line before the traveller pays, with its rate, the authority that receives it and the law;
- **collected** with the payment, by card or mobile money;
- **paid directly to the authority** by Fichua, which records the date and the authority's receipt number. Each booking page then shows them.

The founder asked for it in these words: *"An important part of fichua is transparency add for each country all relevant taxes to be collected and paid to the authorities. These should be explicit, collected and paid directly to the relevant authorities"*.

The rules are in `fichua/services/taxes.py` (`RULES`, `CI_CLASSES`, `CHECKED_ON`). The public page is **/taxes** ("Taxes by country", linked in the footer, at checkout, on booking pages and in Help). It is in English, French, Chinese and Portuguese.

> **Gate 0.** This is built and live in test mode. It does not answer the legal questions at the end of this page. A tax adviser in each country must confirm them before the first real payment. Test bookings owe nothing.

## The taxes

Rates checked on 8 Dec 2026, against the sources linked.

| Rule | Country | Tax | Amount | Who receives it | Paid by | Law |
|---|---|---|---|---|---|---|
| `RW-TOURISM` | Rwanda | Tourism tax on accommodation | 3% of the price before taxes | Rwanda Revenue Authority (RRA) | the 15th of the next month | Law nº 015/2025 of 27 May 2025, in force since 1 July 2025 ([RRA](https://www.rra.gov.rw/fileadmin/Folder_for_2025/TOURISM_TAX_ON_ACCOMODATION_Eng_2025_Ok.pdf)) |
| `RW-VAT` | Rwanda | Value Added Tax | 18%, **only for places registered for VAT** | RRA | the 15th | Law nº 049/2023, amended by Law nº 009/2025 ([RRA](https://www.rra.gov.rw/fileadmin/Folder_for_2025/BASIC_INFORMATION_version_2025.pdf)) |
| `BJ-SEJOUR` | Benin | Taxe de séjour | per room and night, by the night's price: 500 FCFA up to 20,000 FCFA; 1,500 FCFA up to 100,000; 2,500 FCFA above | Direction générale des impôts (DGI) | the 10th | Loi de finances pour 2019 (loi nº 2018-39) |
| `BJ-TVA` | Benin | TVA | 18%, **only for places registered for VAT** (régime du réel) | DGI | the 10th | Code général des impôts (loi nº 2021-15) |
| `CI-TDT` | Côte d'Ivoire | Taxe pour le développement touristique | 2.5% of the price before taxes | DGI, for the State and the Tourism Development Fund | the 15th | Annexe fiscale 2026 (loi de finances nº 2025-987) |
| `CI-NUITEE` | Côte d'Ivoire | Taxe communale de nuitée | per room and night, by class: hotel without stars 500 FCFA, 1★ 1,000, 2★ 1,500, 3★ or more 2,000; furnished residence 1,000 (Abidjan or a town over 20,000 people) or 500 | the town council (commune) | the 15th | Annexe fiscale 2026, article 15 |
| `CI-TVA` | Côte d'Ivoire | TVA | 18%, **only for places registered for VAT** (réel simplifié or normal) | DGI | the 15th | Code général des impôts |

Notes from the research, which the code leaves out:

- **Rwanda.** The tourism tax applies to every place to stay since 1 July 2025. It is 3% of the price before VAT.
- **Benin.** The taxe de séjour by price band replaced the old taxe de nuitée in 2019.
- **Côte d'Ivoire.** The TDT went from 1.5% to 2.5% of the price before VAT in the 2026 finance law. The taxe communale de nuitée is new in that law, in force since 5 January 2026.

## How the money works

- **Host's price.** The host sets the price **before taxes** (the calendar and room forms say so). Fichua adds the taxes on top. The traveller's total is all-in: `bookings.total_price = room_total + tax_total`.
- **Fichua's fee** is a share of `room_total` only, never of the taxes. The host's payout is `room_total − fee`, so hosts receive what they did before.
- **Fixed amounts in francs.** Benin's and Côte d'Ivoire's per-night taxes are set in FCFA. They become dollars at the team's rate in Admin → Settings when the traveller books. The authority receives the franc amount, which each line keeps (`local_amount`).
- **The money bar** shows three parts: the host's share, the taxes and Fichua's fee. The "where your money goes" panel lists them, and checkout has a row per tax.
- **The card payment** (Stripe) shows the room and each tax on its own line. Mobile money takes the all-in amount in francs.

## A booking's taxes (table `booking_taxes`)

1. **Booked.** One line per tax, as the traveller saw it: status `pending`.
2. **Paid.**
   - With real money (a live card key, or PawaPay in production), the lines become `due` for the month of the payment (`period`). The due date is the rule's day of the next month.
   - A test payment makes them `test`: nothing is owed.
3. **Paid to the authority.** The team records the payment in **Admin → Taxes**. The lines become `paid` and link to the payment (table `tax_remittances`: tax, month, place, francs, date, receipt number, note, who recorded it). The booking page and the receipt then say "Paid on 15 Jan 2027 · receipt RRA-…".
4. **Refunded.**
   - A cancellation in time refunds everything, and lines not yet paid become `void`.
   - A line already paid to the authority stays `paid`. A negative `due` line (a credit) comes off Fichua's next payment to that authority for that place.
   - A no-show on a non-refundable rate keeps its taxes due. See question 9.

## The team's work

- **On a place's review page (Admin → Approvals → the place → Taxes on stays):**
  - tick **Registered for VAT** once its registration is checked;
  - in Côte d'Ivoire, set its **class** for the night tax. Without it, hotels follow the stars they list and apartments count as furnished residences in a large town.
  - New prices follow at once. Bookings already made keep their lines.
- **Admin → Taxes** shows:
  - what is to pay, by tax, month and place, with the place's business name and tax number, the late ones first;
  - each line's bookings as a CSV, for the declaration;
  - a form to record each payment: date, receipt number (required) and a note;
  - the payments already made, the rules, and what test bookings would have owed.
- **Finance** shows the taxes collected separately from sales and commission.

## When a law changes

Change the rule in `RULES` and `CHECKED_ON` in `fichua/services/taxes.py`, in one reviewed commit with the new source. New prices change at once. Bookings already made keep the lines the traveller saw. Update this page and the terms if the change is more than a rate.

## Before real money: questions for a tax adviser (Gate 0)

1. **Who files and pays.**
   - In all three countries, the place to stay is the legal collector of these taxes and the VAT registrant.
   - Can Fichua pay them on the place's account, under its tax number, as the partner terms now say?
   - Or must Fichua pay the place and let it pay the authority? Then the booking page would say "paid to your host for the authority".
   - What mandate does each authority accept (RRA e-tax, Benin e-services, Côte d'Ivoire e-impots and the communes)?
2. **Benin's platform VAT.** Is Fichua, as a foreign digital platform, liable under the CGI provisions on platforms (art. 258 and following)? Was the 2027 finance law adopted with changes?
3. **Benin's taxe de séjour.** Is it per room or per person a night? Fichua charges per room and night. The bands follow the 2019 finance law as reported. Confirm with the current CGI.
4. **Côte d'Ivoire's night tax for residences.** The rates for furnished residences differ between sources. Also: who decides a place's class (the ministry's official classification, not the stars a place lists)?
5. **Côte d'Ivoire's TDT.** Its base (the price before VAT?), any turnover threshold (5 million FCFA was mentioned), and whether it is declared to the DGI or to the Tourism Development Fund directly.
6. **VAT on the tourism taxes.** Is VAT charged on top of the tourism tax or the TDT, or only on the room price? Fichua charges each tax on the price before taxes.
7. **Fichua's own VAT on its fee.**
   - Côte d'Ivoire's rules for non-resident digital platforms, and the 30% withholding on foreign services.
   - Rwanda's 2026 order on digital services.
   - Benin's.
   - Fichua's fee is not taxed today.
8. **The receipt.** Does the traveller need an invoice from the place, with VAT shown, for VAT-registered places? Fichua's receipt shows the taxes and who receives them, but it is Fichua's receipt.
9. **No-shows and late cancellations.** Are taxes due on nights not stayed but paid (non-refundable rates)? Fichua keeps them due.
10. **Hosts who already included taxes in their prices.** Every price is now before taxes, so travellers pay more where a host had included them. Ask each place to confirm or lower its prices before launch.

The traveller terms (§1 and §2) and the partner terms (§2 and §3) say that prices include the taxes, that Fichua collects them and pays them to the authorities, and that hosts set their prices before taxes. They are dated 8 Dec 2026. Have them reviewed with the rest of Gate 0: these questions are the "tax memos" item of the legal risk assessment of 29 Nov 2026.
