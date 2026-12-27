# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Symbole de sortie numérotée SE2b (sortie à droite) ou SE2c (sortie à gauche).

Géométrie en multiples de Hb, relevée sur `SE2b_ex1.svg`, `SE2b_ex2.svg`, `SE2c.svg` et `D31D.svg`.
"""

from __future__ import annotations

import re

from .constantes import BLANC, CONTOUR, UNITES_PAR_MM_REEL
from .texte import vectoriser_ligne
from .trace import chemin_rect_arrondi

# Pictogramme : tracés `path18` et `path20` de `SE2b_ex1.svg`, dans les unités du fichier (Hb = 3235).
PICTOGRAMME = (
    "m 7943,13583 h -805 l 10,-3235 h 327 l 239,1606 c -25,-205 452,-790 888,-1014 l -522,-467 c -51,-46 -20,-127 61,-127 h 1764 c 91,5 142,99 106,170 l -838,1393 c -41,76 -124,55 -145,-13 l -195,-615 c -631,394 -1005,1614 -890,2302 z",
    "m 6516,10350 h 335 l -6,3234 h -831 z",
)
PICTO_X, PICTO_Y = 6014.0, 10348.0
PICTO_LARGEUR, PICTO_HAUTEUR = 4009.0, 3236.0

HAUTEUR_OVALE = 2.0
LARGEUR_MINI, LARGEUR_MINI_LETTRE = 4.5, 6.0
BORD = 0.167  # largeur de la bordure noire
MARGE = 0.66  # marge mini à gauche et à droite du contenu
ECART_MINI, ECART_MAXI = 0.15, 0.434  # entre pictogramme et numéro
ECART_LETTRE = 0.78
HAUTEUR_LETTRE = 0.78  # hauteur visible d'un « b »
NUMERO_RE = re.compile(r"([0-9]{1,3})\s*([a-z])?")


def mesurer_sortie(numero: str, hb_mm: float) -> dict:
    """Mesure le symbole de sortie (« 19 », « 40b » ou « 40 b ») pour une hauteur de base Hb."""
    m = NUMERO_RE.fullmatch(numero.strip())
    if not m:
        raise ValueError(
            f"Numéro de sortie invalide : {numero!r} (1 à 3 chiffres et une lettre minuscule facultative)."
        )
    hb = hb_mm * UNITES_PAR_MM_REEL
    d_num, (xmin, _, xmax, _), _ = vectoriser_ligne("L1", m.group(1), hb)
    picto = PICTO_LARGEUR / PICTO_HAUTEUR * hb
    largeur_num = xmax - xmin
    lettre = None
    suite = 0.0
    if m.group(2):
        # Hauteur de capitale choisie pour que la hampe d'un « b » mesure 0,78 Hb.
        _, (_, bas, _, haut), _ = vectoriser_ligne("L4-clair", "b", 1000.0)
        d_let, (lmin, _, lmax, _), _ = vectoriser_ligne("L4-clair", m.group(2), HAUTEUR_LETTRE * hb * 1000.0 / (haut - bas))
        lettre = (d_let, lmin, lmax - lmin)
        suite = ECART_LETTRE * hb + lmax - lmin

    mini = (LARGEUR_MINI_LETTRE if lettre else LARGEUR_MINI) * hb
    fixe = picto + largeur_num + suite
    # Avec une lettre, l'écart reste entier et l'ovale s'allonge (`SE2b_ex2.svg`).
    ecart_mini = ECART_MAXI if lettre else ECART_MINI
    largeur = max(mini, fixe + (ecart_mini + 2.0 * MARGE) * hb)
    ecart = min(max(largeur - fixe - 2.0 * MARGE * hb, ecart_mini * hb), ECART_MAXI * hb)
    return {
        "hb": hb,
        "w": largeur,
        "h": HAUTEUR_OVALE * hb,
        "picto": picto,
        "ecart": ecart,
        "numero": (d_num, xmin, largeur_num),
        "lettre": lettre,
        "contenu": fixe + ecart,
        "polices": {"L1", "L4-clair"} if lettre else {"L1"},
    }


def dessiner_sortie(mesure: dict, x: float, y: float, gauche: bool = False) -> list[str]:
    """Dessine le symbole mesuré, coin haut-gauche en (x, y) ; `gauche` : pictogramme en miroir (SE2c)."""
    hb, w, h = mesure["hb"], mesure["w"], mesure["h"]
    bord = BORD * hb
    balises = [
        f'  <path fill="{CONTOUR}" stroke="none" d="{chemin_rect_arrondi(x, y, w, h, h / 2.0)}" />',
        f'  <path fill="{BLANC}" stroke="none" '
        f'd="{chemin_rect_arrondi(x + bord, y + bord, w - 2 * bord, h - 2 * bord, h / 2.0 - bord)}" />',
    ]
    x_cur = x + (w - mesure["contenu"]) / 2.0
    base = y + (h + hb) / 2.0
    ech = hb / PICTO_HAUTEUR
    x_picto = x_cur + mesure["picto"] if gauche else x_cur
    transformation = (
        f"translate({x_picto:.1f},{base - hb:.1f}) scale({-ech if gauche else ech:.6f},{ech:.6f}) "
        f"translate({-PICTO_X:g},{-PICTO_Y:g})"
    )
    balises.extend(f'  <path fill="{CONTOUR}" stroke="none" transform="{transformation}" d="{d}" />' for d in PICTOGRAMME)
    x_cur += mesure["picto"] + mesure["ecart"]
    textes = [(mesure["numero"], x_cur)]
    if mesure["lettre"]:
        textes.append((mesure["lettre"], x_cur + mesure["numero"][2] + ECART_LETTRE * hb))
    for (d, xmin, _), tx in textes:
        balises.append(f'  <path fill="{CONTOUR}" stroke="none" transform="translate({tx - xmin:.1f},{base:.1f})" d="{d}" />')
    return balises
