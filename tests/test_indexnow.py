"""IndexNow (13 Dec 2026): the live site tells Bing and the other engines which public pages are new, changed or gone,
right after the team or a host changes something and once a day (fichua/services/indexnow.py)."""
import dataclasses
import io
import json
import re
import urllib.error
import xml.etree.ElementTree as ET

import pytest
from fastapi.testclient import TestClient

from fichua.db import db
from fichua.main import app
from fichua.services import catalog, indexnow, seo

SITE = "https://fichua.co"


class FakeIndexNow:
    """Stands in for api.indexnow.org: keeps what was sent and answers with `status`."""

    def __init__(self):
        self.sent: list[dict] = []
        self.status = 200

    def __call__(self, req, timeout=None):
        assert req.full_url == indexnow.ENDPOINT and req.get_method() == "POST" and timeout
        assert req.get_header("Content-type") == "application/json; charset=utf-8"
        self.sent.append(json.loads(req.data))
        if self.status >= 400:
            raise urllib.error.HTTPError(req.full_url, self.status, "refused", {}, io.BytesIO(b""))
        return Reply(self.status)

    def urls(self) -> list[str]:
        return [url for body in self.sent for url in body["urlList"]]


class Reply:
    def __init__(self, status: int):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def forget():
    with db.connect() as conn:
        conn.run("DELETE FROM settings WHERE key = :k", {"k": indexnow.STATE})


@pytest.fixture
def live(monkeypatch):
    """The live site's settings, nothing sent yet, and a stand-in for IndexNow."""
    monkeypatch.setattr(indexnow, "settings",
                        dataclasses.replace(indexnow.settings, vercel_env="production", public_url=SITE))
    fake = FakeIndexNow()
    monkeypatch.setattr(indexnow.urllib.request, "urlopen", fake)
    forget()
    yield fake
    forget()


def sitemap_addresses() -> list[str]:
    root = ET.fromstring(TestClient(app).get("/sitemap.xml").text)
    return [e.text.replace("http://testserver", SITE)
            for e in root.iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]


def a_listed_place() -> dict:
    with db.connect() as conn:
        return conn.one(f"SELECT id, name, city, country FROM hotels h WHERE {catalog.LISTED} ORDER BY id")


def test_the_site_serves_its_key_where_indexnow_looks():
    key = indexnow.key()
    assert re.fullmatch(r"[0-9a-f]{32}", key)  # IndexNow takes 8 to 128 of a-z, A-Z, 0-9 and "-"
    r = TestClient(app).get(f"/{key}.txt")
    assert r.status_code == 200 and r.text == key and r.headers["content-type"].startswith("text/plain")
    assert TestClient(app).get(f"/{key[::-1]}.txt").status_code == 404
    assert TestClient(app).get("/robots.txt").text.startswith("User-agent")


def test_only_the_live_site_sends(monkeypatch):
    calls = []
    monkeypatch.setattr(indexnow.urllib.request, "urlopen", lambda *a, **k: calls.append(a))
    assert not indexnow.enabled() and indexnow.sync() == 0  # tests and local runs
    for env, url in (("preview", SITE), ("production", "")):  # Vercel's previews; no public address
        monkeypatch.setattr(indexnow, "settings", dataclasses.replace(indexnow.settings, vercel_env=env, public_url=url))
        assert not indexnow.enabled() and indexnow.sync() == 0
    assert calls == []


def test_only_what_changed_is_sent_and_the_lists_follow_places_that_come_or_go():
    before = {"/": None, "/stays": None, "/help": None, "/destinations/rwanda": None, "/stays/a": "1", "/stays/b": "1"}
    assert indexnow.changed(None, before) == sorted(before)  # the first time: every page
    assert indexnow.changed(before, dict(before)) == []
    assert indexnow.changed(before, {**before, "/stays/a": "2"}) == ["/stays/a"]  # edited: its page alone
    assert indexnow.changed(before, {**before, "/stays/c": "1"}) == ["/", "/destinations/rwanda", "/stays", "/stays/c"]
    gone = {path: v for path, v in before.items() if path != "/stays/b"}
    assert indexnow.changed(before, gone) == ["/", "/destinations/rwanda", "/stays", "/stays/b"]


def test_the_first_sync_sends_the_whole_sitemap_then_only_changes(live):
    everything = sitemap_addresses()
    assert indexnow.sync() == len(everything) and sorted(live.urls()) == sorted(everything)
    body = live.sent[0]
    assert body["host"] == "fichua.co" and body["key"] == indexnow.key()
    assert body["keyLocation"] == f"{SITE}/{indexnow.key()}.txt"
    assert indexnow.sync() == 0 and len(live.sent) == 1  # nothing changed since

    place = a_listed_place()
    with db.connect() as conn:  # a host edits the place: its four language addresses go, nothing else
        conn.run("UPDATE hotels SET updated_at = :t WHERE id = :id", {"t": "2026-12-13 12:34:56.789", "id": place["id"]})
    assert indexnow.sync() == 4
    assert live.sent[-1]["urlList"] == seo.addresses(SITE, catalog.hotel_path(place))


def test_a_place_the_team_hides_or_shows_is_sent_at_once(live, admin):
    indexnow.sync()
    live.sent.clear()
    place = a_listed_place()
    page = SITE + catalog.hotel_path(place)
    toggle = f"/admin/hotels/{place['id']}/toggle"
    for state in ("hidden", "shown"):
        assert admin.post(toggle, follow_redirects=False).status_code == 303, state
        urls = live.urls()
        assert {page, f"{page}?lang=fr", f"{SITE}/", f"{SITE}/stays?lang=zh"} <= set(urls), state
        assert f"{SITE}/help" not in urls, state
        live.sent.clear()
    assert (page in sitemap_addresses()) and live.sent == []  # shown again; reading pages sends nothing


def test_a_refused_or_failed_send_is_tried_again(live, admin, monkeypatch):
    live.status = 403  # e.g. the key file isn't up yet
    assert indexnow.sync() == 0
    live.status = 200
    assert indexnow.sync() == len(sitemap_addresses())  # nothing was remembered, so everything goes again
    forget()

    def broken(conn):
        raise RuntimeError("database away")

    monkeypatch.setattr(indexnow.seo, "entries", broken)
    assert indexnow.sync() == 0  # logged, never raised
    r = admin.post("/admin/hotels/NO-SUCH-PLACE/toggle", follow_redirects=False)
    assert r.status_code == 303  # the team's change goes through whatever IndexNow does


def test_the_daily_cron_sends_what_was_missed(live):
    r = TestClient(app).get("/api/cron/payouts")
    assert r.status_code == 200 and r.json()["indexnow_sent"] == len(sitemap_addresses())
    assert TestClient(app).get("/api/cron/payouts").json()["indexnow_sent"] == 0
