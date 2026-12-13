"""IndexNow (13 Dec 2026): tells Bing and the search engines that share its list (Yandex, Seznam, Naver, Yep) which
public pages are new, changed or gone, so they read them within minutes instead of at their next visit. Google doesn't
take part: it reads the sitemap (Search Console). ChatGPT's search and Copilot draw on Bing's index.

The pages are the sitemap's (services/seo.py). After each change by the team or a host (main.py) and once a day as a
backstop (the daily cron), sync() compares them with the list it last sent, kept in settings under "_indexnow", and
sends only the difference: a page that is new or gone, a place whose last change (its lastmod) moved, and, when places
or hosts come or go, the pages that list them. The first sync sends every page. Only the live site sends
(VERCEL_ENV=production with PUBLIC_URL set): never local runs, tests or Vercel's previews.

The key proves the pages are ours: the site serves it at /<key>.txt (routes/public.py). It is derived from SECRET_KEY,
so it needs no setting of its own and follows SECRET_KEY if that ever changes.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from ..config import settings
from ..db import db
from . import app_settings, seo

log = logging.getLogger("fichua")

ENDPOINT = "https://api.indexnow.org/indexnow"  # shared: each engine passes what it gets on to the others
STATE = "_indexnow"  # settings key: {path: lastmod} as last sent; keys starting with "_" are the app's own memory
BATCH = 10_000  # the most addresses one request may carry
LISTS = ("/", "/stays", "/destinations", "/hosts")  # the pages that list places or hosts, with each country's page


def key() -> str:
    # Sessions sign "subject.expiry" with the same secret (auth.py); this message has no dot, so it can't be one.
    return hmac.new(settings.secret_key.encode(), b"indexnow", hashlib.sha256).hexdigest()[:32]


def enabled() -> bool:
    return settings.vercel_env == "production" and bool(settings.public_url)


def changed(before: dict[str, str | None] | None, now: dict[str, str | None]) -> list[str]:
    """The pages to send: all of them the first time, then the new, gone and changed ones, and the lists when a page
    came or went."""
    if before is None:
        return sorted(now)
    came = [p for p in now if p not in before]
    gone = [p for p in before if p not in now]
    edited = [p for p in now if p in before and before[p] != now[p]]
    lists = [p for p in now if p in LISTS or p.startswith("/destinations/")] if came or gone else []
    return sorted(set(came + gone + edited + lists))


def post(urls: list[str], base: str) -> int:
    """One request; IndexNow's answer: 200 received, 202 received while it checks the key file, 403 key not found,
    422 an address not on the site, 429 too many requests; 0 when it couldn't be reached."""
    body = {"host": urlsplit(base).hostname, "key": key(), "keyLocation": f"{base}/{key()}.txt", "urlList": urls}
    req = urllib.request.Request(ENDPOINT, data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            return resp.status
    except urllib.error.HTTPError as exc:
        log.warning("IndexNow refused %d addresses: HTTP %s %s", len(urls), exc.code, exc.read()[:200])
        return exc.code
    except OSError as exc:  # unreachable or too slow (URLError and timeouts are OSErrors)
        log.warning("IndexNow unreachable: %s", exc)
        return 0


def send(urls: list[str], base: str) -> bool:
    return all(post(urls[i:i + BATCH], base) in (200, 202) for i in range(0, len(urls), BATCH))


def sync() -> int:
    """Send what changed since the last time; returns how many addresses went. Nothing is remembered when sending
    fails, so the next sync tries again. Never raises: the change that called it has already been saved."""
    if not enabled():
        return 0
    try:
        with db.connect() as conn:
            now = dict(seo.entries(conn))
            stored = app_settings.get(conn, STATE)
        try:
            before = json.loads(stored) if stored else None
        except ValueError:
            before = None
        urls = [url for path in changed(before, now) for url in seo.addresses(settings.public_url, path)]
        if not urls or not send(urls, settings.public_url):
            return 0
        with db.connect() as conn:
            app_settings.put(conn, STATE, json.dumps(now, sort_keys=True))
        return len(urls)
    except Exception:  # noqa: BLE001: a search engine's news must never undo or hide the change itself
        log.exception("IndexNow sync failed")
        return 0
