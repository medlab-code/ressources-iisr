# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Jalonnement piétonnier Dp1a, Dp1b (poste d'appel d'urgence) et Dp2a, Dp2b (issue de secours).

Arrêté du 24/11/1967, art. 5-5 § A ; IISR-5, art. 78-1, 78-27 et annexe 20 ; IISR-1, art. 5-3 § 2.

Les tracés sont repris des modèles `signaux/direction/dp/` (échelle 1:5) avec les couleurs du dépôt.
Seule la distance est recomposée : nombre en L4 italique, « m » du modèle. Les Dp1 du modèle mesurent
124 mm de haut : le cadre est redessiné à 120 mm, les pictogrammes et le texte gardent leur taille.
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from fontTools.pens.boundsPen import BoundsPen
from fontTools.svgLib.path import parse_path

from .constantes import BLANC, CONTOUR, DOSSIER_SIGNAUX, NOIR, UNITES_PAR_MM_REEL, VERT
from .texte import vectoriser_ligne
from .trace import assembler_svg, chemin_rect_arrondi

REFERENCE = "arrêté du 24/11/1967, art. 5-5 § A ; IISR-5, art. 78-1, 78-27 et annexe 20"
COULEURS_MODELES = {"#ffffff": BLANC, "#fefefe": BLANC, "#35b135": VERT, "#000000": NOIR, "#1b1918": CONTOUR}
# Blanc minimal entre la distance et son voisin, en unités SVG (10 mm réels).
ECART_MINI = 200.0

# Par panneau : dimensions en mm, décalage des tracés du modèle, identifiants à reprendre, identifiants du
# nombre (recomposé) et du « m », place libre pour la distance (abscisses dans le panneau).
# Les bornes laissent 10 mm au pictogramme voisin, à l'inscription « S.O.S. » ou à la pointe de flèche.
TYPES_DP: dict[str, dict] = {
    "Dp1a": {
        "mm": (600.0, 120.0), "decalage": (-14.5, -55.0), "traces": ("correction-text37-1", "path37"),
        "pointe": "path34", "nombre": "path38", "m": "path39", "place": (6384.0, 11260.0),
        "police": "L4-clair", "couleur": NOIR,
    },
    "Dp1b": {
        "mm": (600.0, 120.0), "decalage": (-14.5, -55.0), "traces": ("correction-text27-1", "path36"),
        "pointe": "path35", "nombre": "path37", "m": "path38", "place": (740.0, 5468.0),
        "police": "L4-clair", "couleur": NOIR,
    },
    "Dp2a": {
        "mm": (700.0, 200.0), "decalage": (-23.0, -22.0),
        "traces": ("path24", "path25", "path26", "path27", "path28", "path29", "path32"),
        "nombre": "path31", "m": "path30", "place": (2848.0, 9234.0), "police": "L4-fonce", "couleur": BLANC,
    },
    "Dp2b": {
        "mm": (700.0, 200.0), "decalage": (-37.0, -25.0),
        "traces": ("path24", "path25", "path26", "path27", "path28", "path29", "path33"),
        "nombre": "path31", "m": "path30", "place": (4765.0, 11147.0), "police": "L4-fonce", "couleur": BLANC,
    },
}  # fmt: skip


def _lire_modele(type_iisr: str) -> tuple[tuple[float, float], dict[str, dict[str, str]]]:
    """Translation du groupe et attributs des tracés du modèle, par identifiant."""
    racine = ET.parse(DOSSIER_SIGNAUX / "direction" / "dp" / f"{type_iisr}.svg").getroot()
    groupe = next(e for e in racine.iter() if e.tag.endswith("}g"))
    tx, ty = (float(v) for v in re.fullmatch(r"translate\(([-\d.]+),([-\d.]+)\)", groupe.attrib["transform"]).groups())
    return (tx, ty), {e.attrib["id"]: e.attrib for e in racine.iter() if e.tag.endswith("}path")}


def _boite(d: str) -> tuple[float, float, float, float]:
    plume = BoundsPen(None)
    parse_path(d, plume)
    return plume.bounds


