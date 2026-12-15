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


# V3.1 (15 Dec 2026): less unneeded space, and a stay's photos as a gallery that opens full screen.

def test_a_stays_photos_open_as_a_gallery_in_each_language():
    import json
    for key, words in photos.VIEWER.items():
        assert set(words) == set(LANGS) and all(words[lang].strip() for lang in LANGS), key
    guest = TestClient(app)
    stays = guest.get("/stays").text
    stay = re.search(r'href="(/stays/[a-z-]+/[a-z-]+/[a-z0-9-]+)', stays).group(1)
    for lang in LANGS:
        page = guest.get(stay, params={"lang": lang}).text
        assert 'class="photo-strip photo-strip--hero"' in page and 'class="place-head"' in page  # what gallery.js reshapes
        words = page.split('<script type="application/json" id="viewer-text">', 1)[1].split("</script>", 1)[0]
        assert json.loads(words) == {key: w[lang] for key, w in photos.VIEWER.items()}, lang
        assert "/static/js/gallery.js" in page
    script = Path("public/static/js/gallery.js").read_text(encoding="utf-8")
    for selector in (".place-hero", ".photo-strip--hero", ".place-head h1", ".place-card .photo-strip", "#viewer-text", "viewer-text"):
        assert selector in script, selector


def test_an_empty_search_with_nothing_wider_to_offer_ends_without_try(monkeypatch):
    from fichua.services import about, catalog, enquiries
    monkeypatch.setattr(catalog, "live_hotels", lambda conn: [])
    monkeypatch.setattr(enquiries, "fichua_link", lambda conn, text: None)
    guest = TestClient(app)
    page = guest.get("/stays", params={"lang": "en"}).text
    assert about.CHECKED_ONLY["en"] in page and "smaller. Try:" not in page
    fr = guest.get("/stays", params={"lang": "fr"}).text
    assert about.CHECKED_ONLY["fr"] in fr and "Essayez" not in fr


def test_a_countrys_introduction_sits_beside_its_facts():
    guest = TestClient(app)
    rwanda = guest.get("/destinations/rwanda").text
    top = rwanda.split('class="country-page__top has-intro"', 1)[1]
    assert top.index('id="intro-title"') < top.index('id="facts-title"') < top.index('id="stays-title"')
    assert "has-intro" not in guest.get("/destinations/benin").text  # no introduction yet: the facts keep the full width


def test_our_story_is_the_founders_bolder_statement_in_four_languages():
    """15 Dec 2026: the motto heads the story, then the founder's draft made bolder; the older lines are gone, and the
    story offers a talk with the host, never a booking outside Fichua."""
    from html import unescape

    from fichua import i18n
    from fichua.services import about
    guest = TestClient(app)
    for lang in LANGS:
        with_words = lambda text: i18n.TABLES[lang].get(text, text) if lang != "en" else text  # noqa: E731
        home = unescape(guest.get("/", params={"lang": lang}).text)
        story = home.split('id="our-story"', 1)[1].split("</section>", 1)[0]
        assert f'id="story-title">{with_words("Our currency is trust.")}</h2>' in story, lang
        lines = [about.STORY_LEDE[lang]] + [line[lang] for line in about.STORY]
        assert all(line in story for line in lines), lang
        assert story.index(lines[-1]) < story.index(with_words("Fichua is Swahili for “to reveal, to uncover”."))
        page = unescape(guest.get("/about", params={"lang": lang}).text)
        section = page.split('id="story"', 1)[1].split("</section>", 1)[0]
        assert f'id="about-story">{with_words("Our story")}</h2>' in section and all(line in section for line in lines)
        assert with_words("Our currency is trust.") not in section  # the page's eyebrow above already says it
        for old in ("Good should travel.", "Trust in the good.", "trust one another", "bring them more bookings"):
            assert with_words(old) not in home + page, (lang, old)
    words = " ".join(line["en"] for line in about.STORY).lower()
    assert "talk to your host directly" in words and "book with" not in words and "book directly" not in words
    for text in [about.STORY_LEDE["fr"]] + [line["fr"] for line in about.STORY]:
        assert not re.search(r" [?:!;]", text), text  # French: a thin no-break space before ? : ! ;
