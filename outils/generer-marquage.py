#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Génère les motifs réglementaires de marquage au sol (IISR 7e partie) en SVG vectoriel pur.

Les flèches (`B.1`, `B.2`, `B.3`), le triangle « CÉDEZ-LE-PASSAGE » (`D.7`), les lignes
transversales, le passage pour piétons, les hachures (`C.3`), les triangles de ralentisseur
(`D.8`) et le marquage axial sur route étroite (`D.9`) sont construits analytiquement à partir
des cotes officielles de l'IISR 7e partie (`reglementation/iisr/iisr-7-marques-chaussees-2025-04-04.pdf`).

Le losange (`D.10`) et la vitesse sur voie réservée (`E.4`) suivent les planches de l'arrêté du 6 novembre 2026
(`reglementation/arrete-1967/arrete-modificatif-2026-11-06.pdf`).

Les inscriptions au sol (`STOP`, `BUS`, `30`, `50`, `70`, …) sont composées avec les polices
libres `Typoroute88-7R.ttf` (hors agglomération, 4,00 m) et `Typoroute88-7U.ttf`
(agglomération, 1,50 m) — dont l'anamorphose verticale est déjà intégrée dans les TTF — puis
entièrement vectorisées en balises `<path>` (zéro `<text>`).

Les figurines (`D.1`, `E.1`, `E.2`) reprennent les silhouettes vectorielles des panneaux `B52`,
`B54` et `B30` de `signaux/`, allongées dans le sens de la marche comme sur les planches.

Convention SVG du catalogue :
- `version="1.1"`, `1 unité SVG = 1 cm` (échelle réelle documentée).
- Sens de circulation orienté vers le haut (`-y`).
- Formes blanches (`#ffffff`), blanches et rouges (`#e30016`) pour la voie de détresse, ou jaunes (`#ffec00`) pour l'arrêt gênant, les livraisons et les arrêts d'autobus, sur fond transparent.

Dépendances :
- Python 3 (bibliothèque standard uniquement pour les motifs géométriques).
- `fontTools` (`/usr/bin/python3`) et optionnellement `hb-shape` (`libharfbuzz-bin`) pour
  les inscriptions vectorisées et la commande `lot`.

Exemples :
    /usr/bin/python3 outils/generer-marquage.py lot
    /usr/bin/python3 outils/generer-marquage.py fleche --type B1-droite -o B1.svg
    /usr/bin/python3 outils/generer-marquage.py fleche --type B2-droit --autoroute -o B2_A.svg
    /usr/bin/python3 outils/generer-marquage.py inscription --texte STOP --police 7R --hauteur-m 4 -o STOP_7R.svg
    /usr/bin/python3 outils/generer-marquage.py fleche --type B2-droite --aspect thermocolle -o apercu_B2.svg
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import shutil
import subprocess
import sys
import unicodedata
import xml.etree.ElementTree as ET

RACINE = Path(__file__).resolve().parent.parent
POLICE_7R = RACINE / "polices" / "typoroute" / "ttf" / "Typoroute88-7R.ttf"
POLICE_L1 = RACINE / "polices" / "typoroute" / "ttf" / "Typoroute2002-L1_100.ttf"
POLICE_7U = RACINE / "polices" / "typoroute" / "ttf" / "Typoroute88-7U.ttf"

BLANC_PUR = "#ffffff"
JAUNE = "#ffec00"
ROUGE = "#e30016"
SOURCE_IISR7 = "reglementation/iisr/iisr-7-marques-chaussees-2025-04-04.pdf"
ARRETE_2026 = "arrêté INTS2627334A du 6 novembre 2026"


def _fmt(val: float) -> str:
    txt = f"{val:.2f}".rstrip("0").rstrip(".")
    return "0" if txt in {"", "-0"} else txt


def _pts_path(points: list[tuple[float, float]]) -> str:
    cmd = [f"M {_fmt(points[0][0])},{_fmt(points[0][1])}"]
    for x, y in points[1:]:
        cmd.append(f"L {_fmt(x)},{_fmt(y)}")
    cmd.append("Z")
    return " ".join(cmd)


def _echantillonner_arc_b1(
    x_base: float,
    rayon_cm: float,
    yc_cm: float,
    y_depart: float,
    y_fin: float,
    nb_segments: int = 32,
) -> list[tuple[float, float]]:
    xc = x_base + math.sqrt(rayon_cm**2 - yc_cm**2)
    pts: list[tuple[float, float]] = []
    for i in range(nb_segments + 1):
        y = y_depart + (y_fin - y_depart) * (i / nb_segments)
        x = xc - math.sqrt(rayon_cm**2 - (y - yc_cm) ** 2)
        pts.append((x, y))
    return pts


def _transformer_svg_y_haut(points: list[tuple[float, float]], hauteur: float) -> list[tuple[float, float]]:
    """Convertit des coordonnées `(x, y_montant)` en coordonnées SVG `(x, hauteur - y_montant)`."""
    return [(x, hauteur - y) for x, y in points]


def _normaliser_boite(
    polygones: list[list[tuple[float, float]]],
    marge: float = 0.0,
) -> tuple[list[list[tuple[float, float]]], float, float]:
    xs = [x for poly in polygones for x, _ in poly]
    ys = [y for poly in polygones for _, y in poly]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    dx = marge - min_x
    dy = marge - min_y
    out = [[(x + dx, y + dy) for x, y in poly] for poly in polygones]
    return out, (max_x - min_x) + 2 * marge, (max_y - min_y) + 2 * marge


def _emballer_svg(
    contenu_svg: str,
    largeur_cm: float,
    hauteur_cm: float,
    titre: str,
    description: str,
    aspect: str = "brut",
) -> str:
    w_str = _fmt(largeur_cm)
    h_str = _fmt(hauteur_cm)
    defs_bloc = ""
    corps = contenu_svg
    fond_bloc = ""

    if aspect in {"peinture", "thermocolle"}:
        # Aperçu léger sur enrobé procédural SVG (utile pour comparaison visuelle rapide).
        marge = max(25.0, min(largeur_cm, hauteur_cm) * 0.14)
        total_w = largeur_cm + 2 * marge
        total_h = hauteur_cm + 2 * marge
        w_str = _fmt(total_w)
        h_str = _fmt(total_h)
        if aspect == "peinture":
            defs_bloc = (
                "  <defs>\n"
                '    <filter id="enrobe" x="0%" y="0%" width="100%" height="100%">\n'
                '      <feTurbulence type="fractalNoise" baseFrequency="0.55" numOctaves="3" seed="7" result="bruit"/>\n'
                '      <feColorMatrix type="matrix" in="bruit" values="0.24 0 0 0 0.16  0.24 0 0 0 0.16  0.23 0 0 0 0.17  0 0 0 1 0"/>\n'
                "    </filter>\n"
                '    <filter id="aspect-peinture" x="-5%" y="-5%" width="110%" height="110%">\n'
                '      <feTurbulence type="fractalNoise" baseFrequency="0.65" numOctaves="3" seed="11" result="grain"/>\n'
                '      <feColorMatrix type="matrix" in="grain" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0.55 0 0 0 0.62" result="masqueGrain"/>\n'
                '      <feComposite in="SourceGraphic" in2="masqueGrain" operator="in" result="peint"/>\n'
                '      <feGaussianBlur in="peint" stdDeviation="0.45"/>\n'
                "    </filter>\n"
                "  </defs>\n"
            )
            fond_bloc = f'  <rect width="{w_str}" height="{h_str}" fill="#3a3c3f" filter="url(#enrobe)"/>\n'
            corps = (
                f'  <g transform="translate({_fmt(marge)},{_fmt(marge)})" opacity="0.9" '
                f'filter="url(#aspect-peinture)">\n{contenu_svg}\n  </g>'
            )
        else:
            defs_bloc = (
                "  <defs>\n"
                '    <filter id="enrobe" x="0%" y="0%" width="100%" height="100%">\n'
                '      <feTurbulence type="fractalNoise" baseFrequency="0.55" numOctaves="3" seed="7" result="bruit"/>\n'
                '      <feColorMatrix type="matrix" in="bruit" values="0.24 0 0 0 0.16  0.24 0 0 0 0.16  0.23 0 0 0 0.17  0 0 0 1 0"/>\n'
                "    </filter>\n"
                '    <filter id="aspect-thermo" x="-5%" y="-5%" width="115%" height="115%">\n'
                '      <feDropShadow dx="1.8" dy="1.8" stdDeviation="0.8" flood-color="#0d0e10" flood-opacity="0.72"/>\n'
                '      <feTurbulence type="fractalNoise" baseFrequency="1.4" numOctaves="2" seed="3" result="billes"/>\n'
                '      <feColorMatrix type="matrix" in="billes" values="0 0 0 0 0.94  0 0 0 0 0.94  0 0 0 0 0.92  0.10 0 0 0 0.88" result="teinte"/>\n'
                '      <feComposite in="teinte" in2="SourceAlpha" operator="in" result="surface"/>\n'
                '      <feMerge><feMergeNode in="SourceGraphic"/><feMergeNode in="surface"/></feMerge>\n'
                "    </filter>\n"
                "  </defs>\n"
            )
            fond_bloc = f'  <rect width="{w_str}" height="{h_str}" fill="#3a3c3f" filter="url(#enrobe)"/>\n'
            corps = (
                f'  <g transform="translate({_fmt(marge)},{_fmt(marge)})" '
                f'filter="url(#aspect-thermo)">\n{contenu_svg}\n  </g>'
            )

    titre_esc = titre.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    desc_esc = description.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" version="1.1" '
        f'width="{w_str}cm" height="{h_str}cm" viewBox="0 0 {w_str} {h_str}">\n'
        f"  <title>{titre_esc}</title>\n"
        f"  <desc>{desc_esc}</desc>\n"
        f"{defs_bloc}"
        f"{fond_bloc}"
        f"{corps}\n"
        "</svg>\n"
    )


def construire_fleche_b1(miroir_gauche: bool = False, echelle: float = 1.0) -> tuple[str, float, float]:
    """Flèche de rabattement B.1 (IISR 7e partie, art. 115-3 § B, annexe B.1 p. 61)."""
    arc_ext = _echantillonner_arc_b1(-36.0, 1838.0, 72.0, 0.0, 412.0, nb_segments=32)
    arc_int = _echantillonner_arc_b1(-11.0, 2100.0, 115.5, 0.0, 392.0, nb_segments=32)
    # Sommets de pointe ajustés sur la planche officielle p. 61 (base 0,25 m, hauteur 6,00 m,
    # coins cotés y=3,50 et y=4,50 m).
    poly = (
        arc_ext
        + [(-20.0, 450.0), (50.5, 600.0), (27.0, 350.0)]
        + list(reversed(arc_int))
    )
    if miroir_gauche:
        poly = [(-x, y) for x, y in poly]
    poly = [(x * echelle, y * echelle) for x, y in poly]
    poly_svg = _transformer_svg_y_haut(poly, 600.0 * echelle)
    polys, w, h = _normaliser_boite([poly_svg])
    corps = f'  <path d="{_pts_path(polys[0])}" fill="{BLANC_PUR}"/>'
    return corps, w, h


def construire_fleche_b2_droit(echelle: float = 1.0) -> tuple[str, float, float]:
    """Flèche directionnelle directe B.2 (IISR 7e partie, annexe B.2 p. 62)."""
    poly = [
        (27.5, 0.0),
        (42.5, 0.0),
        (42.5, 200.0),
        (70.0, 200.0),
        (35.0, 400.0),
        (0.0, 200.0),
        (27.5, 200.0),
    ]
    poly = [(x * echelle, y * echelle) for x, y in poly]
    poly_svg = _transformer_svg_y_haut(poly, 400.0 * echelle)
    polys, w, h = _normaliser_boite([poly_svg])
    return f'  <path d="{_pts_path(polys[0])}" fill="{BLANC_PUR}"/>', w, h


def construire_fleche_b2_tourne(gauche: bool = False, echelle: float = 1.0) -> tuple[str, float, float]:
    """Flèche directionnelle tourne-à-droite / gauche B.2 (IISR 7e partie, annexe B.2 p. 62)."""
    poly = [
        (0.0, 0.0),
        (15.0, 0.0),
        (15.0, 225.0),
        (65.0, 275.0),
        (65.0, 200.0),
        (100.0, 300.0),
        (65.0, 400.0),
        (65.0, 325.0),
        (0.0, 260.0),
    ]
    if gauche:
        poly = [(100.0 - x, y) for x, y in poly]
    poly = [(x * echelle, y * echelle) for x, y in poly]
    poly_svg = _transformer_svg_y_haut(poly, 400.0 * echelle)
    polys, w, h = _normaliser_boite([poly_svg])
    return f'  <path d="{_pts_path(polys[0])}" fill="{BLANC_PUR}"/>', w, h


