# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Panneaux de confirmation D63c (prochaine sortie) et D63d (prochaine bifurcation).

Arrêté du 24/11/1967, art. 5-3 § H ; IISR-5, art. 83-8 et annexe 15 (p. 101).

Le D63c reprend le registre de tête du D41a et le D63d celui du D41c, sans dénomination ni aire. La distance
est un nombre de kilomètres sans unité, en caractères droits, à la hauteur Hc de la tête. Il n'y a pas de
cartouche posé. La sortie à gauche (`cote="gauche"`, D63c) utilise le symbole SE2c.
"""

from __future__ import annotations

import re

from .constantes import ORDRE_COULEURS, STYLES_FOND, UNITES_PAR_MM_REEL
from .d31 import controler_cartouches
from .d41 import dessiner_tete_d41, mesurer_tete_d41
from .d44 import assembler
from .d60 import RegistreD60, controler_registres, dessiner_registre, mesurer_registre
from .dimensions import hc_pour_fond
from .texte import vectoriser_ligne

TYPES_D63: dict[str, dict] = {
    "D63c": {"tete": "blanc", "numero": True, "fonds": ("bleu", "vert", "blanc"), "hb": 250.0},
    "D63d": {"tete": "bleu", "numero": False, "fonds": ("bleu",), "hb": 250.0},
}
REFERENCE = "arrêté du 24/11/1967, art. 5-3 § H ; IISR-5, art. 83-8, annexe 15 (p. 101)"
NOMBRE_RE = re.compile(r"[0-9]+(?:[.,][0-9]+)?")


def _mesurer_nombre(type_iisr: str, distance: str, fond: str, hc_mm: float) -> dict:
    """Nombre de kilomètres sans unité (« 25 », « 2,5 »), en caractères droits."""
    if not NOMBRE_RE.fullmatch(distance.strip()):
        raise ValueError(f"{type_iisr} : distance invalide {distance!r} (nombre de km sans unité : « 25 », « 2,5 »).")
    police = str(STYLES_FOND[fond]["police_droite"])
    h_cap_u = hc_mm * UNITES_PAR_MM_REEL
    d, (xmin, _, xmax, _), _ = vectoriser_ligne(police, distance.strip().replace(".", ","), h_cap_u)
    return {"d": d, "xmin": xmin, "w": xmax - xmin, "h": h_cap_u, "hc_mm": hc_mm, "polices": {police}}


def generer_d63(
    type_iisr: str,
    registres: list[RegistreD60],
    distance: str | None,
    hb_mm: float | None = None,
    sortie: str | None = None,
    encarts: list[str] | None = None,
    cote: str = "droite",
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau D63c (`sortie` : numéro obligatoire) ou D63d (`encarts` : E42 obligatoire)."""
    regles = TYPES_D63[type_iisr]
    encarts = encarts or []
    if cote not in ("droite", "gauche"):
        raise ValueError(f"{type_iisr} : côté inconnu {cote!r} (droite ou gauche).")
    if distance is None:
        raise ValueError(f"{type_iisr} : la distance est obligatoire ({REFERENCE}).")
    if regles["numero"]:
        if sortie is None:
            raise ValueError(f"{type_iisr} : le numéro de sortie est obligatoire ({REFERENCE}).")
        if encarts:
            raise ValueError(f"{type_iisr} : pas d'encart sur ce panneau ({REFERENCE}).")
    else:
        if sortie is not None:
            raise ValueError(f"{type_iisr} : ce panneau ne porte pas de numéro de sortie ({REFERENCE}).")
        controler_cartouches(type_iisr, encarts, ("E41", "E42"), "encart", REFERENCE)
        if not any(e.strip().upper().startswith(("A", "N", "T")) for e in encarts):
            raise ValueError(f"{type_iisr} : un encart E42 est obligatoire ({REFERENCE}).")
    controler_registres(type_iisr, registres, regles["fonds"], distances=False)

    hb_mm = regles["hb"] if hb_mm is None else hb_mm
    fond = regles["tete"]
    hc_tete_mm = hc_pour_fond(hb_mm, fond)
    hcs = sorted({hc_tete_mm, *(hc_pour_fond(hb_mm, r.fond) for r in registres)})
    hc_u = hcs[-1] * UNITES_PAR_MM_REEL
    ep = 0.10 * hc_u
    polices: set[str] = set()

    tete = mesurer_tete_d41(type_iisr, fond, hb_mm, None, sortie, encarts, ep, polices)
    nombre = _mesurer_nombre(type_iisr, distance, fond, hc_tete_mm)
    polices.update(nombre["polices"])
    tete["distance"] = nombre
    tete["w_min"] += nombre["w"] + tete["hc_u"]  # au moins 1,0 Hc entre les éléments et le nombre
    tete["dessiner"] = lambda i, y, w, e, r: dessiner_tete_d41(i, hb_mm, y, w, e, r, cote == "gauche")

    infos = [tete]
    for reg in sorted(registres, key=lambda r: ORDRE_COULEURS[r.fond]):
        info = mesurer_registre(reg, hb_mm, ep, polices)
        info["dessiner"] = dessiner_registre
        infos.append(info)
    svg, meta = assembler(type_iisr, hb_mm, hcs[-1], infos, polices, ajuste)
    meta["hc_mm"] = hcs
    return svg, meta
