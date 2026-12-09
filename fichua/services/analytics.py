"""Google Analytics 4 on fichua.co (9 Dec 2026): only with the visitor's consent, and only on public pages.

Off until GA_MEASUREMENT_ID holds a "G-…" ID (local runs never set it unless asked: scripts/dev.py --ga=G-…). Then the
public pages carry the ID, a consent banner and "Cookie settings" in the footer, and app.js loads Google's tag only
after "Accept", with Google's advertising features off and each page address cut to its path and campaign tags:
booking links carry private keys (/bookings/FCH-…?t=…). Booking, payment, partner and admin pages never load it, and
the privacy policy names Google Analytics only while it is on.
"""
from __future__ import annotations

import re

from ..config import settings

_ID = re.compile(r"G-[A-Z0-9]{4,16}")
# The pages that may count visits: public ones, whose addresses carry nothing private.
PAGES = ("/", "/where", "/stays", "/compare", "/destinations", "/hosts", "/help", "/taxes", "/terms", "/privacy",
         "/partners/terms")
SECTIONS = ("/stays/", "/destinations/", "/hosts/", "/hotels/")


def measurement_id() -> str:
    """The property's ID, or "" when it is missing or not a GA4 ID."""
    value = (settings.ga_measurement_id or "").strip().upper()
    return value if _ID.fullmatch(value) else ""


def configured() -> bool:
    return bool(measurement_id())


def counts(path: str) -> bool:
    return path in PAGES or path.startswith(SECTIONS)


def for_request(request) -> str:
    """The ID for this page, or "" where Google Analytics must not run."""
    return measurement_id() if counts(request.url.path) else ""