def construire_fleche_b3(gauche: bool = False, echelle: float = 1.0) -> tuple[str, float, float]:
    """Flèche bidirectionnelle direct + droite / gauche B.3 (IISR 7e partie, annexe B.3 p. 63)."""
    poly = [
        (0.0, 0.0),
        (15.0, 0.0),
        (15.0, 75.0),
        (65.0, 125.0),
        (65.0, 50.0),
        (100.0, 150.0),
        (65.0, 250.0),
        (65.0, 175.0),
        (15.0, 125.0),
        (15.0, 200.0),
        (42.5, 200.0),
        (7.5, 400.0),
        (-27.5, 200.0),
        (0.0, 200.0),
    ]
    if gauche:
        poly = [(-x, y) for x, y in poly]
    poly = [(x * echelle, y * echelle) for x, y in poly]
    poly_svg = _transformer_svg_y_haut(poly, 400.0 * echelle)
    polys, w, h = _normaliser_boite([poly_svg])
    return f'  <path d="{_pts_path(polys[0])}" fill="{BLANC_PUR}"/>', w, h


def construire_triangle_d7(largeur_cm: float, hauteur_cm: float, bande_haut_cm: float, bord_lat_cm: float) -> tuple[str, float, float]:
    """Triangle de présignalisation « CÉDEZ-LE-PASSAGE » (IISR 7e partie, annexe D.7 p. 79)."""
    ext = [(0.0, 0.0), (largeur_cm, 0.0), (largeur_cm / 2.0, hauteur_cm)]
    x_out_top = (largeur_cm / 2.0) * (bande_haut_cm / hauteur_cm)
    y_tip_in = hauteur_cm * (1.0 - 2.0 * bord_lat_cm / largeur_cm)
    int_tri = [
        (x_out_top + bord_lat_cm, bande_haut_cm),
        (largeur_cm - x_out_top - bord_lat_cm, bande_haut_cm),
        (largeur_cm / 2.0, y_tip_in),
    ]
    d = _pts_path(ext) + " " + _pts_path(int_tri)
    return f'  <path d="{d}" fill="{BLANC_PUR}" fill-rule="evenodd"/>', largeur_cm, hauteur_cm


def construire_ligne_stop(largeur_voie_cm: float = 300.0) -> tuple[str, float, float]:
    """Ligne continue STOP largeur 50 cm (IISR 7e partie, art. 117-4 § A, p. 41)."""
    return f'  <rect x="0" y="0" width="{_fmt(largeur_voie_cm)}" height="50" fill="{BLANC_PUR}"/>', largeur_voie_cm, 50.0


def construire_ligne_cedez_le_passage(nb_traits: int = 3, trait: float = 50.0) -> tuple[str, float, float]:
    """Ligne discontinue T'2 (50/50 cm, largeur 50 cm), réduite de moitié pour les cycles (art. 117-4 § B et 118-1 § C)."""
    w = nb_traits * 2.0 * trait  # dernier vide compris : le module se répète bout à bout
    rects = [_rect(i * 2.0 * trait, 0, trait, trait) for i in range(nb_traits)]
    return "\n".join(rects), w, trait


def construire_ligne_effet_feu(nb_traits: int = 3) -> tuple[str, float, float]:
    """Ligne d'effet T'2 (50/50 cm, largeur 15 cm) (IISR 7e partie, art. 117-4 § C/F, pp. 42-43)."""
    w = nb_traits * 100.0  # dernier vide compris : le module se répète bout à bout
    rects = [f'  <rect x="{_fmt(i * 100.0)}" y="0" width="50" height="15" fill="{BLANC_PUR}"/>' for i in range(nb_traits)]
    return "\n".join(rects), w, 15.0


# Modulations réglementaires (trait_cm, intervalle_cm) — IISR 7e partie, § B, tableau p. 6.
MODULATIONS_LIGNES_CM: dict[str, tuple[float, float]] = {
    "T1": (300.0, 1000.0),
    "T'1": (150.0, 500.0),
    "T2": (300.0, 350.0),
    "T'2": (50.0, 50.0),
    "T3": (300.0, 133.0),
    "T'3": (2000.0, 600.0),
    "T4": (3900.0, 1300.0),
}


def construire_ligne_longitudinale(
    modulation: str,
    mult_u: float = 2.0,
    u_cm: float = 6.0,
    nb_periodes: int = 1,
    longueur_continue_cm: float = 1300.0,
) -> tuple[str, float, float]:
    """Module répétable de ligne longitudinale continue ou discontinue (1 unité SVG = 1 cm)."""
    largeur = mult_u * u_cm
    if modulation == "continue":
        corps = f'  <rect x="0" y="0" width="{_fmt(largeur)}" height="{_fmt(longueur_continue_cm)}" fill="{BLANC_PUR}"/>'
        return corps, largeur, longueur_continue_cm
    trait, vide = MODULATIONS_LIGNES_CM[modulation]
    periode = trait + vide
    rects = [
        f'  <rect x="0" y="{_fmt(i * periode)}" width="{_fmt(largeur)}" height="{_fmt(trait)}" fill="{BLANC_PUR}"/>'
        for i in range(nb_periodes)
    ]
    return "\n".join(rects), largeur, nb_periodes * periode


def construire_ligne_mixte(
    modulation_discontinue: str = "T1",
    mult_u: float = 2.0,
    u_cm: float = 6.0,
    espacement_u: float = 2.0,
    nb_periodes: int = 1,
    discontinue_a_gauche: bool = False,
) -> tuple[str, float, float]:
    """Ligne mixte : ligne continue + ligne discontinue (T1 ou T3), espacement 2u (art. 113-2)."""
    largeur_trait = mult_u * u_cm
    espace = espacement_u * u_cm
    largeur_tot = 2.0 * largeur_trait + espace
    trait, vide = MODULATIONS_LIGNES_CM[modulation_discontinue]
    periode = trait + vide
    hauteur_tot = nb_periodes * periode
    x_cont = largeur_trait + espace if discontinue_a_gauche else 0.0
    x_disc = 0.0 if discontinue_a_gauche else largeur_trait + espace
    elements = [
        f'  <rect x="{_fmt(x_cont)}" y="0" width="{_fmt(largeur_trait)}" height="{_fmt(hauteur_tot)}" fill="{BLANC_PUR}"/>'
    ]
    for i in range(nb_periodes):
        elements.append(
            f'  <rect x="{_fmt(x_disc)}" y="{_fmt(i * periode)}" width="{_fmt(largeur_trait)}" height="{_fmt(trait)}" fill="{BLANC_PUR}"/>'
        )
    return "\n".join(elements), largeur_tot, hauteur_tot


def construire_passage_pietons(nb_bandes: int = 6, longueur_cm: float = 400.0, interdistance_cm: float = 50.0) -> tuple[str, float, float]:
    """Passage pour piétons rase campagne (IISR 7e partie, art. 118, p. 44)."""
    w = nb_bandes * 50.0 + (nb_bandes - 1) * interdistance_cm
    rects = [
        f'  <rect x="{_fmt(i * (50.0 + interdistance_cm))}" y="0" width="50" height="{_fmt(longueur_cm)}" fill="{BLANC_PUR}"/>'
        for i in range(nb_bandes)
    ]
    return "\n".join(rects), w, longueur_cm


def _couper_polygone_y(
    poly: list[tuple[float, float]],
    y_min: float,
    y_max: float,
) -> list[tuple[float, float]]:
    """Découpe un polygone convexe contre la bande horizontale [y_min, y_max] (Sutherland-Hodgman)."""
    def _clip_edge(pts: list[tuple[float, float]], limite: float, garder_sup: bool) -> list[tuple[float, float]]:
        if not pts:
            return []
        res: list[tuple[float, float]] = []
        prev = pts[-1]
        for curr in pts:
            in_prev = (prev[1] >= limite) if garder_sup else (prev[1] <= limite)
            in_curr = (curr[1] >= limite) if garder_sup else (curr[1] <= limite)
            if in_curr != in_prev:
                dy = curr[1] - prev[1]
                t = (limite - prev[1]) / dy if dy != 0 else 0.0
                res.append((prev[0] + t * (curr[0] - prev[0]), limite))
            if in_curr:
                res.append(curr)
            prev = curr
        return res

    return _clip_edge(_clip_edge(poly, y_min, True), y_max, False)


def construire_zebra_c3(u_cm: float = 6.0) -> tuple[str, float, float]:
    """Module de hachures (zébra) pente 2:1, bandes de 50 cm espacées de 135 cm (art. 117-2 § A, p. 37).

    Deux périodes complètes : le module se répète bout à bout.
    """
    bord = 3.0 * u_cm
    espace = 2.0 * u_cm
    largeur_tot = 200.0
    x_zone_min = bord + espace
    x_zone_max = largeur_tot - bord - espace
    # Pente 2 (axe de la route / vertical) pour 1 (transversal / horizontal) :
    # pour une bande y = -2x + c, la distance perpendiculaire entre deux droites vaut |Δc| / sqrt(5).
    racine5 = math.sqrt(5.0)
    demi_dc_bande = (50.0 * racine5) / 2.0
    dc_pas = (50.0 + 135.0) * racine5  # bande + vide entre bandes (4,14 m le long de la route)
    hauteur_tot = 2.0 * dc_pas
    elements = [
        f'  <rect x="0" y="0" width="{_fmt(bord)}" height="{_fmt(hauteur_tot)}" fill="{BLANC_PUR}"/>',
        f'  <rect x="{_fmt(largeur_tot - bord)}" y="0" width="{_fmt(bord)}" height="{_fmt(hauteur_tot)}" fill="{BLANC_PUR}"/>',
    ]
    c0 = hauteur_tot / 2.0 + 2.0 * (largeur_tot / 2.0) - dc_pas / 2.0
    for k in (-1, 0, 1, 2):
        c_centre = c0 + k * dc_pas
        c_haut = c_centre - demi_dc_bande
        c_bas = c_centre + demi_dc_bande
        poly = [
            (x_zone_min, -2.0 * x_zone_min + c_haut),
            (x_zone_max, -2.0 * x_zone_max + c_haut),
            (x_zone_max, -2.0 * x_zone_max + c_bas),
            (x_zone_min, -2.0 * x_zone_min + c_bas),
        ]
        poly_clip = _couper_polygone_y(poly, 0.0, hauteur_tot)
        if len(poly_clip) >= 3:
            elements.append(f'  <path d="{_pts_path(poly_clip)}" fill="{BLANC_PUR}"/>')
    return "\n".join(elements), largeur_tot, hauteur_tot


def construire_chevrons_c3(u_cm: float = 6.0) -> tuple[str, float, float]:
    """Module de hachures en chevrons, pointe vers le conducteur (art. 117-2 § A, p. 37, annexe C.3, p. 66).

    Mêmes cotes que `construire_zebra_c3` ; deux périodes complètes, répétables bout à bout.
    """
    bord = 3.0 * u_cm
    largeur_tot = 200.0
    x_min = bord + 2.0 * u_cm
    x_max = largeur_tot - x_min
    x_axe = largeur_tot / 2.0
    bande = 50.0 * math.sqrt(5.0)
    pas = (50.0 + 135.0) * math.sqrt(5.0)
    descente = 2.0 * (x_axe - x_min)
    hauteur_tot = 2.0 * pas
    elements = [
        f'  <rect x="{_fmt(x)}" y="0" width="{_fmt(bord)}" height="{_fmt(hauteur_tot)}" fill="{BLANC_PUR}"/>'
        for x in (0.0, largeur_tot - bord)
    ]
    for k in (0, 1):
        haut = k * pas + (pas - descente - bande) / 2.0
        chevron = [
            (x_min, haut),
            (x_axe, haut + descente),
            (x_max, haut),
            (x_max, haut + bande),
            (x_axe, haut + descente + bande),
            (x_min, haut + bande),
        ]
        elements.append(f'  <path d="{_pts_path(chevron)}" fill="{BLANC_PUR}"/>')
    return "\n".join(elements), largeur_tot, hauteur_tot


