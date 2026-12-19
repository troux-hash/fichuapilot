"""The site-wide copy rewrite of 27 Nov 2026 (docs/VOICE.md): one word for one thing, labels that match the
WhatsApp messages, and French that counts like French."""
from fastapi.testclient import TestClient

from fichua import i18n
from fichua.main import app
from fichua.services import whatsapp_templates

guest = TestClient(app)
guest.cookies.set("lang", "en")
visiteur = TestClient(app)
visiteur.cookies.set("lang", "fr")


def test_the_menu_says_what_the_whatsapp_message_says():
    # The cancellation message is a Meta-approved template that sends travellers to "Manage booking".
    message = whatsapp_templates.TEMPLATES["fichua_booking_cancelled"]
    assert "Manage booking" in message["en"] and "Gérer ma réservation" in message["fr"]
    home = guest.get("/").text
    # Since 5 Dec 2026 the home search asks about the type of stay in a question; "Kind of place" is gone for good.
    assert ">Manage booking<" in home and "Kind of place" not in home and "What kind of stay are you looking for?" in home
    home_fr = visiteur.get("/").text
    assert ">Gérer ma réservation<" in home_fr and "Quel type de séjour cherchez-vous" in home_fr


def test_search_engines_read_what_travellers_type():
    home = guest.get("/").text
    # The brand first, then what it is (14 Dec 2026): what people type when they look for Fichua itself.
    assert "<title>Fichua – Independent boutique hotels &amp; lodges in Africa</title>" in home
    assert 'name="description" content="Safe, secure and transparent booking for small, independent hotels' in home


def test_french_counts_zero_as_singular():
    i18n.use("fr")
    try:
        assert [i18n.tn(n, "1 place", "{n} places") for n in (0, 1, 2)] == ["0 lieu", "1 lieu", "2 lieux"]
        assert i18n.tn(0, "1 night", "{n} nights") == "0 nuit"
        assert i18n.tn(0, "1 more place is full on these dates.", "{n} more places are full on these dates.").startswith("0")
    finally:
        i18n.use("en")
    assert [i18n.tn(n, "1 place", "{n} places") for n in (0, 1, 2)] == ["0 places", "1 place", "2 places"]


def test_the_beta_notice_is_one_label_and_one_fact():
    """"Beta, we're currently beta testing" since 19 Dec 2026 (the founder's words), in place of "Test mode"."""
    home = guest.get("/").text
    assert "<strong>Beta</strong><span>We’re currently beta testing.</span>" in home and "Test mode" not in home