def _trace(attributs: dict[str, str]) -> str:
    """Balise <path> d'un tracé du modèle, aux couleurs du dépôt."""
    morceaux = []
    for nom in ("fill", "stroke", "stroke-width", "stroke-linejoin", "transform", "d"):
        if nom in attributs:
            morceaux.append(f'{nom}="{COULEURS_MODELES.get(attributs[nom].lower(), attributs[nom])}"')
    return f"    <path {' '.join(morceaux)} />"


def generer_dp(type_iisr: str, distance: str | int) -> tuple[str, dict]:
    """Génère un panneau Dp1a, Dp1b, Dp2a ou Dp2b avec sa distance en mètres."""
    regles = TYPES_DP[type_iisr]
    texte = str(distance).strip()
    if not re.fullmatch(r"[1-9][0-9]{0,3}", texte):
        raise ValueError(f"{type_iisr} : distance invalide {distance!r} (mètres, entier de 1 à 9999, sans unité).")

    (tx, ty), traces = _lire_modele(type_iisr)
    dx, dy = regles["decalage"]
    larg_mm, haut_mm = regles["mm"]
    w, h = larg_mm * UNITES_PAR_MM_REEL, haut_mm * UNITES_PAR_MM_REEL

    # Distance : nombre et « m » gardent la hauteur, la ligne de base et le blanc du modèle.
    nx0, ny0, nx1, ny1 = _boite(traces[regles["nombre"]]["d"])
    mx0, _, mx1, _ = _boite(traces[regles["m"]]["d"])
    police = regles["police"]
    cap_u = ny1 - ny0
    d_nombre, (xmin, _, xmax, _), _ = vectoriser_ligne(police, texte, cap_u)
    largeur_nombre = xmax - xmin
    largeur = largeur_nombre + (mx0 - nx1) + (mx1 - mx0)
    gauche, droite = regles["place"]
    if largeur > droite - gauche:
        raise ValueError(f"{type_iisr} : la distance « {texte} m » ne tient pas sur le panneau.")
    centre = (nx0 + mx1) / 2.0 + tx + dx
    x = min(max(centre - largeur / 2.0, gauche), droite - largeur)
    base = ny1 + ty + dy

    balises: list[str] = []
    if "pointe" in regles:
        # Cadre redessiné à la hauteur réglementaire, pointe du modèle ramenée à cette hauteur.
        balises.append(
            f'  <path fill="{BLANC}" stroke="{NOIR}" stroke-width="32" '
            f'd="{chemin_rect_arrondi(16.0, 16.0, w - 32.0, h - 32.0, 387.0)}" />'
        )
        px0, py0, px1, py1 = _boite(traces[regles["pointe"]]["d"])
        ech = h / (py1 - py0)
        decalage_x = w - (px1 + tx) if type_iisr.endswith("a") else -(px0 + tx)
        balises += [
            f'  <g transform="translate({tx + decalage_x:.1f},{-py0 * ech:.1f}) scale(1,{ech:.6f})">',
            _trace(traces[regles["pointe"]]),
            "  </g>",
        ]
    balises.append(f'  <g transform="translate({tx + dx:.1f},{ty + dy:.1f})">')
    balises.extend(_trace(traces[i]) for i in regles["traces"])
    balises.append("  </g>")
    couleur = regles["couleur"]
    balises.append(
        f'  <path fill="{couleur}" stroke="none" transform="translate({x - xmin:.1f},{base:.1f})" d="{d_nombre}" />'
    )
    decalage_m = x + largeur_nombre + (mx0 - nx1) - mx0
    balises.append(f'  <g transform="translate({decalage_m:.1f},{ty + dy:.1f})">')
    balises += [_trace({**traces[regles["m"]], "fill": couleur}), "  </g>"]

    svg = assembler_svg(larg_mm, haut_mm, balises)
    return svg, {
        "type_iisr": type_iisr,
        "reference": REFERENCE,
        "dimensions_reelles_mm": [larg_mm, haut_mm],
        "polices": [police],
    }
