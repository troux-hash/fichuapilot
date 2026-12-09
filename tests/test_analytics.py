"""Google Analytics 4 (9 Dec 2026): off until GA_MEASUREMENT_ID is set. Then only public pages carry the ID, the
consent banner and "Cookie settings" (never booking, payment, partner or admin pages), and the privacy policy names
Google Analytics. app.js loads Google's tag only after "Accept" (checked in the browser, launch config "fichua-ga")."""
from __future__ import annotations

import dataclasses

import pytest
from fastapi.testclient import TestClient

from fichua.config import ROOT_DIR
from fichua.db import db
from fichua.main import app
from fichua.services import analytics, catalog

ID = "G-TEST12345"
META = f'<meta name="fichua-analytics" content="{ID}">'


def _set(monkeypatch, value: str) -> None:
    monkeypatch.setattr(analytics, "settings", dataclasses.replace(analytics.settings, ga_measurement_id=value))


@pytest.fixture
def ga_on(monkeypatch):
    _set(monkeypatch, ID)


def test_off_until_an_id_is_set():
    guest = TestClient(app)
    home = guest.get("/").text
    assert "fichua-analytics" not in home and 'id="consent"' not in home and "Cookie settings" not in home
    privacy = guest.get("/privacy").text
    assert "Google Analytics" not in privacy and "Last updated 8 December 2026" in privacy


def test_only_a_ga4_id_switches_it_on(monkeypatch):
    for value, expected in (("G-TEST12345", ID), (" g-test12345 ", ID), ("UA-12345-1", ""), ("G-<script>", ""),
                            ("G-1", ""), ("", "")):
        _set(monkeypatch, value)
        assert analytics.measurement_id() == expected, value


def test_only_public_pages_carry_it(ga_on):
    guest = TestClient(app)
    with db.connect() as conn:
        hotel = catalog.live_hotels(conn)[0]
    for path in ("/", "/stays", hotel["path"], "/destinations", "/destinations/rwanda", "/where", "/help", "/taxes",
                 "/terms", "/privacy", "/partners/terms"):
        page = guest.get(path, follow_redirects=False)
        assert page.status_code == 200, path
        assert META in page.text and 'id="consent"' in page.text and "data-consent-open" in page.text, path
    # Booking links carry a private key; payment, booking help, partner and admin pages never count visits.
    for path in ("/bookings/FCH-NOPE00?t=secret", "/manage", "/partners", "/admin/login"):
        page = guest.get(path, follow_redirects=False)
        assert page.status_code in (200, 404), path
        assert "fichua-analytics" not in page.text and 'id="consent"' not in page.text, path
    assert not analytics.counts("/pay/FCH-NOPE00") and not analytics.counts("/my-bookings")
    assert not analytics.counts("/book") and not analytics.counts("/partners/home")


def test_the_banner_asks_in_four_languages_and_both_answers_weigh_the_same(ga_on):
    guest = TestClient(app)
    banner = guest.get("/").text.split('id="consent"', 1)[1].split("</section>", 1)[0]
    assert "hidden" in banner.split(">", 1)[0]  # app.js shows it only until the visitor chooses
    assert "May we use analytics cookies?" in banner and 'href="/privacy#analytics"' in banner
    assert banner.count('class="btn btn-secondary"') == 2
    assert 'data-consent="no">Decline<' in banner and 'data-consent="yes">Accept<' in banner
    words = {"fr": ("Pouvons-nous utiliser des cookies de mesure d’audience", "Refuser", "Paramètres des cookies"),
             "zh": ("我们可以使用分析 Cookie 吗？", "拒绝", "Cookie 设置"),
             "pt": ("Podemos usar cookies de análise?", "Recusar", "Configurações de cookies")}
    for lang, expected in words.items():
        page = TestClient(app).get("/", params={"lang": lang}).text
        for text in expected:
            assert text in page, (lang, text)


def test_the_privacy_policy_names_it_while_it_is_on(ga_on):
    privacy = TestClient(app).get("/privacy").text
    assert 'id="analytics"' in privacy and "Google (Google Analytics)" in privacy
    assert "Google's advertising features are off" in privacy and "Analytics cookies rely only on your consent" in privacy
    assert "Last updated 9 December 2026" in privacy


def test_pages_without_analytics_pass_on_only_the_site_address():
    """A booking page's address carries its key: the next page (and Google Analytics there) gets only the site's."""
    guest = TestClient(app)
    for path in ("/bookings/FCH-NOPE00?t=secret", "/manage", "/partners", "/admin/login"):
        assert guest.get(path, follow_redirects=False).headers.get("referrer-policy") == "strict-origin", path
    for path in ("/", "/stays", "/privacy"):
        assert "referrer-policy" not in guest.get(path).headers, path


def test_the_trimmed_address_is_set_before_googles_tag_starts():
    """Google's tag for the real property starts as it loads and ignores a later "config": the trimmed address must be
    "set" before "js", and no second page view is sent by hand."""
    js = (ROOT_DIR / "public" / "static" / "js" / "app.js").read_text(encoding="utf-8")
    assert js.index('gtag("set", fields)') < js.index('gtag("js", new Date())') < js.index('gtag("config", id, fields)')
    assert "page_view" not in js
