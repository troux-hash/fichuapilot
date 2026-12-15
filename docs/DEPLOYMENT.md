# Deploying Fichua (GitHub → Vercel + Supabase)

## Current setup (live)

| | |
|---|---|
| Live site | **https://fichua.co** since 3 Dec 2026 ([below](#own-address-fichuaco)). https://fichuapilot.vercel.app serves the same site |
| Code | github.com/troux-hash/fichuapilot (branch `main` = production) |
| Hosting | Vercel project `fichuapilot`, functions in `pdx1` (Oregon) |
| Database | Supabase Postgres, us-west-2 (Oregon), via the transaction pooler |
| Payments | Stripe, **test mode** (US account, USD). Webhook `https://fichua.co/api/stripe/webhook` (checkout.session.completed / async_payment_succeeded; moved from fichuapilot.vercel.app on 3 Dec 2026, same endpoint and secret), created through the API; its signing secret is `STRIPE_WEBHOOK_SECRET` |
| Mobile money | PawaPay, **built 8 Dec 2026 and finished for Rwanda 15 Dec, not connected yet**: checkout says "Coming soon" until `PAWAPAY_API_TOKEN` is set ([set-up below](#mobile-money-pawapay)) |
| Analytics | Google Analytics 4, **on since 9 Dec 2026**: `GA_MEASUREMENT_ID` = `G-RF0EC78XSH` on Vercel, Production only (previews don't count visits). To switch it off, delete the variable and redeploy. Public pages only, after the visitor accepts; the privacy policy names it and is dated `ANALYTICS_ADDED` (services/legal.py). In the property (Admin → Data collection and modification), keep Google signals, ad personalisation and user-provided data collection off, and data retention at 14 months at most. Google's tag for the property starts by itself as it loads and ignores a later `config`, so `app.js` sets the trimmed address before `js`; the test ID of the local launch config `fichua-ga` doesn't behave like that, so check analytics changes on fichua.co too (with Google's requests stubbed in the page, nothing is sent) |
| Search engines | Google Search Console, **verified 12 Dec 2026**: Domain property `fichua.co`, proven by the CNAME `7vj2dkzggkwk` in fichua.co's DNS ([below](#own-address-fichuaco)); removing that record un-verifies it. Sitemap `https://fichua.co/sitemap.xml` submitted 12 Dec (40 pages, read the same day); indexing requested for `/`, `/destinations/rwanda` and `/destinations/cote-d-ivoire`. Owners and other users: Search Console → Settings → Users and permissions. **Bing Webmaster Tools**: `fichua.co/` imported from Search Console on 12 Dec 2026; the import brought no sitemap, so it was submitted there on 13 Dec, along with the same three pages through URL Submission (100 a day). Bing's reports take up to 48 hours to fill in. **IndexNow** (13 Dec 2026): the live site tells Bing and the engines that share IndexNow (Yandex, Seznam, Naver, Yep) which public pages are new, changed or gone, right after each change by the team or a host, and in the daily job below (`fichua/services/indexnow.py`). Its key is derived from `SECRET_KEY` and served at `https://fichua.co/<key>.txt`, so a new `SECRET_KEY` brings a new key by itself. Only the production deployment sends (`VERCEL_ENV=production` with `PUBLIC_URL` set). To send the whole sitemap at once (after an outage, say): `.venv\Scripts\python scripts\indexnow.py` (`--check` only checks the key file). What Bing received: Webmaster Tools → IndexNow |
| WhatsApp | Connected (26 Nov 2026) through the Cloud API with Meta's test number +1 555-422-4130, which only reaches the up to 5 numbers listed under "To" on the app's API Setup page. Messages are sent as approved **templates** (`fichua/services/whatsapp_templates.py`, English + French): `python scripts/whatsapp_templates.py list` shows their approval. Settings: `WHATSAPP_TOKEN` (system user Fichua-api), `WHATSAPP_PHONE_NUMBER_ID` and `WHATSAPP_BUSINESS_ACCOUNT_ID` in `.env` and on Vercel. To move to the real number: verify it in WhatsApp Manager, register it for the Cloud API, then change `WHATSAPP_PHONE_NUMBER_ID` and redeploy. `WHATSAPP_SEND_MODE=text` sends free text instead (only reaches people who wrote to you in the last 24 h) |
| Admin sign-in | Named accounts with optional two-step login (Admin → Team). The shared `ADMIN_PASSWORD` signs in only until the first account exists. Locked out: `python scripts/admin_users.py reset <email>` (uses the live `DATABASE_URL`). Failed sign-ins, wrong access codes and checkouts are rate-limited per IP (`fichua/services/ratelimit.py`) |
| Legal pages | `/terms`, `/privacy`, `/partners/terms`. Fill in the legal company name and contact email in Admin → Settings, and have a lawyer review the text before taking real bookings |
| Payout job | Vercel Cron, daily 06:00 UTC → `/api/cron/payouts` (protected by `CRON_SECRET`); it also asks PawaPay about mobile money payments, refunds and payouts still waiting, in case a callback was missed, and tells IndexNow about any public page whose change it didn't hear about |

**Every push to `main` deploys automatically.** Check a deploy with
`python scripts/vercel_status.py --wait` (needs `VERCEL_TOKEN` in `.env`).

## Own address: fichua.co

Chosen and live on 3 Dec 2026: fichua.co is the main address, with a Let's Encrypt certificate that Vercel renews.
www.fichua.co, fichuabooking.com and www.fichuabooking.com are on the same Vercel project and send visitors on to it
(308) once their records are in. fichuapilot.vercel.app serves the same site.
`python scripts/vercel_domains.py` lists each address and the records it still needs (`add <domain> [--to <main>]`
adds one).

Where the records are set:
- **fichua.co** was bought through Lovable on 31 Mar 2026 (Name.com is the registrar behind it), so its DNS is edited
  in Lovable, not at Name.com: Workspace settings → Workspace domains → fichua.co → Advanced → DNS records →
  Add record, by a workspace owner or admin, with Host `@` for the bare domain. If fichua.co is connected to a Lovable
  project, disconnect it there first (the registration stays): Lovable keeps @ and www for a connected project.
- **fichuabooking.com** is registered through Name.com too. If it isn't in Lovable's Workspace domains, it is in a
  Name.com account, whose DNS screen takes an empty Host for the bare domain. Delete its placeholder A record
  (34.111.179.208) when adding these.

| Domain | Type | Host | Value |
|---|---|---|---|
| fichua.co | A | @ (the bare domain) | 216.198.79.1 |
| fichua.co | A | @ (the bare domain) | 64.29.17.1 |
| fichua.co | CNAME | www | a20ac913658ebfff.vercel-dns-017.com |
| fichua.co | CNAME | 7vj2dkzggkwk | gv-djcnaocf7n5hne.dv.googlehosted.com (Google Search Console: keep it) |
| fichuabooking.com | A | @ (the bare domain) | 216.198.79.1 |
| fichuabooking.com | A | @ (the bare domain) | 64.29.17.1 |
| fichuabooking.com | CNAME | www | a20ac913658ebfff.vercel-dns-017.com |

- Leave fichua.co's MX and TXT records alone: they deliver its email through Forward Email. Also leave the records
  Lovable created itself: `support` and `email.support` (Mailgun) and `notify` (NS to Lovable's servers, locked).
  Don't change the nameservers (Lovable: Advanced → Nameservers): moving them takes the email offline until every
  record is recreated.
- Keep the CNAME `7vj2dkzggkwk`: it proves to Google Search Console that Fichua owns fichua.co (verified 12 Dec 2026).
- Lovable's form cut a TXT value typed into it right after its first "=" (Google's TXT code, 10–12 Dec 2026). After
  adding a TXT record there, check what DNS serves (`Resolve-DnsName <name> -Type TXT -Server ns1hwy.name.com`), and
  prefer a CNAME when a service offers one.
- fichuabooking.com is on "client hold" at Name.com. Its record last changed on 20 Nov 2026, 15 days after it was
  registered, which is when a domain goes on hold if its owner's email address wasn't confirmed. It works once
  Name.com lifts the hold.
- Status on 12 Dec 2026: fichua.co's records are all in, www's since 10 Dec. Vercel didn't issue www's own certificate
  by itself, so it was requested through its API on 12 Dec (what `vercel certs issue www.fichua.co` does); it renews
  automatically. Still to add: fichuabooking.com's three records once its hold is lifted.
- Done 3 Dec 2026: `PUBLIC_URL=https://fichua.co` on Vercel for production (invite and share links, canonical
  pages, the sitemap, calendar files and Stripe's return pages use it, whichever address a visitor came in by); the
  Stripe webhook moved to `https://fichua.co/api/stripe/webhook`; the smoke check in CLAUDE.md uses fichua.co.
  Making fichuapilot.vercel.app redirect to fichua.co is now safe (Stripe no longer calls it) but not set up.

## Mobile money (PawaPay)

Built 8 Dec 2026. Where a place is in Rwanda (MTN MoMo, Airtel Money), Benin (MTN MoMo, Moov Money) or Côte d'Ivoire
(MTN MoMo, Orange Money, Moov Money, Wave), checkout offers mobile money beside the card. The traveller pays the place's
own currency on PawaPay's page: the dollar total at the rate in Admin → Settings, to the nearest 100, the same figure
as the "≈" amount the site shows. Cancelling refunds the wallet that paid. Once the team records a place's mobile
money number (Admin → the place → Payouts by mobile money), its payouts go by PawaPay too, in its currency; without a
number they stay by hand. Fichua believes only what PawaPay says when Fichua asks it with its own token: a callback
just names the payment to look up. A request PawaPay turns away (an HTTP 4xx answer other than 408 or 409, such as a
token or an operation the account doesn't allow) counts as refused, with PawaPay's reason in the team's note; timeouts
and 5xx answers stay unknown and are asked about again later with the same id, which PawaPay never pays twice. Code:
`fichua/services/pawapay.py` (the API), `mobile_money.py` (bookings and refunds), `payouts.py`.

Finished for Rwanda on 15 Dec 2026, checked against PawaPay's v2 documentation that day:
- **Signed callbacks.** A callback PawaPay signs (HTTP Message Signatures, ECDSA P-256) is checked against PawaPay's
  public key for the environment, fetched from PawaPay. Once the account signs its callbacks, an unsigned or wrongly
  signed one is turned away (401) and the logs say "PawaPay callback turned away". Either way a callback only names a
  payment: Fichua still asks PawaPay what happened to it.
- **The account's own limits.** PawaPay publishes no limits for Rwanda: each account has its own, in its active
  configuration. Fichua reads it when a payment starts (if its copy is over 6 hours old), in the daily job and with
  Finance → "Check mobile money now". A network that can't take the amount, or is closed, isn't offered. If none can,
  the traveller is told why: more than mobile money takes in one payment (pay by card), or not taking payments now.
- **Late payments.** A payment that comes through after the room's hold ran out confirms the booking if the room is
  still free. Otherwise it goes straight back to the wallet that paid, and Finance shows it as "Paid too late" until
  PawaPay says the money is back.
- A try that failed on PawaPay's page, PawaPay out of reach, and a refund PawaPay refuses are each said plainly, in
  English, French, Chinese and Portuguese. A refund PawaPay refuses leaves the booking as it was.

Connect the sandbox (no real money):
1. The sandbox is a separate PawaPay account with its own sign-up:
   https://dashboard.sandbox.pawapay.io/#/merchant-signup (log in at dashboard.sandbox.pawapay.io). A token made in
   the production dashboard (dashboard.pawapay.io) is a live token: the sandbox refuses it, and it must not be used
   before Gate 0. In the sandbox dashboard → Developers → API tokens, create a token. Put it in `.env` as
   `PAWAPAY_API_TOKEN`, and the same value on Vercel (Project → Settings → Environment Variables, Production), then
   redeploy. `PAWAPAY_ENVIRONMENT` stays `sandbox` (the default).
2. Developers → Callback URLs: `https://fichua.co/api/pawapay/callback` for Checkouts, Deposits, Refunds and Payouts
   (the same address for all four).
3. Turn on signed callbacks in the dashboard's signature settings. Fichua notices within a day (at once with
   Finance → "Check mobile money now") and from then on turns away a callback that isn't signed.
4. Check: `/api/health` says `"mobile_money": "sandbox"`, and Admin's sidebar says "Mobile money: PawaPay sandbox".

PawaPay's sandbox test numbers (from PawaPay's docs, 8 Dec 2026):

| Country | Network | Payment and payout go through |
|---|---|---|
| Rwanda | MTN MoMo | 250783456789 |
| Rwanda | Airtel Money | 250733456789 |
| Benin | MTN MoMo | 22951345789 |
| Benin | Moov Money | 22995345789 |
| Côte d'Ivoire | MTN MoMo | 2250503456789 |
| Côte d'Ivoire | Orange Money | 2250734567890 |
| Côte d'Ivoire | Moov Money | 2250103456789 |

Rwanda numbers that fail or wait (checked again 15 Dec 2026): MTN 250783456039 (not approved), 250783456029 (no
account), 250783456019 (limit reached), 250783456069 (unspecified failure), 250783456129 (stays pending); Airtel
250733456039 (not approved), 250733456049 (not enough money), 250733456069 (unspecified failure), 250733456129 (stays
pending). Payouts to 250783456089 fail (recipient not found). PawaPay has no refund test numbers for Rwanda, and Wave
has no sandbox numbers.

Going live, **only after Gate 0** (the legal review): PawaPay's production account (dashboard.pawapay.io, after their
business checks), a production token in `PAWAPAY_API_TOKEN` with `PAWAPAY_ENVIRONMENT=live` on Vercel, and the same
callback URL in the production dashboard. Local runs (`scripts/dev.py`) always use the sandbox, so a live token is
refused there. Payouts by PawaPay pay real money only once cards are live too: a booking may have been paid on the
test checkout. PawaPay's page closes 5 minutes before the room's hold ends (Admin → Settings → room hold), so a late
payment still finds its room.

The production account as checked on 8 Dec 2026 (read-only, `GET /v2/active-conf`): active, with deposits and refunds
on every network above except Wave, and **no payouts** in Rwanda, Benin or Côte d'Ivoire. Its callback URLs for
Deposits, Refunds and Checkouts already point to `https://fichua.co/api/pawapay/callback`. Before going live, ask
PawaPay to enable payouts (and Wave, if wanted); until they do, every payout PawaPay turns away goes back to the team
("Send now" again, or pay by hand).

The steps below are how this was set up — only needed for a fresh environment.

Total cost to start: **$0**. Read the cost notes at the bottom before you take real bookings.

## 1. Supabase (database) — 5 minutes

1. Create a project at supabase.com (pick the region closest to your guests, e.g. Frankfurt/eu-central-1 for East Africa + Europe).
2. Save the database password somewhere safe.
3. Click **Connect** (top bar) → **Transaction pooler** → copy the URI. It looks like:
   `postgresql://postgres.<ref>:<PASSWORD>@aws-0-<region>.pooler.supabase.com:6543/postgres`
   - Use the **pooler (port 6543)**, not the direct connection: Vercel functions are short-lived and IPv4-only.
4. Tables are created automatically on the first request. (Or paste `fichua/schema.sql` into the SQL editor.)
5. Load the sample hotels, either:
   - **Admin UI**: after deploy, go to `/admin` → upload `data/samples/all_hotels_synthetic.xlsx`, or
   - **CLI**: `DATABASE_URL="<uri>" python scripts/import_excel.py data/samples/all_hotels_synthetic.xlsx`

## 2. GitHub — 2 minutes

Create an **empty private** repo (no README), then from this folder:

```bash
git remote add origin https://github.com/<you>/fichua.git
git push -u origin main
```

## 3. Vercel — 3 minutes

1. vercel.com → **Add New → Project** → import the GitHub repo. Framework preset: **Other**. No build command.
2. **Environment Variables** (Production + Preview):
   | Name | Value |
   |---|---|
   | `DATABASE_URL` | Supabase pooler URI from step 1 |
   | `ADMIN_PASSWORD` | a strong password |
   | `SECRET_KEY` | `python -c "import secrets; print(secrets.token_hex(32))"` |
3. Deploy. Check `https://<project>.vercel.app/api/health` → `{"status":"ok","database":"postgres"}`.

From now on: **every `git push` to `main` deploys to production; every other branch / PR gets its own preview URL.**

## 4. Iterating

```bash
git checkout -b feature/map-view    # work on a branch
# ...change code, run tests...
git push -u origin feature/map-view # Vercel posts a preview URL on the PR
# merge the PR → production deploy
```

## Moving to AWS later

The app only needs `DATABASE_URL`. To move the data:

```bash
pg_dump --no-owner --no-acl "<supabase direct URI>" > fichua.sql
psql "<aws rds URI>" < fichua.sql
```

Then change `DATABASE_URL`. The app itself runs anywhere Python runs (`uvicorn fichua.main:app`) — AWS App Runner, ECS, Lambda (via Mangum), or a VM.

## Cost & limits (checked Nov 2026 — re-verify on the pricing pages)

| Service | Free tier | Watch out for |
|---|---|---|
| **Vercel Hobby** | Free, generous bandwidth & function time | **Non-commercial use only.** Once Fichua takes real bookings as a business, Vercel's terms require **Pro (~$20/user/month)**. Max request body 4.5 MB (Excel uploads are capped at 4 MB). |
| **Supabase Free** | 500 MB database, 2 projects | **Pauses after 7 days without activity** (one click to resume). **No automatic backups** — see backlog. Pro is ~$25/month. |
| **GitHub** | Free private repos | — |
| Images (Unsplash hot-links) | Free | Fine for a demo; replace with your own photos in Supabase Storage before launch (backlog #16). |
