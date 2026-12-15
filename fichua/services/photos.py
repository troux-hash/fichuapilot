"""The founder's photographs (V3, 14 Dec 2026): the pictures that lead the editorial pages.

The founder supplied six photographs on 14 Dec 2026 to replace the look of a template with the feel of the places Fichua
is for. They show kinds of places (a lake shore, a thatched pavilion, a small hotel among palms, a dhow, a mangrove
walk, a lake at evening), so they are never captioned or described as a particular place, town or country: Fichua
does not present a picture as a place it may not be (design/DESIGN_PRINCIPLES.md, Photography). Where they were taken
and who took them is the founder's to confirm before a credit is shown [TODO: confirm].

Each is saved in public/static/img/photos at the widths below as WebP, plus one 1280 px JPEG for browsers without WebP
(made with Pillow outside the app: resized, EXIF dropped). templates/components/photos.html builds the <picture>.
The alternative text is in four languages, read with i18n.pick like kinds.py.
"""
from __future__ import annotations

from .. import i18n

FULL = (640, 960, 1280, 1920)

PHOTOS: dict[str, dict] = {
    "lake-shore": {
        "widths": FULL, "width": 1920, "height": 1278,
        "alt": {
            "en": "A calm lake shore with a sandy beach, tall trees and a small wooded island in the distance",
            "fr": "Une rive de lac paisible, avec une plage de sable, de grands arbres et un petit îlot boisé au loin",
            "zh": "宁静的湖岸，沙滩与高大的树木，远处是一座林木葱郁的小岛",
            "pt": "A margem tranquila de um lago, com uma praia de areia, árvores altas e uma pequena ilha arborizada "
                  "ao longe",
        },
    },
    "lake-evening": {
        "widths": FULL, "width": 1920, "height": 1280,
        "alt": {
            "en": "Evening on a still lake, with a wooded island and a boat under heavy clouds",
            "fr": "Le soir sur un lac immobile, avec un îlot boisé et un bateau sous de lourds nuages",
            "zh": "傍晚平静的湖面，林木葱郁的小岛与一艘船，头顶云层厚重",
            "pt": "Fim de tarde num lago parado, com uma ilha arborizada e um barco sob nuvens carregadas",
        },
    },
    "pavilion": {
        "widths": FULL, "width": 1920, "height": 1280,
        "alt": {
            "en": "A thatched pavilion beside a swimming pool, seen through leaves",
            "fr": "Un pavillon au toit de chaume au bord d’une piscine, vu à travers les feuillages",
            "zh": "透过枝叶望见的泳池边茅草顶凉亭",
            "pt": "Um pavilhão com telhado de colmo junto a uma piscina, visto por entre as folhas",
        },
    },
    "palm-garden": {
        "widths": FULL, "width": 1920, "height": 1281,
        "alt": {
            "en": "A small hotel with thatched roofs, a stone path and tall palm trees",
            "fr": "Un petit hôtel aux toits de chaume, une allée de pierre et de grands palmiers",
            "zh": "一家茅草屋顶的小酒店，石板小径与高大的棕榈树",
            "pt": "Um pequeno hotel com telhados de colmo, um caminho de pedra e palmeiras altas",
        },
    },
    "dhow": {
        "widths": FULL, "width": 1920, "height": 1280,
        "alt": {
            "en": "A man wades out to a wooden sailing boat in shallow turquoise water",
            "fr": "Un homme rejoint à pied un bateau à voile en bois, dans une eau turquoise peu profonde",
            "zh": "一名男子蹚过清浅的碧绿海水，走向一艘木帆船",
            "pt": "Um homem caminha pela água turquesa e rasa até um barco à vela de madeira",
        },
    },
    "mangrove-walk": {
        # Leafy and detailed: the 1920 px file was too heavy for what it adds, so this one stops at 1280.
        "widths": (640, 960, 1280), "width": 1920, "height": 1281,
        "alt": {
            "en": "A wooden walkway through a mangrove forest",
            "fr": "Une passerelle en bois à travers une mangrove",
            "zh": "穿过红树林的木栈道",
            "pt": "Uma passarela de madeira através de um mangue",
        },
    },
}


def alt(name: str) -> str:
    """What a photograph shows, in the current language."""
    return i18n.pick(PHOTOS[name]["alt"])


# A stay's photos as a gallery (V3.1, 15 Dec 2026): static/js/gallery.js lays them out and opens them full screen. Its few
# words, in each language; base.html hands them to the script as JSON ({n} photos, photo {i} of {n}).
VIEWER: dict[str, dict[str, str]] = {
    "all": {"en": "See all {n} photos", "fr": "Voir les {n} photos", "zh": "查看全部 {n} 张照片", "pt": "Ver as {n} fotos"},
    "open": {"en": "Open photo {i} of {n}", "fr": "Ouvrir la photo {i} sur {n}", "zh": "打开第 {i} 张照片（共 {n} 张）",
             "pt": "Abrir a foto {i} de {n}"},
    "count": {"en": "{i} / {n}", "fr": "{i} / {n}", "zh": "{i} / {n}", "pt": "{i} / {n}"},
    "close": {"en": "Close", "fr": "Fermer", "zh": "关闭", "pt": "Fechar"},
    "prev": {"en": "Previous photo", "fr": "Photo précédente", "zh": "上一张照片", "pt": "Foto anterior"},
    "next": {"en": "Next photo", "fr": "Photo suivante", "zh": "下一张照片", "pt": "Próxima foto"},
    "photos": {"en": "Photos", "fr": "Photos", "zh": "照片", "pt": "Fotos"},
}


def viewer_text() -> dict[str, str]:
    return {key: i18n.pick(words) for key, words in VIEWER.items()}
