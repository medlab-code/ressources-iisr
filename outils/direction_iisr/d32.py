# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Panneaux de signalisation avancée d'aire D32a (route) et D32b (autoroute).

Arrêté du 24/11/1967, art. 5-3 § B ; IISR-5, art. 83-2 et 84-2, annexe 9 (p. 96).

Un seul registre : le texte de l'aire en italique à gauche, la flèche oblique à droite. Ces panneaux
n'ont ni cartouche ni distance. Il n'y a pas de modèle officiel pour la sortie à gauche (`cote="gauche"`) :
la disposition est le miroir de celle de droite.
"""

from __future__ import annotations

from .constantes import STYLES_FOND, UNITES_PAR_MM_REEL
from .d31 import chemin_fleche_d31, registre_italique
from .d60 import RegistreD60, dessiner_registre, mesurer_registre
from .dimensions import dimensions_panneaux, hc_pour_fond, normaliser_panneaux
from .trace import assembler_svg

TYPES_D32: dict[str, dict] = {"D32a": {"fond": "blanc", "hb": 100.0}, "D32b": {"fond": "bleu", "hb": 250.0}}
REFERENCE = "arrêté du 24/11/1967, art. 5-3 § B ; IISR-5, art. 83-2 et 84-2, annexe 9 (p. 96)"


def registre_aire(type_iisr: str, fond: str, texte: str, reference: str) -> RegistreD60:
    """Registre d'aire en italique, dont le texte doit commencer par « aire »."""
    reg = registre_italique(type_iisr, fond, texte, reference)
    if reg.mentions[0].lstrip("~").split()[0].casefold() != "aire":
        raise ValueError(f"{type_iisr} : le texte doit commencer par le mot « aire » ({reference}).")
    return reg


def generer_d32(
    type_iisr: str, texte: str, hb_mm: float | None = None, ajuste: bool = False, cote: str = "droite"
) -> tuple[str, dict]:
    """Génère un panneau D32a ou D32b ; `texte` : texte complet (« aire de … »), une ligne par saut de ligne."""
    if cote not in ("droite", "gauche"):
        raise ValueError(f"{type_iisr} : côté inconnu {cote!r} (droite ou gauche).")
    gauche = cote == "gauche"
    regles = TYPES_D32[type_iisr]
    fond = regles["fond"]
    reg = registre_aire(type_iisr, fond, texte, REFERENCE)

    hb_mm = regles["hb"] if hb_mm is None else hb_mm
    hc_u = hc_pour_fond(hb_mm, fond) * UNITES_PAR_MM_REEL
    ep = 0.10 * hc_u
    r_ext = 0.20 * hc_u
    polices: set[str] = set()
    info = mesurer_registre(reg, hb_mm, ep, polices)
    # Blanc de 1,0 Hc avant la flèche, puis flèche de 2,5 Hc.
    w_total = info["w_min"] + 3.5 * hc_u
    hauteur_u = 2.0 * ep + hc_u + max(info["h_bloc"], 2.5 * hc_u)
    # Le supplément sur la hauteur du texte seul centre un texte d'une ligne face à la flèche.
    info["ajout"] = hauteur_u - info["h_reg"]
    info["h_reg"] = hauteur_u

    if not ajuste:
        longueur, (hauteur,) = normaliser_panneaux(
            [info["h_reg"] / UNITES_PAR_MM_REEL], lambda _: w_total / UNITES_PAR_MM_REEL
        )
        w_total = longueur * UNITES_PAR_MM_REEL
        info["ajout"] += hauteur * UNITES_PAR_MM_REEL - info["h_reg"]
        info["h_reg"] = hauteur * UNITES_PAR_MM_REEL

    # À gauche, le texte est calé contre le bord droit.
    decalage = w_total - info["w_min"] if gauche else 0.0
    balises = dessiner_registre(info, 0.0, w_total, ep, r_ext, decalage=decalage)
    x_fleche = ep + 0.5 * hc_u if gauche else w_total - ep - 3.0 * hc_u
    d = chemin_fleche_d31(x_fleche, (info["h_reg"] - 2.5 * hc_u) / 2.0, 2.5 * hc_u, gauche)
    balises.append(f'  <path fill="{STYLES_FOND[fond]["texte"]}" stroke="none" d="{d}" />')

    larg_mm = w_total / UNITES_PAR_MM_REEL
    haut_mm = info["h_reg"] / UNITES_PAR_MM_REEL
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": sorted(polices - {""}),
        "hb_mm": hb_mm,
        "hc_mm": [info["hc_mm"]],
        "dimensions_panneaux_mm": dimensions_panneaux([(w_total, info["h_reg"])]),
    }
    return assembler_svg(larg_mm, haut_mm, balises), meta
