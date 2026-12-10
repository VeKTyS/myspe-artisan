"""Textes bilingues (français / anglais) des écrans propres à Zabawa Roast.

Le logiciel de base (Artisan) est écrit en anglais et traduit par les fichiers
Qt de ``translations/`` : il suit déjà la langue choisie dans Aide > Langue.
Les panneaux ajoutés pour MySpresso, eux, ont été écrits directement en
français. Ce module leur donne une version anglaise : chaque texte est écrit
dans les deux langues à l'endroit où il est affiché, avec ``t(fr, en)``.

Règle : le français s'affiche quand la langue de l'application est le
français ; dans toutes les autres langues, c'est l'anglais (un torréfacteur
non francophone lit plus facilement l'anglais que le français).

La langue est fixée une fois au démarrage (``set_locale``, appelée par
``initialize_locale``) : changer de langue redémarre l'application, comme
pour le reste d'Artisan. Sans appel, on reste en français, ce qui garde le
comportement d'avant (et celui des tests).
"""

from __future__ import annotations

import re
from typing import Final

_locale: str = 'fr'

#: Langues proposées dans les Réglages MySpresso (code Artisan, libellé).
LANGUAGES: Final[tuple[tuple[str, str], ...]] = (
    ('fr', 'Français'),
    ('en', 'English'),
)


def set_locale(locale: str | None) -> None:
    """Retient la langue de l'application (code Artisan : 'fr', 'en', 'de'…)."""
    global _locale  # pylint: disable=global-statement
    _locale = (locale or 'fr').strip() or 'fr'


def current_locale() -> str:
    return _locale


def is_french() -> bool:
    return _locale.lower().startswith('fr')


def t(fr: str, en: str) -> str:
    """Le texte dans la langue de l'application."""
    return fr if is_french() else en


# Messages produits en français par du code qui doit garder le français
# (ils partent aussi vers ZABAWA.plus) : on ne les traduit qu'à l'affichage.
_DISPLAY_PATTERNS: Final[tuple[tuple[re.Pattern[str], str], ...]] = (
    (re.compile(r'^lecture BT invalide \(sonde déconnectée \?\)$'),
     'invalid BT reading (probe disconnected?)'),
    (re.compile(r'^BT stagnante depuis (\d+) s \(décrochage \?\)$'),
     r'BT flat for \1 s (stall?)'),
    (re.compile(r'^RoR négatif — chute de température anormale$'),
     'negative RoR, abnormal temperature drop'),
    (re.compile(r'^ET au-dessus du plafond \((.+)\)$'),
     r'ET above the ceiling (\1)'),
    (re.compile(r'^fin de séchage non marquée — phase anormalement longue$'),
     'dry end not marked, phase unusually long'),
    (re.compile(r'^pas de 1er crack — torréfaction anormalement longue$'),
     'no first crack yet, roast unusually long'),
    (re.compile(r"^BT s'écarte fortement du profil de référence$"),
     'BT is far off the reference profile'),
)


def display(text: str) -> str:
    """Traduit à l'affichage un message connu, rédigé en français ailleurs."""
    if is_french() or not text:
        return text
    for pattern, english in _DISPLAY_PATTERNS:
        if pattern.match(text):
            return pattern.sub(english, text)
    return text
