"""Send every page of the live sitemap to IndexNow at once (13 Dec 2026). The live site sends what changes by itself
(fichua/services/indexnow.py); this is for the first time, or after a long outage.

    .venv\\Scripts\\python scripts\\indexnow.py           # send https://fichua.co's sitemap
    .venv\\Scripts\\python scripts\\indexnow.py --check   # only check that the site serves the key

It reads the sitemap over the web and never opens a database. The key comes from SECRET_KEY in .env, so it stops
unless the live site serves that same key at /<key>.txt.
"""
from __future__ import annotations

import os
import sys
import tempfile
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# .env holds the LIVE database's address; this script needs none, so make sure nothing could open it.
os.environ["DATABASE_URL"] = f"sqlite:///{Path(tempfile.gettempdir(), 'fichua-indexnow-unused.db').as_posix()}"

from fichua.services import indexnow  # noqa: E402

SITE = "https://fichua.co"
LOC = "{http://www.sitemaps.org/schemas/sitemap/0.9}loc"
ANSWERS = {200: "received", 202: "received; IndexNow is still checking the key file", 403: "key not found or wrong",
           422: "an address isn't on the site", 429: "too many requests, try later", 0: "IndexNow couldn't be reached"}


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Fichua IndexNow script"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode()


def main() -> int:
    key_file = f"{SITE}/{indexnow.key()}.txt"
    try:
        served = fetch(key_file).strip()
    except urllib.error.URLError as exc:
        served = f"nothing ({exc})"
    if served != indexnow.key():
        print(f"The site serves {served!r} at its key file, not this key: deploy first, and check that SECRET_KEY in "
              ".env is the live site's.")
        return 1
    urls = [e.text for e in ET.fromstring(fetch(f"{SITE}/sitemap.xml")).iter(LOC) if e.text]
    print(f"Key file served: {key_file}\nSitemap: {len(urls)} addresses")
    if "--check" in sys.argv:
        return 0
    statuses = [indexnow.post(urls[i:i + indexnow.BATCH], SITE) for i in range(0, len(urls), indexnow.BATCH)]
    for status in statuses:
        print(f"IndexNow answered {status}: {ANSWERS.get(status, 'unexpected')}")
    return 0 if all(s in (200, 202) for s in statuses) else 1


if __name__ == "__main__":
    sys.exit(main())