def construire_vitesse_50_e3() -> tuple[str, float, float]:
    """« 50 » dans un ovale (IISR 7e partie, art. 118-7 p. 53, annexe E.3 p. 84).

    Cotes de la planche : ovale 90 × 180 cm, chiffres 45 cm × 1 m. L'épaisseur de l'anneau (7 cm sur les
    côtés, 14 cm en haut et en bas) et le tracé des chiffres, non cotés, sont relevés sur l'image.
    """

    def ovale(cx: float, cy: float, rx: float, ry: float, kappa: float) -> str:
        kx, ky = rx * kappa, ry * kappa
        return (
            f"M {_fmt(cx)},{_fmt(cy - ry)} "
            f"C {_fmt(cx + kx)},{_fmt(cy - ry)} {_fmt(cx + rx)},{_fmt(cy - ky)} {_fmt(cx + rx)},{_fmt(cy)} "
            f"C {_fmt(cx + rx)},{_fmt(cy + ky)} {_fmt(cx + kx)},{_fmt(cy + ry)} {_fmt(cx)},{_fmt(cy + ry)} "
            f"C {_fmt(cx - kx)},{_fmt(cy + ry)} {_fmt(cx - rx)},{_fmt(cy + ky)} {_fmt(cx - rx)},{_fmt(cy)} "
            f"C {_fmt(cx - rx)},{_fmt(cy - ky)} {_fmt(cx - kx)},{_fmt(cy - ry)} {_fmt(cx)},{_fmt(cy - ry)} Z"
        )

    anneau = f"{ovale(45, 90, 45, 180 / 2, 0.5523)} {ovale(45, 90, 38, 76, 0.5523)}"
    cinq = (
        "M 23.1,41 H 38.5 V 51.6 H 29 V 81.3 C 35.6,82.6 39.6,93 39.6,109 "
        "C 39.6,128 34.6,140 27.7,140 C 25.2,140 23.2,139 21.4,137.4 V 126.4 "
        "C 23.2,127.8 24.8,128.4 26.6,128.4 C 31.2,128.4 33.9,121 33.9,109 "
        "C 33.9,97 30,91.1 23.1,91.1 Z"
    )
    zero = f"{ovale(57.5, 90, 10.6, 50, 0.6)} {ovale(57.5, 90, 4.25, 39.2, 0.6)}"
    paths = [f'  <path d="{d}" fill="{BLANC_PUR}" fill-rule="evenodd"/>' for d in (anneau, cinq, zero)]
    return "\n".join(paths), 90.0, 180.0


def construire_triangles(nombre: int, base: float, hauteur: float) -> tuple[str, float, float]:
    """Triangles blancs contigus, pointes dans le sens de la marche (art. 118-9, p. 55, et annexe D.8, p. 80)."""
    paths = []
    for i in range(nombre):
        x0 = i * base
        tri = [(x0, hauteur), (x0 + base, hauteur), (x0 + base / 2.0, 0.0)]
        paths.append(f'  <path d="{_pts_path(tri)}" fill="{BLANC_PUR}"/>')
    return "\n".join(paths), nombre * base, hauteur


def construire_mre_d9() -> tuple[str, float, float]:
    """Marquage axial sur route étroite MRE (IISR 7e partie, art. 118-13 p. 56, annexe D.9 p. 81)."""
    # Deux parallélogrammes accolés : largeur 10 cm, côté vertical 25 cm, angle 120°, décalage 8 cm.
    dy_pente = 10.0 / math.sqrt(3.0)
    droit = [
        (10.0, dy_pente),
        (20.0, 0.0),
        (20.0, 25.0),
        (10.0, 25.0 + dy_pente),
    ]
    gauche = [
        (0.0, 8.0 + 2.0 * dy_pente),
        (10.0, 8.0 + dy_pente),
        (10.0, 8.0 + 25.0 + dy_pente),
        (0.0, 8.0 + 25.0 + 2.0 * dy_pente),
    ]
    polys, w, h = _normaliser_boite([gauche, droit])
    paths = [f'  <path d="{_pts_path(p)}" fill="{BLANC_PUR}"/>' for p in polys]
    return "\n".join(paths), w, h


