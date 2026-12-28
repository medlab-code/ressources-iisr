# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""États du signal temporaire KR44 montrés par l'arrêté du 4 septembre 2025 (JO du 07/09/2025).

Le KR44 du Cerema (`signaux/temporaire/kr/KR44.svg`) est l'exemple 1 : huit chevrons vers la droite, tous allumés.
Les exemples 2 à 4 reprennent ses dimensions. Unités du Cerema.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import partial

from ideogrammes_complementaires import path_plein
from signaux_complementaires import NOIR, Dessin, cercle

JAUNE = "#ffff00"
LARGEUR, HAUTEUR = 12834, 3246
CHEVRONS, PAS_CHEVRON = 8, 1500
PAS_FEU, RAYON = 300, 175


def chevrons(allumes: tuple[int, ...], a_gauche: bool) -> Dessin:
    """Chevrons `allumes` (numérotés de gauche à droite à partir de 0), de sept feux chacun."""
    x0 = (LARGEUR - (CHEVRONS - 1) * PAS_CHEVRON - 3 * PAS_FEU) / 2
    feux = []
    for i in allumes:
        for rang in range(-3, 4):
            colonne = abs(rang) if a_gauche else 3 - abs(rang)
            feux.append(cercle(x0 + i * PAS_CHEVRON + colonne * PAS_FEU, HAUTEUR / 2 + rang * PAS_FEU, RAYON))
    fond = path_plein(NOIR, f"M 0,0 H {LARGEUR} V {HAUTEUR} H 0 Z")
    return [fond, *(path_plein(JAUNE, d) for d in feux)], LARGEUR / 20.0, HAUTEUR / 20.0


_ARRETE = "arrêté INTS2521311A du 4 septembre 2025"
_NOTE = "Dimensions du KR44 du Cerema. Figure du Journal officiel du 7 septembre 2025, exemple"

CHEVRONS_KR44: dict[str, tuple[str, Callable[[], Dessin], str, str]] = {
    "KR44_gauche": ("temporaire", partial(chevrons, tuple(range(CHEVRONS)), True), _ARRETE, f"{_NOTE} 2 (fixe ou clignotant)."),
    "KR44_defilant_droite": ("temporaire", partial(chevrons, (0, 1, 2, 7), False), _ARRETE, f"{_NOTE} 3 (défilant)."),
    "KR44_defilant_gauche": ("temporaire", partial(chevrons, (1, 2, 6, 7), True), _ARRETE, f"{_NOTE} 4 (défilant)."),
}
