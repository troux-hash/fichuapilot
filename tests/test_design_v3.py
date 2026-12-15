"""V3, editorial (14 Dec 2026): the founder's photographs lead the pages, described in four languages and never named as
a place; the new layer of styles takes its colours, fonts and corners from tokens.css only."""
import re
from pathlib import Path

from fastapi.testclient import TestClient

from fichua.main import app
from fichua.services import photos

PHOTOS = Path("public/static/img/photos")
LANGS = ("en", "fr", "zh", "pt")


def test_every_photograph_has_its_files_and_words():
    for name, p in photos.PHOTOS.items():
        for w in p["widths"]:
            assert (PHOTOS / f"{name}-{w}.webp").is_file(), (name, w)
        assert (PHOTOS / f"{name}-1280.jpg").is_file(), name  # for browsers without WebP
        assert set(p["alt"]) == set(LANGS) and all(p["alt"][lang].strip() for lang in LANGS), name


def test_the_pages_open_with_the_photographs_in_each_language():
    guest = TestClient(app)
    for lang in LANGS:
        for path, name in (("/", "lake-shore"), ("/about", "pavilion"), ("/how-it-works", "mangrove-walk"),
                           ("/partners", "palm-garden")):
            if path == "/partners" and lang != "en":
                continue  # the owners' page is written in English only, so its photograph is described in English
            page = guest.get(path, params={"lang": lang}).text
            picture = page.split(f"/static/img/photos/{name}-", 1)[1].split("</picture>", 1)[0]
            assert f'alt="{photos.PHOTOS[name]["alt"][lang]}"' in picture.replace("&#39;", "'"), (path, lang)
            assert 'fetchpriority="high"' in picture, path  # the first photo on the page loads at once
    home = guest.get("/").text
    for name in ("lake-evening", "pavilion", "dhow"):  # further down: they wait until they are near
        assert 'loading="lazy"' in home.split(f"/static/img/photos/{name}-", 1)[1].split("</picture>", 1)[0], name
    # No caption names a place: the photographs show kinds of places (design/DESIGN_PRINCIPLES.md, Photography).
    for word in ("Kivu", "Lamu", "Mombasa", "Zanzibar", "Kenya"):
        assert word not in home, word


def test_the_editorial_layer_uses_tokens_only():
    css = Path("public/static/css/editorial.css").read_text(encoding="utf-8")
    assert not re.search(r"#[0-9A-Fa-f]{3,8}\b|rgba?\(|hsla?\(", css)  # colours live in tokens.css
    assert not re.search(r"font-family:\s*[\"']", css)  # so do fonts
    assert not re.search(r"border-radius:\s*\d", css.replace("border-radius: 0;", ""))  # and corners
