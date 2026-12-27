# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Gammes de hauteurs de caractères et dimensions normalisées des panneaux."""

from __future__ import annotations

from collections.abc import Callable
import math

from .constantes import SERIE_HC_MM, STYLES_FOND, UNITES_PAR_MM_REEL

# Dimensions des panneaux D, E et EB en mm : hauteur -> (longueur mini, longueur maxi) (IISR-1, art. 5-3 § 2, p. 11).
LONGUEURS_NORMALISEES = (800, 1000, 1300, 1600, 1900, 2200, 2500, 3000, 3500)
HAUTEURS_NORMALISEES = {
    250: (800, 2200),
    300: (800, 2500),
    400: (800, 3500),
    500: (800, 3500),
    600: (1000, 3500),
    750: (1300, 3500),
    900: (1600, 3500),
    1200: (1900, 3500),
}
# Longueurs mini d'un panneau à pointe de flèche : les cases « ο » du tableau sont réservées aux rectangles.
LONGUEURS_MINI_A_POINTE = {250: 800, 300: 800, 400: 800, 500: 1000, 600: 1300, 750: 1600, 900: 1900, 1200: 2200}


def _indice_gamme(mm: float) -> int:
    for i, val in enumerate(SERIE_HC_MM):
        if val >= mm - 1e-6:
            return i
    return len(SERIE_HC_MM) - 1


def gamme_superieure(hc_mm: float) -> float:
    """Retourne la gamme réglementaire immédiatement supérieure (IISR-1, art. 11 § C)."""
    idx = _indice_gamme(hc_mm)
    return SERIE_HC_MM[min(idx + 1, len(SERIE_HC_MM) - 1)]


def gamme_inferieure(hc_mm: float) -> float:
    """Retourne la gamme réglementaire immédiatement inférieure (IISR-1, art. 11 § C)."""
    idx = _indice_gamme(hc_mm)
    return SERIE_HC_MM[max(idx - 1, 0)]


def hc_pour_fond(hb_mm: float, fond: str) -> float:
    """Calcule la hauteur de composition Hc depuis Hb (IISR-5, art. 83, p. 49)."""
    if bool(STYLES_FOND[fond]["est_fonce"]):
        return gamme_superieure(hb_mm)
    return hb_mm


def normaliser_panneaux(
    hauteurs_mm: list[float], largeur_pour: Callable[[list[float]], float], a_pointe: bool = False
) -> tuple[float, list[float]]:
    """Longueur commune et hauteurs normalisées de panneaux superposés (IISR-1, art. 5-3 § 2).

    `largeur_pour(hauteurs)` donne la longueur minimale en mm du contenu pour ces hauteurs. Hors tableau
    (hauteur au-delà de 1200 mm, longueur au-delà de 3500 mm), les dimensions vont de 100 en 100 mm.
    """

    def hauteur_au_moins(haut: float) -> float:
        for hauteur in HAUTEURS_NORMALISEES:
            if hauteur >= haut - 0.01:
                return float(hauteur)
        return math.ceil((haut - 0.01) / 100.0) * 100.0

    def bornes(hauteur: float) -> tuple[float, float]:
        ligne = min(hauteur, max(HAUTEURS_NORMALISEES))
        mini, maxi = HAUTEURS_NORMALISEES[ligne]
        return (LONGUEURS_MINI_A_POINTE[ligne] if a_pointe else mini), maxi

    hauteurs = [hauteur_au_moins(h) for h in hauteurs_mm]
    while True:
        besoin = max(largeur_pour(hauteurs), *(bornes(h)[0] for h in hauteurs))
        longueur = next(
            (float(v) for v in LONGUEURS_NORMALISEES if v >= besoin - 0.01),
            math.ceil((besoin - 0.01) / 100.0) * 100.0,
        )
        # Lignes 250 et 300 : longueur maxi dépassée, le panneau passe à la hauteur suivante.
        trop_bas = [i for i, h in enumerate(hauteurs) if min(longueur, max(LONGUEURS_NORMALISEES)) > bornes(h)[1]]
        if not trop_bas:
            return longueur, hauteurs
        for i in trop_bas:
            hauteurs[i] = hauteur_au_moins(hauteurs[i] + 1.0)


def dimensions_panneaux(panneaux: list[tuple[float, float]]) -> list[list[float]]:
    """Métadonnée `dimensions_panneaux_mm` à partir des (longueur, hauteur) en unités SVG."""
    return [[round(w / UNITES_PAR_MM_REEL, 1), round(h / UNITES_PAR_MM_REEL, 1)] for w, h in panneaux]