def _shaper_texte(font, chemin_police: Path, ligne: str) -> list[tuple[str, float, float, float]]:
    hb_shape = shutil.which("hb-shape")
    ordre_glyphes = font.getGlyphOrder()
    if hb_shape:
        proc = subprocess.run(
            [
                hb_shape,
                "--no-glyph-names",
                "--output-format=json",
                "--features=kern",
                str(chemin_police),
                ligne,
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        donnees = json.loads(proc.stdout)
        out: list[tuple[str, float, float, float]] = []
        for item in donnees:
            if "ax" not in item:
                raise RuntimeError(f"Sortie hb-shape inattendue (champ 'ax' manquant) : {item}")
            gname = ordre_glyphes[item["g"]] if isinstance(item["g"], int) else str(item["g"])
            if gname == ".notdef":
                raise ValueError(f"Caractère non pris en charge par {chemin_police.name} dans « {ligne} ».")
            out.append((gname, float(item.get("dx", 0.0)), float(item.get("dy", 0.0)), float(item["ax"])))
        return out
    cmap = font.getBestCmap() or {}
    hmtx = font["hmtx"]
    out = []
    for ch in ligne:
        gname = cmap.get(ord(ch), ".notdef")
        if gname == ".notdef":
            raise ValueError(f"Caractère « {ch} » non pris en charge par {chemin_police.name}.")
        ax, _ = hmtx[gname]
        out.append((gname, 0.0, 0.0, float(ax)))
    return out


def _normaliser_sans_accents(texte: str) -> str:
    """Typoroute88 7R/7U ne couvre que A-Z, 0-9 et espace : retire les diacritiques."""
    decomp = unicodedata.normalize("NFKD", texte)
    sans_accents = "".join(c for c in decomp if not unicodedata.combining(c))
    return sans_accents.upper().strip()


def construire_losange_d10() -> tuple[str, float, float]:
    """Losange des voies réservées à certaines catégories de véhicules (IISR 7e partie, art. 118-7, annexe D.10).

    Cotes de la planche : 4,00 m dans le sens de la marche, 1,00 m de large, trait de 15 cm mesuré
    perpendiculairement aux côtés.
    """
    larg, long, trait = 50.0, 200.0, 15.0  # demi-diagonales et épaisseur
    cote = math.hypot(larg, long)
    contours = []
    for a, b in ((larg, long), (larg - trait * cote / long, long - trait * cote / larg)):
        contours.append(_pts_path([(larg, long - b), (larg + a, long), (larg, long + b), (larg - a, long)]))
    return f'  <path d="{" ".join(contours)}" fill="{BLANC_PUR}" fill-rule="evenodd"/>', 2.0 * larg, 2.0 * long


def construire_vitesse_70_e4() -> tuple[str, float, float]:
    """« 70 » dans une ellipse, sur une voie réservée (IISR 7e partie, art. 118-7, annexe E.4).

    Cotes de la planche : ellipse 2,50 × 7,20 m, nombre 1,25 × 4,00 m, zéro de 0,50 m de large. L'épaisseur de
    l'anneau (17 cm sur les côtés, 48 cm en haut et en bas) et le trait des chiffres, non cotés, sont relevés
    sur l'image.
    """

    def ellipse(rx: float, ry: float) -> str:
        return (
            f"M {_fmt(125 - rx)},360 A {_fmt(rx)},{_fmt(ry)} 0 1 1 {_fmt(125 + rx)},360 "
            f"A {_fmt(rx)},{_fmt(ry)} 0 1 1 {_fmt(125 - rx)},360 Z"
        )

    def oblong(x0: float, y0: float, x1: float, y1: float, ry: float) -> str:
        rx = (x1 - x0) / 2.0
        arc = f"A {_fmt(rx)},{_fmt(ry)} 0 0 1"
        return (
            f"M {_fmt(x0)},{_fmt(y0 + ry)} {arc} {_fmt(x1)},{_fmt(y0 + ry)} V {_fmt(y1 - ry)} "
            f"{arc} {_fmt(x0)},{_fmt(y1 - ry)} Z"
        )

    anneau = f"{ellipse(125, 360)} {ellipse(108, 312)}"
    sept = _pts_path([(62.5, 160), (115, 160), (115, 210), (80.5, 560), (63.5, 560), (97.5, 209), (62.5, 209)])
    zero = f"{oblong(137.5, 160, 187.5, 560, 46)} {oblong(153, 206, 172, 514, 18)}"
    paths = [f'  <path d="{d}" fill="{BLANC_PUR}" fill-rule="evenodd"/>' for d in (anneau, sept, zero)]
    return "\n".join(paths), 250.0, 720.0


def construire_inscription(texte: str, police_code: str, hauteur_m: float) -> tuple[str, float, float]:
    """Vectorise une inscription au sol avec Typoroute88-7R ou 7U (anamorphose déjà intégrée au TTF)."""
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.ttLib import TTFont

    chemin_police = POLICE_7R if police_code == "7R" else POLICE_7U
    if not chemin_police.exists():
        raise FileNotFoundError(f"Police introuvable : {chemin_police}")

    font = TTFont(str(chemin_police))
    gs = font.getGlyphSet()
    upm = float(font["head"].unitsPerEm)
    # Dans Typoroute, les glyphes droits occupent 70 % de l'UPM : hauteur nominale = H * 10/7.
    hauteur_cap_cm = hauteur_m * 100.0
    echelle = hauteur_cap_cm / (0.7 * upm)

    texte_norm = _normaliser_sans_accents(texte)
    items = _shaper_texte(font, chemin_police, texte_norm)

    curseur_x = 0.0
    min_x, min_y = math.inf, math.inf
    max_x, max_y = -math.inf, -math.inf
    bruts: list[tuple[str, float, float]] = []

    for gname, dx, dy, ax in items:
        pen_b = BoundsPen(gs)
        gs[gname].draw(pen_b)
        if pen_b.bounds is not None:
            bx0, by0, bx1, by1 = pen_b.bounds
            gx = (curseur_x + dx) * echelle
            gy = dy * echelle
            min_x = min(min_x, gx + bx0 * echelle)
            max_x = max(max_x, gx + bx1 * echelle)
            min_y = min(min_y, gy + by0 * echelle)
            max_y = max(max_y, gy + by1 * echelle)
            bruts.append((gname, gx, gy))
        curseur_x += ax

    if not bruts:
        raise ValueError(f"Aucun glyphe traçable pour « {texte} ».")

    largeur = max_x - min_x
    hauteur = max_y - min_y
    paths = []
    for gname, gx, gy in bruts:
        svg_pen = SVGPathPen(gs)
        # Inversion Y : glyphes TTF ont Y vers le haut, SVG vers le bas.
        tx = gx - min_x
        ty = max_y - gy
        tpen = TransformPen(svg_pen, (echelle, 0.0, 0.0, -echelle, tx, ty))
        gs[gname].draw(tpen)
        d = svg_pen.getCommands()
        if d:
            paths.append(f'  <path d="{d}" fill="{BLANC_PUR}"/>')
    return "\n".join(paths), largeur, hauteur


# Silhouettes reprises des panneaux officiels du Cerema (annexes D.1, E.1 et E.2 de la 7e partie).
SVG_B30 = "signaux/prescription/prescription-zonale/B30.svg"
SVG_B52 = "signaux/prescription/prescription-zonale/B52.svg"
SVG_B54 = "signaux/prescription/prescription-zonale/B54.svg"
CYCLISTE_B52 = ("path16",)
PIETON_B52 = ("path25",)
VOITURE_B52 = ("path24", "path26")
# Largeur de référence : cycliste de 0,80 m (seule cote donnée, annexe D.1), pour 4 449 unités sur le B52.
CM_PAR_UNITE_SILHOUETTE = 80.0 / 4449.0
# Allongement dans le sens de la marche, mesuré sur les planches E.1 (zone de rencontre) et E.2.
DILATATION_SILHOUETTES = 1.57


def _silhouettes(
    source: str,
    ids: tuple[str, ...],
    largeur_cm: float | None = None,
    hauteur_cm: float | None = None,
    x0: float = 0.0,
    y0: float = 0.0,
    contours: slice = slice(None),
) -> tuple[list[str], float, float]:
    """Reprend des tracés d'un panneau, mis à la taille demandée avec leur coin haut-gauche en (x0, y0).

    Sans taille : échelle et allongement communs aux silhouettes. `contours` garde une partie du tracé.
    """
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.recordingPen import RecordingPen
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.svgLib.path import parse_path

    par_id = {e.get("id"): e for e in ET.parse(RACINE / source).iter()}
    traces = []
    bornes = BoundsPen(None)
    for ident in ids:
        brut = RecordingPen()
        parse_path(par_id[ident].get("d"), brut)
        debuts = [i for i, (op, _) in enumerate(brut.value) if op == "moveTo"] + [len(brut.value)]
        morceaux = [brut.value[a:b] for a, b in zip(debuts, debuts[1:])][contours]
        trace = RecordingPen()
        trace.value = [op for morceau in morceaux for op in morceau]
        trace.replay(bornes)
        traces.append(trace)
    gx, gy, dx, dy = bornes.bounds
    ex = largeur_cm / (dx - gx) if largeur_cm else CM_PAR_UNITE_SILHOUETTE
    ey = hauteur_cm / (dy - gy) if hauteur_cm else CM_PAR_UNITE_SILHOUETTE * DILATATION_SILHOUETTES
    paths = []
    for trace in traces:
        stylo = SVGPathPen(None, ntos=_fmt)
        trace.replay(TransformPen(stylo, (ex, 0.0, 0.0, ey, x0 - gx * ex, y0 - gy * ey)))
        paths.append(f'  <path d="{stylo.getCommands()}" fill="{BLANC_PUR}" fill-rule="evenodd"/>')
    return paths, (dx - gx) * ex, (dy - gy) * ey


def _velo_d1(x0: float = 0.0, y0: float = 0.0) -> list[str]:
    """Figurine vélo de 0,80 × 1,28 m (annexe D.1, p. 67)."""
    return _silhouettes(SVG_B52, CYCLISTE_B52, 80.0, 128.0, x0, y0)[0]


def _doubles_chevrons(y0: float = 0.0) -> list[str]:
    """Doubles chevrons de 0,80 × 1,05 m : proportions de la planche p. 68, à la largeur de la figurine."""
    paths = []
    for haut in (y0, y0 + 26.0):
        pts = [(0, haut + 66), (40, haut), (80, haut + 66), (80, haut + 79), (40, haut + 13), (0, haut + 79)]
        paths.append(f'  <path d="{_pts_path(pts)}" fill="{BLANC_PUR}"/>')
    return paths


def construire_velo_d1() -> tuple[str, float, float]:
    return "\n".join(_velo_d1()), 80.0, 128.0


def construire_velo_fleche_d1() -> tuple[str, float, float]:
    """Figurine précédée d'une flèche B.2 réduite de moitié (art. 118-1 § C)."""
    fleche, largeur, hauteur = construire_fleche_b2_droit(echelle=0.5)
    y_velo = hauteur + 20.0
    groupe = f'  <g transform="translate({_fmt((80.0 - largeur) / 2.0)},0)">\n  {fleche}\n  </g>'
    return "\n".join([groupe, *_velo_d1(y0=y_velo)]), 80.0, y_velo + 128.0


def construire_velo_encadre_d1() -> tuple[str, float, float]:
    """Figurine encadrée ; cadre non coté, proportions relevées sur la planche p. 67."""
    cadre = f'  <path d="M 0,0 H 110 V 195 H 0 Z M 8,29 V 166 H 102 V 29 Z" fill="{BLANC_PUR}" fill-rule="evenodd"/>'
    return "\n".join([cadre, *_velo_d1(15.0, 33.5)]), 110.0, 195.0


def construire_doubles_chevrons_d1(avec_velo: bool = False) -> tuple[str, float, float]:
    if not avec_velo:
        return "\n".join(_doubles_chevrons()), 80.0, 105.0
    return "\n".join([*_velo_d1(), *_doubles_chevrons(133.0)]), 80.0, 238.0


def construire_silhouettes(source: str, ids: tuple[str, ...]) -> tuple[str, float, float]:
    paths, largeur, hauteur = _silhouettes(source, ids)
    return "\n".join(paths), largeur, hauteur


def construire_rappel_zone_30_e1() -> tuple[str, float, float]:
    """« 30 » cerclé (annexe E.1, p. 82) ; planche non cotée : largeur de 0,90 m comme l'ovale E.3."""
    anneau = (
        "M 0,53.3 A 45,53.3 0 1 1 90,53.3 A 45,53.3 0 1 1 0,53.3 Z "
        "M 5,53.3 A 40,48.3 0 1 1 85,53.3 A 40,48.3 0 1 1 5,53.3 Z"
    )
    # Chiffres du panneau B30 : les quatre premiers contours sont le 0, le dernier est le 3.
    trois = _silhouettes(SVG_B30, ("path19",), 27.5, 53.3, 10.5, 26.65, contours=slice(4, 5))[0]
    zero = _silhouettes(SVG_B30, ("path19",), 28.0, 53.3, 51.0, 26.65, contours=slice(0, 4))[0]
    return "\n".join([f'  <path d="{anneau}" fill="{BLANC_PUR}" fill-rule="evenodd"/>', *trois, *zero]), 90.0, 106.6


# --- Marques relatives au stationnement (art. 118-2) ---

U_CM = 6.0

# Fauteuil roulant relevé sur la figure de la p. 48, dans ses pixels : la grille de 5 x 6 carreaux va de (35, 38)
# à (584, 694) et vaut 1,00 x 1,20 m.
FAUTEUIL = (
    "M 171,111 A 75.5,73 0 1 1 322,111 A 75.5,73 0 1 1 171,111 Z",
    "M 190,148 L 201,395 C 202,418 215,430 235,430 H 385 C 395,430 399,433 403,443 L 470,600 C 473,608 478,609 486,606 "
    "L 570,570 C 591,560 586,527 558,533 L 522,543 C 514,545 510,543 507,536 L 447,393 C 440,378 430,370 413,370 H 285 "
    "C 268,370 263,360 262,345 V 320 H 367 C 399,320 399,271 367,271 H 259 L 256,148 Z",
    "M 172,281 A 219,216 0 1 0 443,594 L 411,518 A 152,150 0 1 1 177,354 Z",
)

# Voiture électrique de la même page, relevée de même : (632, 125) à (1285, 450) pour 0,60 x 0,30 m.
VEHICULE_ELECTRIQUE = (
    "M 1177,421 C 1250,416 1288,385 1285,330 C 1280,270 1225,240 1180,210 C 1110,165 1050,125 957,125 "
    "C 860,125 815,170 790,220 C 772,260 775,300 787,345 C 790,362 785,368 773,362 L 748,343 L 731,370 L 765,398 "
    "C 785,415 805,415 818,408 C 832,398 830,380 826,355 C 818,310 808,280 822,245 C 840,195 880,165 957,165 "
    "C 1020,165 1060,200 1105,232 C 1140,258 1180,272 1215,295 C 1245,315 1245,345 1225,362 "
    "C 1205,378 1190,381 1177,382 Z",
    "M 712,270 C 735,285 752,300 755,325 V 345 L 733,373 C 710,375 690,365 680,355 L 655,335 Z",
    "M 645,277 L 632,290 L 672,328 L 685,314 Z",
    "M 662,251 L 650,263 L 690,302 L 703,289 Z",
    "M 844,400 A 49,50 0 1 1 942,400 A 49,50 0 1 1 844,400 Z",
    "M 1082,400 A 49,50 0 1 1 1180,400 A 49,50 0 1 1 1082,400 Z",
    "M 935,381 H 1093 V 421 H 935 Z",
)


def _rect(x: float, y: float, largeur: float, hauteur: float, couleur: str = BLANC_PUR) -> str:
    return f'  <rect x="{_fmt(x)}" y="{_fmt(y)}" width="{_fmt(largeur)}" height="{_fmt(hauteur)}" fill="{couleur}"/>'


def _ligne_tp2(longueur: float, couleur: str = BLANC_PUR) -> list[str]:
    """Ligne verticale T'2 de largeur 2u, à gauche du motif ; elle commence et finit par un trait plein ou écourté."""
    y, traits = 0.0, []
    while y < longueur:
        traits.append(_rect(0, y, 2 * U_CM, min(50.0, longueur - y), couleur))
        y += 100.0
    return traits


def _depuis_figure(traces: tuple[str, ...], largeur_cm: float, hauteur_cm: float) -> str:
    """Met des tracés relevés dans les pixels d'une figure à la taille demandée."""
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.svgLib.path import parse_path

    bornes = BoundsPen(None)
    for d in traces:
        parse_path(d, bornes)
    x0, y0, x1, y1 = bornes.bounds
    kx, ky = largeur_cm / (x1 - x0), hauteur_cm / (y1 - y0)
    paths = []
    for d in traces:
        stylo = SVGPathPen(None, ntos=_fmt)
        parse_path(d, TransformPen(stylo, (kx, 0.0, 0.0, ky, -x0 * kx, -y0 * ky)))
        paths.append(f'  <path d="{stylo.getCommands()}" fill="{BLANC_PUR}"/>')
    return "\n".join(paths)


def construire_fauteuil(largeur_cm: float) -> tuple[str, float, float]:
    """Pictogramme des emplacements réservés aux titulaires de la carte de stationnement (art. 118-2 § C, p. 48)."""
    hauteur_cm = largeur_cm * 1.2
    return _depuis_figure(FAUTEUIL, largeur_cm, hauteur_cm), largeur_cm, hauteur_cm


def construire_vehicule_electrique() -> tuple[str, float, float]:
    """Pictogramme des emplacements de recharge, 0,60 x 0,30 m (art. 118-2 § C, p. 48)."""
    return _depuis_figure(VEHICULE_ELECTRIQUE, 60.0, 30.0), 60.0, 30.0


def construire_ligne_jaune(continue_: bool) -> tuple[str, float, float]:
    """Arrêt (ligne continue) ou stationnement (T'2) gênant ou très gênant, largeur 2u (art. 118-2 § B, p. 47)."""
    corps, largeur, hauteur = construire_ligne_longitudinale(
        "continue" if continue_ else "T'2", 2.0, U_CM, 5, 500.0
    )
    return corps.replace(BLANC_PUR, JAUNE), largeur, hauteur


def construire_places(disposition: str) -> tuple[str, float, float]:
    """Trois places à droite de la voie (art. 118-2 § A, p. 46) ; dimensions des places indicatives, non cotées.

    Perpendiculaires 2,50 x 5,00 m, en épi à 60° 2,50 m entre lignes, longitudinales 2,00 x 5,00 m.
    """
    e = 2 * U_CM
    if disposition == "epi":
        pas, profondeur = 250.0 / math.sin(math.radians(60)), 500.0
        glissement = profondeur / math.tan(math.radians(60))
        haut = e / math.sin(math.radians(60))
        longueur = 3 * pas + haut
        lignes = [
            f'  <path d="{_pts_path([(0, y), (profondeur, y + glissement), (profondeur, y + glissement + haut), (0, y + haut)])}" '
            f'fill="{BLANC_PUR}"/>'
            for y in (i * pas for i in range(4))
        ]
        return "\n".join([*_ligne_tp2(longueur), *lignes]), profondeur, longueur + glissement
    if disposition == "perpendiculaire":
        pas, profondeur = 250.0, 500.0
        longueur = 3 * pas + e
        lignes = [_rect(0, i * pas, profondeur, e) for i in range(4)]
    else:
        pas, profondeur = 500.0, 200.0
        longueur = 3 * pas + e
        lignes = [_rect(x, i * pas, 50.0, e) for i in range(4) for x in (0.0, 100.0)]
    return "\n".join([*_ligne_tp2(longueur), *lignes]), profondeur, longueur


def _mot_empile(mot: str, x_centre: float, y_haut: float, cap: float, pas: float, couleur: str) -> list[str]:
    """Lettres droites posées l'une sous l'autre : le conducteur rencontre d'abord la dernière."""
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.ttLib import TTFont

    font = TTFont(str(POLICE_L1))
    glyphes, cmap = font.getGlyphSet(), font.getBestCmap()
    k = cap / font["OS/2"].sCapHeight
    paths = []
    for i, lettre in enumerate(mot):
        glyphe = glyphes[cmap[ord(lettre)]]
        bornes = BoundsPen(glyphes)
        glyphe.draw(bornes)
        x = x_centre - k * (bornes.bounds[0] + bornes.bounds[2]) / 2.0
        stylo = SVGPathPen(glyphes, ntos=_fmt)
        glyphe.draw(TransformPen(stylo, (k, 0.0, 0.0, -k, x, y_haut + i * pas + cap)))
        paths.append(f'  <path d="{stylo.getCommands()}" fill="{couleur}"/>')
    return paths


def construire_livraison(permanente: bool) -> tuple[str, float, float]:
    """Emplacement de livraison, trottoir à droite (art. 118-2 § C, p. 48-49, fig. 1 et 3).

    Lignes jaunes de largeur 2u. Longueur (14,50 m), largeur (2,00 m) et lettres, non cotées, suivent les
    proportions des figures, dont la ligne T'2 donne l'échelle.
    """
    larg, long, e = 200.0, 1450.0, 2 * U_CM
    x0 = 66.0 if permanente else 48.0  # place du mot et, s'il y a lieu, de la seconde ligne
    biais = e * math.hypot(larg, long) / long
    corps = []
    if permanente:
        corps += [_rect(-3 * U_CM, 0, e, long, JAUNE), _rect(0, 0, e, long, JAUNE)]
        corps += [_rect(0, y, larg, e, JAUNE) for y in (0.0, long - e)]
    else:
        corps += _ligne_tp2(long, JAUNE)
        corps += [_rect(x, y, 75.0, e, JAUNE) for y in (0.0, long - e) for x in (0.0, 125.0)]
    for pts in (
        [(0, 0), (biais, 0), (larg, long), (larg - biais, long)],
        [(larg, 0), (larg - biais, 0), (0, long), (biais, long)],
    ):
        corps.append(f'  <path d="{_pts_path(pts)}" fill="{JAUNE}"/>')
    mot = _mot_empile("LIVRAISON", 15.0, (long - 440.0) / 2.0, 40.0, 50.0, JAUNE)
    return "\n".join([*mot, f'  <g transform="translate({_fmt(x0)},0)">', *corps, "  </g>"]), x0 + larg, long


def construire_zigzag_bus(nb_periodes: int = 3) -> tuple[str, float, float]:
    """Ligne jaune zigzag d'un arrêt d'autobus, trottoir à droite (art. 118-3 § C, p. 51).

    Cotes de la figure : 2,50 m de large, trait 2u, biais à 45° ; une période vaut donc 5,00 m et l'arrêt fait
    au moins 10 m. La figure en montre trois, soit 15 m.
    """
    larg, e = 250.0, 2 * U_CM
    b = e * math.sqrt(2.0)
    long = nb_periodes * 2 * larg
    traits = [[(0, 0), (larg, larg), (larg, larg - b), (b, 0)]]
    for i in range(1, nb_periodes):
        y = i * 2 * larg
        traits.append([(0, y), (larg, y + larg), (larg, y + larg - b), (b, y), (larg, y - larg + b), (larg, y - larg)])
    traits.append([(0, long), (larg, long - larg), (larg, long - larg + b), (b, long)])
    # Traits des deux bouts, taillés à 45° côté chaussée.
    traits += [[(0, 0), (larg, 0), (larg, e), (e, e)], [(0, long), (larg, long), (larg, long - e), (e, long - e)]]
    corps = [f'  <path d="{_pts_path(pts)}" fill="{JAUNE}"/>' for pts in traits]
    return "\n".join(corps), larg, long


def construire_damier_bus(cote: float = 100.0) -> tuple[str, float, float]:
    """Damier d'une voie de bus dans un carrefour (art. 118-3 § D, p. 51-52) : 3 x 5 cases, carrés de 0,80 à 1,20 m."""
    carres = [_rect(i * cote, j * cote, cote, cote) for j in range(5) for i in range(3) if (i + j) % 2 == 0]
    return "\n".join(carres), 3 * cote, 5 * cote


def construire_surlargeur(profondeur: float = 190.0) -> tuple[str, float, float]:
    """Série de trois bandes sur la surlargeur de l'accotement droit (art. 118-14, p. 57).

    Cotes de la figure, dans le sens de la marche : bandes de 1,12 m, intervalles de 3,00 m, pente de 1 pour 2.
    La profondeur, liée à la surlargeur, est relevée sur la figure.
    """
    avance = 2.0 * profondeur
    bandes = [
        f'  <path d="{_pts_path([(0, y), (profondeur, y + avance), (profondeur, y + avance + 112), (0, y + 112)])}" '
        f'fill="{BLANC_PUR}"/>'
        for y in (0.0, 412.0, 824.0)
    ]
    return "\n".join(bandes), profondeur, 936.0 + avance


def construire_doubles_chevrons_numero(numero: str = "54") -> tuple[str, float, float]:
    """Doubles chevrons complétés par un numéro d'itinéraire (annexe D.1, p. 68) ; chiffres de 28 cm en Typoroute L1."""
    pas = 24.2
    chiffres = [
        trace
        for i, c in enumerate(numero)
        for trace in _mot_empile(c, 40.0 + (i - (len(numero) - 1) / 2.0) * pas, 83.6, 28.0, 0.0, BLANC_PUR)
    ]
    return "\n".join([*_doubles_chevrons(), *chiffres]), 80.0, 112.0


# --- Marques décrites par le texte de l'IISR, sans figure ---


def construire_voie_detresse(colonnes: int = 3, rangs: int = 4) -> tuple[str, float, float]:
    """Damier rouge et blanc, cases de 1,50 x 3,00 m sur 4,50 m de large au moins (art. 118-10, p. 55-56)."""
    cases = [
        _rect(i * 150.0, j * 300.0, 150.0, 300.0, BLANC_PUR if (i + j) % 2 else ROUGE)
        for j in range(rangs)
        for i in range(colonnes)
    ]
    return "\n".join(cases), colonnes * 150.0, rangs * 300.0


def construire_point_repere() -> tuple[str, float, float]:
    """Rectangle de 0,50 x 0,30 m, perpendiculaire à l'axe de la voie (art. 118-12, p. 56)."""
    return _rect(0, 0, 50.0, 30.0), 50.0, 30.0


def construire_poste_appel(distance: str = "250 m") -> tuple[str, float, float]:
    """Pictogramme du CE2a, flèche et distance dans 0,50 x 1,00 m (art. 118-11, p. 56) ; composition indicative."""
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.recordingPen import RecordingPen
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.svgLib.path import parse_path
    from fontTools.ttLib import TTFont

    def caler(trace: RecordingPen, largeur: float, y0: float) -> str:
        bornes = BoundsPen(None)
        trace.replay(bornes)
        x_min, y_min, x_max, _ = bornes.bounds
        k = largeur / (x_max - x_min)
        stylo = SVGPathPen(None, ntos=_fmt)
        trace.replay(TransformPen(stylo, (k, 0.0, 0.0, k, 25.0 - k * (x_min + x_max) / 2.0, y0 - k * y_min)))
        return f'  <path d="{stylo.getCommands()}" fill="{BLANC_PUR}" fill-rule="evenodd"/>'

    fleche = _pts_path([(25, 0), (41, 18), (30, 18), (30, 27), (20, 27), (20, 18), (9, 18)])
    # Combiné et « S.O.S. » ; path20 est le creux du O.
    par_id = {e.get("id"): e for e in ET.parse(RACINE / "signaux/services/CE2a.svg").iter()}
    combine = RecordingPen()
    for n in (17, 18, 20, 22, 24, 26, 28, 30):
        parse_path(par_id[f"path{n}"].get("d"), combine)
    font = TTFont(str(POLICE_L1))
    glyphes, cmap = font.getGlyphSet(), font.getBestCmap()
    texte, x = RecordingPen(), 0.0
    for c in distance:
        glyphe = glyphes[cmap[ord(c)]]
        glyphe.draw(TransformPen(texte, (1.0, 0.0, 0.0, -1.0, x, 0.0)))
        x += glyphe.width
    corps = [f'  <path d="{fleche}" fill="{BLANC_PUR}"/>', caler(combine, 50.0, 32.5), caler(texte, 46.0, 86.0)]
    return "\n".join(corps), 50.0, 100.0


def construire_traversee_cyclable(nb_bandes: int = 9) -> tuple[str, float, float]:
    """Bandes de 25 cm espacées de 40 cm, parallèles à l'axe de la chaussée traversée (art. 118-1 § C, p. 45).

    Longueur de 1,25 m, non précisée par le texte : moitié des 2,50 m au moins d'un passage pour piétons urbain.
    """
    bandes = [_rect(i * 65.0, 0, 25.0, 125.0) for i in range(nb_bandes)]
    return "\n".join(bandes), nb_bandes * 65.0 - 40.0, 125.0


def _garder_demi_plan(
    points: list[tuple[float, float]], a: float, b: float, c: float
) -> list[tuple[float, float]]:
    """Partie d'un polygone où a·x + b·y + c >= 0."""
    sortie = []
    for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
        d1, d2 = a * x1 + b * y1 + c, a * x2 + b * y2 + c
        if d1 >= 0:
            sortie.append((x1, y1))
        if (d1 >= 0) != (d2 >= 0):
            t = d1 / (d1 - d2)
            sortie.append((x1 + t * (x2 - x1), y1 + t * (y2 - y1)))
    return sortie


def _contours_aplatis(d: str, segments: int = 12) -> list[list[tuple[float, float]]]:
    """Contours d'un tracé, courbes remplacées par de courts segments."""
    from fontTools.pens.recordingPen import RecordingPen
    from fontTools.svgLib.path import parse_path

    releve = RecordingPen()
    parse_path(d, releve)
    contours: list[list[tuple[float, float]]] = []
    for operation, points in releve.value:
        if operation == "moveTo":
            contours.append([points[0]])
        elif operation == "lineTo":
            contours[-1].append(points[0])
        elif operation == "curveTo":
            p0, (p1, p2, p3) = contours[-1][-1], points
            for i in range(1, segments + 1):
                t = i / segments
                u = 1.0 - t
                contours[-1].append(tuple(
                    u**3 * p0[k] + 3 * u * u * t * p1[k] + 3 * u * t * t * p2[k] + t**3 * p3[k] for k in (0, 1)
                ))
    return contours


def construire_velo_encadre_barre() -> tuple[str, float, float]:
    """Fin de bande ou de piste cyclable : figurine encadrée barrée (art. 118-1 § C, p. 45).

    Barre de 10 cm, d'un angle à l'autre du cadre, détachée de la figurine par 4 cm ; dimensions indicatives.
    """
    x0, y0, x1, y1 = 8.0, 29.0, 102.0, 166.0  # intérieur du cadre
    longueur = math.hypot(x1 - x0, y1 - y0)
    a, b = (y1 - y0) / longueur, (x1 - x0) / longueur  # distance signée à la diagonale montante
    c = -(a * x0 + b * y1)
    # La barre mord de 1 cm sur le cadre, pour ne pas laisser de filet.
    barre = [(x0 - 1, y0 - 1), (x1 + 1, y0 - 1), (x1 + 1, y1 + 1), (x0 - 1, y1 + 1)]
    barre = _garder_demi_plan(_garder_demi_plan(barre, a, b, c + 5.0), -a, -b, -c + 5.0)
    morceaux = []
    for balise in _velo_d1(15.0, 33.5):
        for contour in _contours_aplatis(ET.fromstring(balise.strip()).get("d")):
            for signe in (1.0, -1.0):
                reste = _garder_demi_plan(contour, signe * a, signe * b, signe * c - 9.0)
                if len(reste) > 2:
                    morceaux.append(_pts_path(reste))
    cadre = construire_velo_encadre_d1()[0].splitlines()[0]
    return "\n".join([
        cadre,
        f'  <path d="{" ".join(morceaux)}" fill="{BLANC_PUR}" fill-rule="evenodd"/>',
        f'  <path d="{_pts_path(barre)}" fill="{BLANC_PUR}"/>',
    ]), 110.0, 195.0


def _sha256(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def generer_lot() -> int:
    elements = [
        # Flèches de rabattement (B.1)
        (
            "marquage/fleches/B1-rabattement-droite.svg",
            "fleches",
            "B.1",
            "Flèche de rabattement vers la droite",
            "IISR 7e partie, art. 115-3 § B (p. 21) et annexe B.1 (p. 61)",
            ["thermocolle_prefabrique", "peinture", "enduit_a_chaud"],
            lambda: construire_fleche_b1(miroir_gauche=False),
        ),
        (
            "marquage/fleches/B1-rabattement-gauche.svg",
            "fleches",
            "B.1",
            "Flèche de rabattement vers la gauche (symétrique de B.1 droite)",
            "IISR 7e partie, art. 115-3 § B (p. 21) et annexe B.1 (p. 61)",
            ["thermocolle_prefabrique", "peinture", "enduit_a_chaud"],
            lambda: construire_fleche_b1(miroir_gauche=True),
        ),
        # Flèches directionnelles (B.2)
        (
            "marquage/fleches/B2-tout-droit.svg",
            "fleches",
            "B.2",
            "Flèche directionnelle tout droit (route ordinaire)",
            "IISR 7e partie, art. 115-3 § C (p. 23) et annexe B.2 (p. 62)",
            ["thermocolle_prefabrique", "peinture"],
            construire_fleche_b2_droit,
        ),
        (
            "marquage/fleches/B2-tourne-a-droite.svg",
            "fleches",
            "B.2",
            "Flèche directionnelle tourne-à-droite (route ordinaire)",
            "IISR 7e partie, art. 115-3 § C (p. 23) et annexe B.2 (p. 62)",
            ["thermocolle_prefabrique", "peinture"],
            lambda: construire_fleche_b2_tourne(gauche=False),
        ),
        (
            "marquage/fleches/B2-tourne-a-gauche.svg",
            "fleches",
            "B.2",
            "Flèche directionnelle tourne-à-gauche (symétrique de B.2 droite)",
            "IISR 7e partie, art. 115-3 § C (p. 23) et annexe B.2 (p. 62)",
            ["thermocolle_prefabrique", "peinture"],
            lambda: construire_fleche_b2_tourne(gauche=True),
        ),
        # Flèches bidirectionnelles (B.3)
        (
            "marquage/fleches/B3-direct-et-droite.svg",
            "fleches",
            "B.3",
            "Flèche bidirectionnelle direct et tourne-à-droite (route ordinaire)",
            "IISR 7e partie, art. 115-3 § C (p. 23) et annexe B.3 (p. 63)",
            ["thermocolle_prefabrique", "peinture"],
            lambda: construire_fleche_b3(gauche=False),
        ),
        (
            "marquage/fleches/B3-direct-et-gauche.svg",
            "fleches",
            "B.3",
            "Flèche bidirectionnelle direct et tourne-à-gauche (symétrique de B.3 droite)",
            "IISR 7e partie, art. 115-3 § C (p. 23) et annexe B.3 (p. 63)",
            ["thermocolle_prefabrique", "peinture"],
            lambda: construire_fleche_b3(gauche=True),
        ),
        # Priorité et lignes transversales
        (
            "marquage/priorite/D7-cedez-le-passage-v-sup-60.svg",
            "priorite",
            "D.7",
            "Triangle de présignalisation « CÉDEZ-LE-PASSAGE » (V > 60 km/h)",
            "IISR 7e partie, art. 117-4 § B (p. 42) et annexe D.7 (p. 79)",
            ["thermocolle_prefabrique", "peinture"],
            lambda: construire_triangle_d7(200.0, 600.0, 100.0, 15.0),
        ),
        (
            "marquage/priorite/D7-cedez-le-passage-v-inf-60.svg",
            "priorite",
            "D.7",
            "Triangle de présignalisation « CÉDEZ-LE-PASSAGE » (V ≤ 60 km/h)",
            "IISR 7e partie, art. 117-4 § B (p. 42) et annexe D.7 (p. 79)",
            ["thermocolle_prefabrique", "peinture"],
            lambda: construire_triangle_d7(100.0, 200.0, 50.0, 10.0),
        ),
        (
            "marquage/priorite/ligne-stop-3m.svg",
            "priorite",
            "art. 117-4 A",
            "Ligne continue « STOP » (module 3,00 m × 0,50 m)",
            "IISR 7e partie, art. 117-4 § A (p. 41)",
            ["thermocolle_prefabrique", "peinture", "enduit_a_chaud"],
            lambda: construire_ligne_stop(300.0),
        ),
        (
            "marquage/priorite/ligne-cedez-le-passage-3m.svg",
            "priorite",
            "art. 117-4 B",
            "Ligne discontinue « CÉDEZ-LE-PASSAGE » T'2 (module 3,00 m, 3 traits 50/50 × 50 cm)",
            "IISR 7e partie, art. 117-4 § B (p. 41)",
            ["thermocolle_prefabrique", "peinture", "enduit_a_chaud"],
            lambda: construire_ligne_cedez_le_passage(3),
        ),
        (
            "marquage/priorite/ligne-effet-feu-3m.svg",
            "priorite",
            "art. 117-4 C/E/F",
            "Ligne d'effet de feux, d'alternat ou de passage piétons (module 3,00 m, 3 traits 50/50 × 15 cm)",
            "IISR 7e partie, art. 117-4 § C, E et F (pp. 42-43)",
            ["thermocolle_prefabrique", "peinture"],
            lambda: construire_ligne_effet_feu(3),
        ),
        # Marques spéciales
        (
            "marquage/speciaux/passage-pietons-rase-campagne-6m.svg",
            "speciaux",
            "art. 118",
            "Passage pour piétons rase campagne (6 bandes 0,50 × 4,00 m, pas 1,00 m)",
            "IISR 7e partie, art. 118 (p. 44)",
            ["thermocolle_prefabrique", "enduit_a_froid", "peinture"],
            lambda: construire_passage_pietons(6, 400.0, 50.0),
        ),
        (
            "marquage/speciaux/C3-zebra-hachures-module.svg",
            "speciaux",
            "C.3",
            "Module de hachures (zébra) pente 2:1 avec bordures 3u (u = 6 cm)",
            "IISR 7e partie, art. 117-2 § A (p. 37) et annexe C.3 (p. 66)",
            ["peinture", "enduit_a_chaud", "thermocolle_prefabrique"],
            lambda: construire_zebra_c3(6.0),
        ),
        (
            "marquage/speciaux/C3-zebra-chevrons-module.svg",
            "speciaux",
            "C.3",
            "Module de hachures en chevrons, pointe vers le conducteur, avec bordures 3u (u = 6 cm)",
            "IISR 7e partie, art. 117-2 § A (p. 37) et annexe C.3 (p. 66)",
            ["peinture", "enduit_a_chaud", "thermocolle_prefabrique"],
            lambda: construire_chevrons_c3(6.0),
        ),
        (
            "marquage/inscriptions/E3-vitesse-50-agglo.svg",
            "inscriptions",
            "E.3",
            "Limitation de vitesse à 50 km/h en agglomération (« 50 » dans un ovale 0,90 × 1,80 m)",
            "IISR 7e partie, art. 118-7 (p. 53) et annexe E.3 (p. 84)",
            ["thermocolle_prefabrique", "peinture"],
            construire_vitesse_50_e3,
        ),
        (
            "marquage/inscriptions/E1-zone-30.svg",
            "inscriptions",
            "E.1",
            "Inscription « ZONE 30 » d'entrée de zone (Typoroute88-7R, 4,00 m)",
            "IISR 7e partie, art. 118-7 (pp. 53-54) et annexe E.1 (p. 82)",
            ["thermocolle_prefabrique", "peinture"],
            lambda: construire_inscription("ZONE 30", "7R", 4.0),
        ),
        (
            "marquage/inscriptions/E1-rappel-zone-30.svg",
            "inscriptions",
            "E.1",
            "Rappel de zone 30 : « 30 » cerclé (0,90 × 1,07 m, planche non cotée)",
            "IISR 7e partie, art. 118-7 (pp. 53-54) et annexe E.1 (p. 82)",
            ["thermocolle_prefabrique", "peinture"],
            construire_rappel_zone_30_e1,
        ),
        (
            "marquage/figurines/D1-velo.svg",
            "figurines",
            "D.1",
            "Figurine vélo pour voie cyclable (0,80 × 1,28 m)",
            "IISR 7e partie, art. 118-1 § C (p. 45) et annexe D.1 (p. 67)",
            ["thermocolle_prefabrique", "peinture"],
            construire_velo_d1,
        ),
        (
            "marquage/figurines/D1-velo-fleche.svg",
            "figurines",
            "D.1",
            "Figurine vélo précédée d'une flèche directionnelle réduite de moitié",
            "IISR 7e partie, art. 118-1 § C (p. 45) et annexe D.1 (p. 67)",
            ["thermocolle_prefabrique", "peinture"],
            construire_velo_fleche_d1,
        ),
        (
            "marquage/figurines/D1-velo-encadre.svg",
            "figurines",
            "D.1",
            "Figurine vélo encadrée (cadre 1,10 × 1,95 m, non coté)",
            "IISR 7e partie, art. 118-1 § C (p. 45) et annexe D.1 (p. 67)",
            ["thermocolle_prefabrique", "peinture"],
            construire_velo_encadre_d1,
        ),
        (
            "marquage/figurines/D1-doubles-chevrons.svg",
            "figurines",
            "D.1",
            "Doubles chevrons cyclables (0,80 × 1,05 m, planche non cotée)",
            "IISR 7e partie, art. 118-1 § C (p. 45) et annexe D.1 (p. 68)",
            ["thermocolle_prefabrique", "peinture"],
            construire_doubles_chevrons_d1,
        ),
        (
            "marquage/figurines/D1-doubles-chevrons-velo.svg",
            "figurines",
            "D.1",
            "Doubles chevrons cyclables avec figurine vélo (chevrons et écart non cotés)",
            "IISR 7e partie, art. 118-1 § C (p. 45) et annexe D.1 (p. 68)",
            ["thermocolle_prefabrique", "peinture"],
            lambda: construire_doubles_chevrons_d1(avec_velo=True),
        ),
        (
            "marquage/figurines/E1-zone-de-rencontre.svg",
            "figurines",
            "E.1",
            "Silhouettes d'entrée de zone de rencontre (panneau B52 dilaté, planche non cotée)",
            "IISR 7e partie, art. 118-7 (pp. 53-54) et annexe E.1 (p. 82)",
            ["thermocolle_prefabrique", "peinture"],
            lambda: construire_silhouettes(SVG_B52, VOITURE_B52 + CYCLISTE_B52 + PIETON_B52),
        ),
        (
            "marquage/figurines/E1-aire-pietonne.svg",
            "figurines",
            "E.1",
            "Silhouettes d'entrée d'aire piétonne (panneau B54 dilaté, planche non cotée)",
            "IISR 7e partie, art. 118-7 (pp. 53-54) et annexe E.1 (p. 82)",
            ["thermocolle_prefabrique", "peinture"],
            lambda: construire_silhouettes(SVG_B54, ("path16", "path17")),
        ),
        (
            "marquage/figurines/E2-pieton.svg",
            "figurines",
            "E.2",
            "Figurine piéton (silhouette du panneau B52 dilatée, planche non cotée)",
            "IISR 7e partie, art. 118-7 (p. 54) et annexe E.2 (p. 83)",
            ["thermocolle_prefabrique", "peinture"],
            lambda: construire_silhouettes(SVG_B52, PIETON_B52),
        ),
        (
            "marquage/speciaux/D8-ralentisseur-3-triangles.svg",
            "speciaux",
            "D.8",
            "Triangles de ralentisseur dos-d'âne (3 × base 0,70 m × hauteur 2,00 m)",
            "IISR 7e partie, art. 118-9 § A (p. 55) et annexe D.8 (p. 80)",
            ["thermocolle_prefabrique", "enduit_a_froid"],
            lambda: construire_triangles(3, 70.0, 200.0),
        ),
        (
            "marquage/speciaux/D9-marquage-route-etroite.svg",
            "speciaux",
            "D.9",
            "Marquage axial sur route étroite MRE (< 5,20 m)",
            "IISR 7e partie, art. 118-13 (p. 56) et annexe D.9 (p. 81)",
            ["peinture", "enduit_a_chaud", "thermocolle_prefabrique"],
            construire_mre_d9,
        ),
        (
            "marquage/speciaux/D10-losange-voie-reservee.svg",
            "speciaux",
            "D.10",
            "Losange de voie réservée à certaines catégories de véhicules, panneau C118 (4,00 × 1,00 m)",
            f"IISR 7e partie, art. 118-7 et annexe D.10, créée par l'{ARRETE_2026} (p. 10)",
            ["thermocolle_prefabrique", "peinture"],
            construire_losange_d10,
        ),
        (
            "marquage/inscriptions/E4-vitesse-70-voie-reservee.svg",
            "inscriptions",
            "E.4",
            "Limitation de vitesse sur une voie réservée (« 70 » dans une ellipse 2,50 × 7,20 m)",
            f"IISR 7e partie, art. 118-7 et annexe E.4, créée par l'{ARRETE_2026} (p. 11)",
            ["thermocolle_prefabrique", "peinture"],
            construire_vitesse_70_e4,
        ),
        # Inscriptions au sol vectorisées
        (
            "marquage/inscriptions/inscription-STOP-rase-campagne.svg",
            "inscriptions",
            "D.2 / D.6",
            "Inscription au sol « STOP » hors agglomération (Typoroute88-7R, 4,00 m)",
            "IISR 7e partie, art. 118-7 (p. 53), annexes D.2/D.6 (pp. 69, 75-78)",
            ["thermocolle_prefabrique", "peinture"],
            lambda: construire_inscription("STOP", "7R", 4.0),
        ),
        (
            "marquage/inscriptions/inscription-STOP-agglo.svg",
            "inscriptions",
            "D.2 / D.4",
            "Inscription au sol « STOP » agglomération (Typoroute88-7U, 1,50 m)",
            "IISR 7e partie, art. 118-7 (p. 53), annexes D.2/D.4 (pp. 69, 71-72)",
            ["thermocolle_prefabrique", "peinture"],
            lambda: construire_inscription("STOP", "7U", 1.5),
        ),
        (
            "marquage/inscriptions/inscription-BUS-agglo.svg",
            "inscriptions",
            "D.2 / D.4",
            "Inscription au sol « BUS » agglomération (Typoroute88-7U, 1,50 m)",
            "IISR 7e partie, art. 118-7 (p. 53), annexes D.2/D.4 (pp. 69, 71-72)",
            ["thermocolle_prefabrique", "peinture"],
            lambda: construire_inscription("BUS", "7U", 1.5),
        ),
        (
            "marquage/inscriptions/inscription-30-agglo.svg",
            "inscriptions",
            "D.3",
            "Inscription au sol « 30 » agglomération (Typoroute88-7U, 1,50 m)",
            "IISR 7e partie, art. 118-7 (p. 53), annexe D.3 (p. 70)",
            ["thermocolle_prefabrique", "peinture"],
            lambda: construire_inscription("30", "7U", 1.5),
        ),
        (
            "marquage/inscriptions/inscription-50-agglo.svg",
            "inscriptions",
            "D.3",
            "Inscription au sol « 50 » agglomération (Typoroute88-7U, 1,50 m)",
            "IISR 7e partie, art. 118-7 (p. 53), annexe D.3 (p. 70)",
            ["thermocolle_prefabrique", "peinture"],
            lambda: construire_inscription("50", "7U", 1.5),
        ),
        (
            "marquage/inscriptions/inscription-70-rase-campagne.svg",
            "inscriptions",
            "D.5",
            "Inscription au sol « 70 » hors agglomération (Typoroute88-7R, 4,00 m)",
            "IISR 7e partie, art. 118-7 (p. 53), annexe D.5 (pp. 73-74)",
            ["thermocolle_prefabrique", "peinture"],
            lambda: construire_inscription("70", "7R", 4.0),
        ),
        # Lignes longitudinales répétables (référence u = 6 cm — 1 période exacte)
        (
            "marquage/lignes/T1-axial-2u-u6.svg",
            "lignes",
            "T1",
            "Ligne discontinue axiale T1 (3,00 / 10,00 m, largeur 2u = 12 cm)",
            "IISR 7e partie, art. 113-1 § B (p. 6) et art. 113-2 (p. 8)",
            ["peinture", "enduit_a_chaud"],
            lambda: construire_ligne_longitudinale("T1", 2.0, 6.0, 1),
        ),
        (
            "marquage/lignes/Tp1-axial-2u-u6.svg",
            "lignes",
            "T'1",
            "Ligne discontinue axiale courte T'1 (1,50 / 5,00 m, largeur 2u = 12 cm)",
            "IISR 7e partie, art. 113-1 § B (p. 6) et art. 113-2 (p. 8)",
            ["peinture", "enduit_a_chaud"],
            lambda: construire_ligne_longitudinale("T'1", 2.0, 6.0, 1),
        ),
        (
            "marquage/lignes/T2-rive-3u-u6.svg",
            "lignes",
            "T2",
            "Ligne discontinue de rive T2 (3,00 / 3,50 m, largeur 3u = 18 cm)",
            "IISR 7e partie, art. 113-1 § B (p. 6) et art. 113-2 (p. 8)",
            ["peinture", "enduit_a_chaud"],
            lambda: construire_ligne_longitudinale("T2", 3.0, 6.0, 1),
        ),
        (
            "marquage/lignes/T2-voie-5u-u6.svg",
            "lignes",
            "T2",
            "Ligne discontinue voie décélération/insertion T2 (3,00 / 3,50 m, largeur 5u = 30 cm)",
            "IISR 7e partie, art. 113-1 § B (p. 6) et art. 113-2 (p. 8)",
            ["peinture", "enduit_a_chaud"],
            lambda: construire_ligne_longitudinale("T2", 5.0, 6.0, 1),
        ),
        (
            "marquage/lignes/T3-axial-2u-u6.svg",
            "lignes",
            "T3",
            "Ligne d'annonce / dissuasion T3 (3,00 / 1,33 m, largeur 2u = 12 cm)",
            "IISR 7e partie, art. 113-1 § B (p. 6) et art. 113-2 (p. 8)",
            ["peinture", "enduit_a_chaud"],
            lambda: construire_ligne_longitudinale("T3", 2.0, 6.0, 1),
        ),
        (
            "marquage/lignes/T3-voie-5u-u6.svg",
            "lignes",
            "T3",
            "Ligne voie spécialisée / bus / cyclable T3 (3,00 / 1,33 m, largeur 5u = 30 cm)",
            "IISR 7e partie, art. 113-1 § B (p. 6) et art. 113-2 (p. 8)",
            ["peinture", "enduit_a_chaud", "enduit_a_froid"],
            lambda: construire_ligne_longitudinale("T3", 5.0, 6.0, 1),
        ),
        (
            "marquage/lignes/Tp3-rive-3u-u6.svg",
            "lignes",
            "T'3",
            "Ligne de rive approche carrefour / bretelle T'3 (20,00 / 6,00 m, largeur 3u = 18 cm)",
            "IISR 7e partie, art. 113-1 § B (p. 6) et art. 113-2 (p. 8)",
            ["peinture", "enduit_a_chaud"],
            lambda: construire_ligne_longitudinale("T'3", 3.0, 6.0, 1),
        ),
        (
            "marquage/lignes/T4-bau-3u-u6.svg",
            "lignes",
            "T4",
            "Ligne de rive BAU autoroute / 2×2 voies T4 (39,00 / 13,00 m, largeur 3u = 18 cm)",
            "IISR 7e partie, art. 113-1 § B (p. 6) et art. 113-2 (p. 8)",
            ["enduit_a_chaud", "peinture"],
            lambda: construire_ligne_longitudinale("T4", 3.0, 6.0, 1),
        ),
        (
            "marquage/lignes/Tp2-module-2u-u6.svg",
            "lignes",
            "T'2",
            "Module T'2 interruption accès riverains (0,50 / 0,50 m, largeur 2u = 12 cm)",
            "IISR 7e partie, art. 113-1 § B (p. 6) et art. 113-2 (p. 8)",
            ["peinture", "thermocolle_prefabrique"],
            lambda: construire_ligne_longitudinale("T'2", 2.0, 6.0, 1),
        ),
        (
            "marquage/lignes/continue-2u-u6.svg",
            "lignes",
            "continue",
            "Ligne continue axiale (module 13,00 m, largeur 2u = 12 cm)",
            "IISR 7e partie, art. 113-2 (p. 8)",
            ["peinture", "enduit_a_chaud"],
            lambda: construire_ligne_longitudinale("continue", 2.0, 6.0, 1, 1300.0),
        ),
        (
            "marquage/lignes/continue-3u-u6.svg",
            "lignes",
            "continue",
            "Ligne continue rive / îlot / 3 voies (module 13,00 m, largeur 3u = 18 cm)",
            "IISR 7e partie, art. 113-2 (p. 8)",
            ["peinture", "enduit_a_chaud"],
            lambda: construire_ligne_longitudinale("continue", 3.0, 6.0, 1, 1300.0),
        ),
        (
            "marquage/lignes/continue-5u-u6.svg",
            "lignes",
            "continue",
            "Ligne continue voie réservée / chaussée à 4 voies (module 13,00 m, largeur 5u = 30 cm)",
            f"IISR 7e partie, art. 113-2 (p. 8) et art. 114-3 modifié par l'{ARRETE_2026}",
            ["peinture", "enduit_a_chaud"],
            lambda: construire_ligne_longitudinale("continue", 5.0, 6.0, 1, 1300.0),
        ),
        (
            "marquage/lignes/mixte-continue-T1-2u-u6.svg",
            "lignes",
            "mixte T1",
            "Ligne mixte continue + T1 (largeurs 2u, espace 2u, période 13,00 m)",
            "IISR 7e partie, art. 113-2 (p. 8)",
            ["peinture", "enduit_a_chaud"],
            lambda: construire_ligne_mixte("T1", 2.0, 6.0, 2.0, 1, False),
        ),
        (
            "marquage/lignes/mixte-continue-T3-2u-u6.svg",
            "lignes",
            "mixte T3",
            "Ligne mixte continue + T3 (largeurs 2u, espace 2u, 3 périodes = 12,99 m)",
            "IISR 7e partie, art. 113-2 (p. 8)",
            ["peinture", "enduit_a_chaud"],
            lambda: construire_ligne_mixte("T3", 2.0, 6.0, 2.0, 3, False),
        ),
        # Stationnement (art. 118-2)
        (
            "marquage/stationnement/fauteuil-roulant-50cm.svg",
            "stationnement",
            "118-2",
            "Pictogramme des places réservées aux personnes handicapées, sur les limites (0,50 × 0,60 m)",
            "IISR 7e partie, art. 118-2 § C (p. 48)",
            ["peinture", "thermocolle_prefabrique"],
            lambda: construire_fauteuil(50.0),
        ),
        (
            "marquage/stationnement/fauteuil-roulant-1m.svg",
            "stationnement",
            "118-2",
            "Pictogramme des places réservées aux personnes handicapées, au milieu de l'emplacement (1,00 × 1,20 m)",
            "IISR 7e partie, art. 118-2 § C (p. 48)",
            ["peinture", "thermocolle_prefabrique"],
            lambda: construire_fauteuil(100.0),
        ),
        (
            "marquage/stationnement/vehicule-electrique-60cm.svg",
            "stationnement",
            "118-2",
            "Pictogramme des places de recharge des véhicules électriques (0,60 × 0,30 m)",
            "IISR 7e partie, art. 118-2 § C (p. 48)",
            ["peinture", "thermocolle_prefabrique"],
            lambda: construire_vehicule_electrique(),
        ),
        (
            "marquage/stationnement/livraison-periodique.svg",
            "stationnement",
            "118-2",
            "Emplacement de livraison réservé de manière périodique (dimensions indicatives)",
            "IISR 7e partie, art. 118-2 § C (p. 48-49), fig. 1",
            ["peinture", "enduit_a_chaud"],
            lambda: construire_livraison(False),
        ),
        (
            "marquage/stationnement/livraison-permanente.svg",
            "stationnement",
            "118-2",
            "Emplacement de livraison réservé de manière permanente (dimensions indicatives)",
            "IISR 7e partie, art. 118-2 § C (p. 49), fig. 3",
            ["peinture", "enduit_a_chaud"],
            lambda: construire_livraison(True),
        ),
        (
            "marquage/stationnement/places-perpendiculaires.svg",
            "stationnement",
            "118-2",
            "Trois places perpendiculaires (dimensions indicatives)",
            "IISR 7e partie, art. 118-2 § A (p. 46)",
            ["peinture", "enduit_a_chaud"],
            lambda: construire_places("perpendiculaire"),
        ),
        (
            "marquage/stationnement/places-en-epi.svg",
            "stationnement",
            "118-2",
            "Trois places en épi à 60° (dimensions indicatives)",
            "IISR 7e partie, art. 118-2 § A (p. 46)",
            ["peinture", "enduit_a_chaud"],
            lambda: construire_places("epi"),
        ),
        (
            "marquage/stationnement/places-longitudinales.svg",
            "stationnement",
            "118-2",
            "Trois places longitudinales (dimensions indicatives)",
            "IISR 7e partie, art. 118-2 § A (p. 46)",
            ["peinture", "enduit_a_chaud"],
            lambda: construire_places("longitudinal"),
        ),
        (
            "marquage/stationnement/arret-genant-continue-2u-u6.svg",
            "stationnement",
            "118-2",
            "Ligne jaune continue d'arrêt gênant ou très gênant (module 5,00 m, largeur 2u = 12 cm)",
            "IISR 7e partie, art. 118-2 § B (p. 47)",
            ["peinture"],
            lambda: construire_ligne_jaune(True),
        ),
        (
            "marquage/stationnement/stationnement-genant-Tp2-2u-u6.svg",
            "stationnement",
            "118-2",
            "Ligne jaune T'2 de stationnement gênant ou très gênant (0,50 / 0,50 m, largeur 2u = 12 cm)",
            "IISR 7e partie, art. 118-2 § B (p. 47)",
            ["peinture"],
            lambda: construire_ligne_jaune(False),
        ),
        # Autobus, surlargeur et itinéraire cyclable numéroté
        (
            "marquage/speciaux/zigzag-arret-autobus.svg",
            "speciaux",
            "118-3",
            "Ligne jaune zigzag d'arrêt d'autobus (15,00 m, largeur 2u = 12 cm)",
            "IISR 7e partie, art. 118-3 § C (p. 51)",
            ["peinture", "enduit_a_chaud"],
            construire_zigzag_bus,
        ),
        (
            "marquage/speciaux/damier-voie-bus.svg",
            "speciaux",
            "118-3",
            "Damier d'une voie de bus dans un carrefour (carrés de 1,00 m)",
            "IISR 7e partie, art. 118-3 § D (p. 51-52)",
            ["peinture", "enduit_a_chaud"],
            construire_damier_bus,
        ),
        (
            "marquage/speciaux/surlargeur-accotement-droit.svg",
            "speciaux",
            "118-14",
            "Série de trois bandes de surlargeur d'accotement (1,12 m tous les 4,12 m, profondeur indicative)",
            "IISR 7e partie, art. 118-14 (p. 56-57)",
            ["peinture", "enduit_a_chaud"],
            construire_surlargeur,
        ),
        (
            "marquage/figurines/D1-doubles-chevrons-numero.svg",
            "figurines",
            "D.1",
            "Doubles chevrons complétés par un numéro d'itinéraire cyclable (exemple : 54)",
            "IISR 7e partie, art. 118-1 § C (p. 45) et annexe D.1 (p. 68)",
            ["peinture", "thermocolle_prefabrique"],
            construire_doubles_chevrons_numero,
        ),
        # Marques sans figure, d'après le texte
        (
            "marquage/speciaux/voie-de-detresse-damier.svg",
            "speciaux",
            "118-10",
            "Damier rouge et blanc de voie de détresse (cases de 1,50 × 3,00 m)",
            "IISR 7e partie, art. 118-10 (p. 55-56)",
            ["peinture"],
            lambda: construire_voie_detresse(),
        ),
        (
            "marquage/speciaux/coussin-3-triangles.svg",
            "speciaux",
            "118-9 B",
            "Triangles de coussin (3 × base 0,50 m × hauteur 1,50 m, hauteur à adapter à la rampe)",
            "IISR 7e partie, art. 118-9 § B (p. 55)",
            ["thermocolle_prefabrique", "enduit_a_froid"],
            lambda: construire_triangles(3, 50.0, 150.0),
        ),
        (
            "marquage/speciaux/plateau-triangles-3m50.svg",
            "speciaux",
            "118-9 B",
            "Triangles de plateau sur 3,50 m de large (5 × base 0,70 m × hauteur 2,00 m, hauteur à adapter à la rampe)",
            "IISR 7e partie, art. 118-9 § B (p. 55)",
            ["thermocolle_prefabrique", "enduit_a_froid"],
            lambda: construire_triangles(5, 70.0, 200.0),
        ),
        (
            "marquage/speciaux/point-de-repere.svg",
            "speciaux",
            "118-12",
            "Rectangle de point de repère (0,50 × 0,30 m)",
            "IISR 7e partie, art. 118-12 (p. 56)",
            ["peinture", "thermocolle_prefabrique"],
            lambda: construire_point_repere(),
        ),
        (
            "marquage/speciaux/poste-appel-urgence.svg",
            "speciaux",
            "118-11",
            "Jalonnement de poste d'appel d'urgence (0,50 × 1,00 m, composition indicative)",
            "IISR 7e partie, art. 118-11 (p. 56)",
            ["peinture", "thermocolle_prefabrique"],
            lambda: construire_poste_appel(),
        ),
        (
            "marquage/figurines/D1-velo-encadre-barre.svg",
            "figurines",
            "118-1 C",
            "Fin de bande ou de piste cyclable : figurine encadrée barrée (dimensions indicatives)",
            "IISR 7e partie, art. 118-1 § C (p. 45)",
            ["peinture", "thermocolle_prefabrique"],
            lambda: construire_velo_encadre_barre(),
        ),
        (
            "marquage/priorite/cycles-cedez-le-passage-1m50.svg",
            "priorite",
            "118-1 C",
            "Ligne de cédez-le-passage pour cycles (3 traits 25/25 × 25 cm)",
            "IISR 7e partie, art. 118-1 § C (p. 45)",
            ["peinture", "thermocolle_prefabrique"],
            lambda: construire_ligne_cedez_le_passage(3, 25.0),
        ),
        (
            "marquage/priorite/cycles-stop-1m50.svg",
            "priorite",
            "118-1 C",
            "Ligne de stop pour cycles (1,50 m × 25 cm)",
            "IISR 7e partie, art. 118-1 § C (p. 45)",
            ["peinture", "thermocolle_prefabrique"],
            lambda: (_rect(0, 0, 150.0, 25.0), 150.0, 25.0),
        ),
        (
            "marquage/fleches/cycles-tout-droit.svg",
            "fleches",
            "118-1 C",
            "Flèche tout droit pour cycles (B.2 réduite de moitié)",
            "IISR 7e partie, art. 118-1 § C (p. 45)",
            ["peinture", "thermocolle_prefabrique"],
            lambda: construire_fleche_b2_droit(0.5),
        ),
        (
            "marquage/fleches/cycles-tourne-a-droite.svg",
            "fleches",
            "118-1 C",
            "Flèche tourne-à-droite pour cycles (B.2 réduite de moitié)",
            "IISR 7e partie, art. 118-1 § C (p. 45)",
            ["peinture", "thermocolle_prefabrique"],
            lambda: construire_fleche_b2_tourne(False, 0.5),
        ),
        (
            "marquage/fleches/cycles-tourne-a-gauche.svg",
            "fleches",
            "118-1 C",
            "Flèche tourne-à-gauche pour cycles (B.2 réduite de moitié)",
            "IISR 7e partie, art. 118-1 § C (p. 45)",
            ["peinture", "thermocolle_prefabrique"],
            lambda: construire_fleche_b2_tourne(True, 0.5),
        ),
        (
            "marquage/fleches/cycles-direct-et-droite.svg",
            "fleches",
            "118-1 C",
            "Flèche tout droit et à droite pour cycles (B.3 réduite de moitié)",
            "IISR 7e partie, art. 118-1 § C (p. 45)",
            ["peinture", "thermocolle_prefabrique"],
            lambda: construire_fleche_b3(False, 0.5),
        ),
        (
            "marquage/fleches/cycles-direct-et-gauche.svg",
            "fleches",
            "118-1 C",
            "Flèche tout droit et à gauche pour cycles (B.3 réduite de moitié)",
            "IISR 7e partie, art. 118-1 § C (p. 45)",
            ["peinture", "thermocolle_prefabrique"],
            lambda: construire_fleche_b3(True, 0.5),
        ),
        (
            "marquage/speciaux/traversee-cyclable-bandes.svg",
            "speciaux",
            "118-1 C",
            "Bandes de traversée cyclable (9 bandes de 0,25 m espacées de 0,40 m, longueur de 1,25 m indicative)",
            "IISR 7e partie, art. 118-1 § C (p. 45) et art. 118 (p. 44)",
            ["peinture", "thermocolle_prefabrique"],
            construire_traversee_cyclable,
        ),
    ]

    entrees = []
    for rel, categorie, code_annexe, designation, source, materiaux, constructeur in elements:
        chemin = RACINE / rel
        chemin.parent.mkdir(parents=True, exist_ok=True)
        corps, w_cm, h_cm = constructeur()
        svg = _emballer_svg(corps, w_cm, h_cm, designation, f"Source : {source}. Unité : 1 unité SVG = 1 cm.")
        chemin.write_text(svg, encoding="utf-8")
        entrees.append(
            {
                "chemin": rel,
                "categorie": categorie,
                "code_annexe": code_annexe,
                "designation": designation,
                "largeur_m": round(w_cm / 100.0, 3),
                "hauteur_m": round(h_cm / 100.0, 3),
                "source_iisr": source,
                "materiaux_recommandes": materiaux,
                "sha256": _sha256(chemin),
            }
        )

    catalogue = {
        "description": "Catalogue des motifs vectoriels de marquage au sol (IISR 7e partie), à l'échelle réelle (1 unité SVG = 1 cm).",
        "source_principale": SOURCE_IISR7,
        "unite": "1 unité SVG = 1 cm",
        "sens_circulation": "vers le haut (-y)",
        "materiaux_reference": "donnees/materiaux-marquage.json",
        "nombre_motifs": len(entrees),
        "motifs": entrees,
    }
    chemin_cat = RACINE / "donnees" / "catalogue-marquage.json"
    chemin_cat.write_text(json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[Marquage] {len(entrees)} motifs SVG générés et catalogués dans donnees/catalogue-marquage.json.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Générateur de motifs de marquage au sol IISR 7e partie.")
    sub = parser.add_subparsers(dest="commande", required=True)

    sub.add_parser("lot", help="Régénère tous les motifs de marquage/ et donnees/catalogue-marquage.json.")

    p_fleche = sub.add_parser("fleche", help="Génère une flèche B.1, B.2 ou B.3.")
    p_fleche.add_argument(
        "--type",
        required=True,
        choices=["B1-droite", "B1-gauche", "B2-droit", "B2-droite", "B2-gauche", "B3-droit-droite", "B3-droit-gauche"],
    )
    p_fleche.add_argument("--autoroute", action="store_true", help="Applique l'homothétie 4/3 (B.2/B.3).")
    p_fleche.add_argument("--aspect", choices=["brut", "peinture", "thermocolle"], default="brut")
    p_fleche.add_argument("-o", "--sortie", required=True)

    p_insc = sub.add_parser("inscription", help="Génère une inscription au sol vectorisée (7R ou 7U).")
    p_insc.add_argument("--texte", required=True)
    p_insc.add_argument("--police", choices=["7R", "7U"], default="7R")
    p_insc.add_argument("--hauteur-m", type=float, default=None)
    p_insc.add_argument("--aspect", choices=["brut", "peinture", "thermocolle"], default="brut")
    p_insc.add_argument("-o", "--sortie", required=True)

    p_ligne = sub.add_parser("ligne", help="Génère un module répétable de ligne longitudinale (T1..T4, continue, mixte).")
    p_ligne.add_argument(
        "--type",
        required=True,
        choices=["T1", "T'1", "T2", "T'2", "T3", "T'3", "T4", "continue", "mixte-T1", "mixte-T3"],
    )
    p_ligne.add_argument("--u-cm", type=float, default=6.0, help="Largeur unité u en cm (3, 5, 6 ou 7,5).")
    p_ligne.add_argument("--mult-u", type=float, default=2.0, help="Multiplicateur de largeur (2, 3 ou 5).")
    p_ligne.add_argument("--periodes", type=int, default=1, help="Nombre de périodes à générer.")
    p_ligne.add_argument("--longueur-m", type=float, default=13.0, help="Longueur en m (pour --type continue).")
    p_ligne.add_argument("--discontinue-gauche", action="store_true", help="Pour les lignes mixtes : discontinue à gauche.")
    p_ligne.add_argument("--aspect", choices=["brut", "peinture", "thermocolle"], default="brut")
    p_ligne.add_argument("-o", "--sortie", required=True)

    args = parser.parse_args()
    if args.commande == "lot":
        return generer_lot()

    if args.commande == "ligne":
        if args.type.startswith("mixte-"):
            mod_disc = args.type.split("-", 1)[1]
            corps, w, h = construire_ligne_mixte(
                mod_disc, args.mult_u, args.u_cm, 2.0, args.periodes, args.discontinue_gauche
            )
            titre = f"Ligne mixte continue + {mod_disc} ({_fmt(args.mult_u)}u, u={_fmt(args.u_cm)} cm)"
        else:
            corps, w, h = construire_ligne_longitudinale(
                args.type, args.mult_u, args.u_cm, args.periodes, args.longueur_m * 100.0
            )
            titre = f"Ligne {args.type} ({_fmt(args.mult_u)}u, u={_fmt(args.u_cm)} cm)"
        svg = _emballer_svg(corps, w, h, titre, f"IISR 7e partie, art. 113-1/113-2 (aspect : {args.aspect}).", aspect=args.aspect)
        Path(args.sortie).write_text(svg, encoding="utf-8")
        print(f"Écrit : {args.sortie} ({_fmt(w)}×{_fmt(h)} cm, aspect={args.aspect})")
        return 0

    if args.commande == "fleche":
        echelle = (4.0 / 3.0) if (args.autoroute and args.type.startswith(("B2", "B3"))) else 1.0
        table = {
            "B1-droite": lambda: construire_fleche_b1(False, echelle),
            "B1-gauche": lambda: construire_fleche_b1(True, echelle),
            "B2-droit": lambda: construire_fleche_b2_droit(echelle),
            "B2-droite": lambda: construire_fleche_b2_tourne(False, echelle),
            "B2-gauche": lambda: construire_fleche_b2_tourne(True, echelle),
            "B3-droit-droite": lambda: construire_fleche_b3(False, echelle),
            "B3-droit-gauche": lambda: construire_fleche_b3(True, echelle),
        }
        corps, w, h = table[args.type]()
        svg = _emballer_svg(corps, w, h, f"Flèche {args.type}", f"IISR 7e partie (aspect : {args.aspect}).", aspect=args.aspect)
        Path(args.sortie).write_text(svg, encoding="utf-8")
        print(f"Écrit : {args.sortie} ({_fmt(w)}×{_fmt(h)} cm, aspect={args.aspect})")
        return 0

    hauteur = args.hauteur_m if args.hauteur_m is not None else (4.0 if args.police == "7R" else 1.5)
    corps, w, h = construire_inscription(args.texte, args.police, hauteur)
    svg = _emballer_svg(
        corps,
        w,
        h,
        f"Inscription {args.texte.upper()}",
        f"Typoroute88-{args.police}, hauteur {hauteur:.2f} m (aspect : {args.aspect}).",
        aspect=args.aspect,
    )
    Path(args.sortie).write_text(svg, encoding="utf-8")
    print(f"Écrit : {args.sortie} ({_fmt(w)}×{_fmt(h)} cm, aspect={args.aspect})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
