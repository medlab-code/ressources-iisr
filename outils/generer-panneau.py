#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Génère des panneaux et panonceaux routiers français (IISR) en SVG vectoriel pur.

Les textes sont composés avec la police libre `Typoroute2002-L1_100.ttf` puis
entièrement vectorisés en balises `<path>` (aucune dépendance de police à l'affichage).
Les dimensions physiques des SVG respectent l'échelle 1:5 des fichiers du Cerema
(gamme normale par défaut).

Dépendances :
- Python 3 et `fontTools` (`/usr/bin/python3` si installé via `python3-fonttools`).
- Optionnel : `hb-shape` (paquet `libharfbuzz-bin`) pour le crénage OpenType exact
  (`kern`, `calt`) ; repli automatique sur les tables `cmap`/`hmtx` si absent.

Exemples :
    /usr/bin/python3 outils/generer-panneau.py lot-defaut
    /usr/bin/python3 outils/generer-panneau.py b14 80 -o B14_80.svg
    /usr/bin/python3 outils/generer-panneau.py b33 80 -o B33_80.svg
    /usr/bin/python3 outils/generer-panneau.py m1 "150 m" -o M1_150m.svg
    /usr/bin/python3 outils/generer-panneau.py m2 "500 m" -o M2_500m.svg
    /usr/bin/python3 outils/generer-panneau.py m9z "CÉDEZ LE\nPASSAGE" -o M9z.svg
    /usr/bin/python3 outils/generer-panneau.py eb10 "DIJON" -o EB10_DIJON.svg
    /usr/bin/python3 outils/generer-panneau.py eb20 "DIJON" -o EB20_DIJON.svg
    /usr/bin/python3 outils/generer-panneau.py ab3a-seul -o AB3a-seul.svg
    /usr/bin/python3 outils/generer-panneau.py j17 -o J17.svg
    /usr/bin/python3 outils/generer-panneau.py ideogramme ID16c -o ID16c.svg
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

from chevrons_kr44 import CHEVRONS_KR44
from direction_iisr.eb import TailleInsuffisante, generer_eb as generer_eb_direction
from feux import FEUX
from ideogrammes_complementaires import IDEOGRAMMES
from peage_flux_libre import PEAGE_FLUX_LIBRE
from signaux_2026 import SIGNAUX_2026
from signaux_complementaires import AVEC_TYPOROUTE, SIGNAUX as SIGNAUX_PERMANENTS
from signaux_dynamiques import DYNAMIQUES
from signaux_securite import SIGNAUX_SECURITE
from tableaux_dynamiques import TABLEAUX

RACINE = Path(__file__).resolve().parent.parent
POLICE_L1 = RACINE / "polices" / "typoroute" / "ttf" / "Typoroute2002-L1_100.ttf"
SOURCE_AB3A = RACINE / "signaux" / "intersections-priorite" / "AB3a.svg"

# Facteur d'échelle interne des SVG Cerema : 100 unités SVG = 1 mm sur le SVG = 5 mm réels.
UNITES_PAR_MM_REEL = 20.0
MM_REEL_PAR_MM_SVG = 5.0

# Palette Cerema d'origine (même convention que `signaux/`).
BLANC = "#fefefe"
ROUGE = "#ff0000"
ROUGE_TRAIT = "#e30016"
NOIR = "#000000"
CONTOUR = "#1b1918"

# Dimensions réglementaires autorisées (longueur × hauteur en mm réels) :
# IISR 1re partie, art. 9-1 § D, p. 22.
TAILLES_PANONCEAUX_MM = (
    (350, 150), (500, 150),
    (500, 200), (700, 200),
    (350, 250), (900, 250),
    (500, 300), (1000, 300),
    (350, 350), (500, 350), (700, 350),
    (1200, 400),
    (500, 500), (900, 500), (1500, 500),
    (1000, 600), (1200, 600),
    (700, 700),
)

# Hauteurs de base essayées pour un EB10/EB20 de taille imposée, de la plus grande à la plus petite.
HAUTEURS_BASE_EB_MM = (400.0, 320.0, 250.0, 200.0, 160.0, 125.0, 100.0, 80.0, 62.5, 50.0)

# Chemin exact de la flèche verticale du panonceau d'étendue (extrait de M2_ex1.svg).
# Dimensions d'origine : largeur 1656, hauteur 3032, centrée horizontalement sur 0.
FLECHE_M2_ORIG_H = 3032.0
FLECHE_M2_D = "M 0,0 L 828,836 H 288 V 3032 H -288 V 836 H -828 Z"

COULEUR_RE = re.compile(r"#[0-9a-fA-F]{6}")
UNITE_MOTS = {"m", "km", "t", "h", "min", "mn", "s"}


def normaliser_texte_l1(texte: str, conserver_unites: bool = True) -> str:
    """Prépare un texte pour Typoroute L1 (apostrophe typographique, casse des unités)."""
    texte = texte.replace("'", "’")
    if not conserver_unites:
        return texte.upper()
    lignes_norm: list[str] = []
    for ligne in texte.splitlines():
        morceaux = re.split(r"(\s+)", ligne)
        out: list[str] = []
        precedent_chiffre = False
        for m in morceaux:
            if not m:
                continue
            if m.isspace():
                out.append(m)
                continue
            if m.lower() in UNITE_MOTS and precedent_chiffre:
                out.append(m.lower())
                precedent_chiffre = False
            else:
                out.append(m.upper())
                precedent_chiffre = any(c.isdigit() for c in m)
        lignes_norm.append("".join(out))
    return "\n".join(lignes_norm)


def _shaper_texte(font: TTFont, chemin_police: Path, ligne: str) -> list[tuple[str, float, float, float]]:
    """Retourne [(nom_glyphe, x_pos, y_pos, avance)] en unités de police."""
    hb_shape = shutil.which("hb-shape")
    ordre_glyphes = font.getGlyphOrder()
    if hb_shape:
        proc = subprocess.run(
            [
                hb_shape,
                "--features=+kern,+calt",
                "--output-format=json",
                str(chemin_police),
                f"--text={ligne}",  # un texte commençant par « - » n'est pas une option
            ],
            capture_output=True,
            text=True,
            check=True,
        )
        items = json.loads(proc.stdout)
        resultat: list[tuple[str, float, float, float]] = []
        x = 0.0
        for it in items:
            gid = it["g"]
            nom = ordre_glyphes[gid] if isinstance(gid, int) else str(gid)
            ax = float(it.get("ax", 0))
            dx = float(it.get("dx", 0))
            dy = float(it.get("dy", 0))
            resultat.append((nom, x + dx, dy, ax))
            x += ax
        return resultat

    # Repli sans HarfBuzz (sans crénage OpenType).
    cmap = font.getBestCmap()
    hmtx = font["hmtx"]
    resultat = []
    x = 0.0
    for ch in ligne:
        nom = cmap.get(ord(ch))
        if nom is None:
            raise ValueError(f"Caractère non pris en charge par Typoroute L1 : {ch!r}")
        ax = float(hmtx[nom][0])
        resultat.append((nom, x, 0.0, ax))
        x += ax
    return resultat


def vectoriser_ligne(
    font: TTFont,
    chemin_police: Path,
    ligne: str,
    hauteur_capitale_unites: float,
) -> tuple[str, tuple[float, float, float, float]]:
    """Vectorise une ligne de texte en chemin SVG (axe Y inversé) et retourne (d, bbox)."""
    glyph_set = font.getGlyphSet()
    cap_height = float(getattr(font["OS/2"], "sCapHeight", 0) or round(font["head"].unitsPerEm * 0.7))
    echelle = hauteur_capitale_unites / cap_height

    glyphes = _shaper_texte(font, chemin_police, ligne)
    svg_pen = SVGPathPen(glyph_set)
    bounds_pen = BoundsPen(glyph_set)

    for nom, x_pos, y_pos, _ in glyphes:
        if nom not in glyph_set:
            continue
        mat = (echelle, 0.0, 0.0, -echelle, x_pos * echelle, -y_pos * echelle)
        glyph_set[nom].draw(TransformPen(svg_pen, mat))
        glyph_set[nom].draw(TransformPen(bounds_pen, mat))

    d = svg_pen.getCommands()
    if not d or bounds_pen.bounds is None:
        raise ValueError(f"Impossible de vectoriser la ligne vide ou sans contour : {ligne!r}")
    return d, bounds_pen.bounds


def centrer_texte_multiligne(
    font: TTFont,
    chemin_police: Path,
    texte: str,
    hauteur_capitale: float,
    centre_x: float,
    centre_y: float,
    interligne_ratio: float = 1.48,
    fill: str = NOIR,
    stroke: str | None = None,
    stroke_width: float = 0.0,
) -> tuple[list[str], float, float]:
    """Génère les balises `<path>` centrées optiquement sur (centre_x, centre_y)."""
    lignes = [l for l in texte.splitlines() if l.strip()]
    if not lignes:
        raise ValueError("Texte vide.")

    vecteurs = [vectoriser_ligne(font, chemin_police, l, hauteur_capitale) for l in lignes]
    pas = hauteur_capitale * interligne_ratio
    hauteur_totale = pas * (len(lignes) - 1) + hauteur_capitale
    largeur_max = max(bb[2] - bb[0] for _, bb in vecteurs)

    premiere_ligne_centre_y = centre_y - hauteur_totale / 2.0 + hauteur_capitale / 2.0
    balises: list[str] = []
    for idx, (d, (xmin, ymin, xmax, ymax)) in enumerate(vecteurs):
        cx = (xmin + xmax) / 2.0
        # Centrage sur la hauteur de capitale (0..hauteur_capitale en Y inversé => -hauteur_capitale..0).
        cy = -hauteur_capitale / 2.0
        tx = centre_x - cx
        ty = premiere_ligne_centre_y + idx * pas - cy
        attrs = [
            f'fill="{fill}"',
            f'stroke="{stroke}"' if stroke else 'stroke="none"',
        ]
        if stroke and stroke_width > 0:
            attrs.append(f'stroke-width="{stroke_width:.1f}"')
            attrs.append('stroke-linejoin="round"')
        balises.append(
            f'  <path {" ".join(attrs)} transform="translate({tx:.1f},{ty:.1f})" d="{d}" />'
        )
    return balises, largeur_max, hauteur_totale


def chemin_cercle(cx: float, cy: float, r: float) -> str:
    """Construit un chemin SVG fermé décrivant un cercle parfait par deux arcs."""
    return (
        f"M {cx:.1f},{cy - r:.1f} "
        f"A {r:.1f},{r:.1f} 0 1 1 {cx:.1f},{cy + r:.1f} "
        f"A {r:.1f},{r:.1f} 0 1 1 {cx:.1f},{cy - r:.1f} Z"
    )


def chemin_rect_arrondi(x: float, y: float, w: float, h: float, r: float) -> str:
    """Construit un chemin SVG fermé décrivant un rectangle à coins arrondis."""
    r = min(r, w / 2.0, h / 2.0)
    return (
        f"M {x + r:.1f},{y:.1f} "
        f"H {x + w - r:.1f} "
        f"A {r:.1f},{r:.1f} 0 0 1 {x + w:.1f},{y + r:.1f} "
        f"V {y + h - r:.1f} "
        f"A {r:.1f},{r:.1f} 0 0 1 {x + w - r:.1f},{y + h:.1f} "
        f"H {x + r:.1f} "
        f"A {r:.1f},{r:.1f} 0 0 1 {x:.1f},{y + h - r:.1f} "
        f"V {y + r:.1f} "
        f"A {r:.1f},{r:.1f} 0 0 1 {x + r:.1f},{y:.1f} Z"
    )


def chemin_bande_diagonale_dans_cercle(
    cx: float,
    cy: float,
    r: float,
    demi_largeur: float,
) -> str:
    """Construit une bande oblique à 45° (bas-gauche → haut-droite) coupée au cercle `r`."""
    # Vecteur le long de la bande (bas-gauche -> haut-droite) : u = (1, -1)/sqrt(2)
    # Vecteur perpendiculaire (haut-gauche -> bas-droite) : n = (1, 1)/sqrt(2)
    inv = 1.0 / math.sqrt(2.0)
    t = math.sqrt(max(r * r - demi_largeur * demi_largeur, 0.0))

    def pt(s_along: float, s_perp: float) -> tuple[float, float]:
        return (
            cx + (s_along * inv + s_perp * inv),
            cy + (-s_along * inv + s_perp * inv),
        )

    p1 = pt(-t, -demi_largeur)  # bas-gauche bord supérieur
    p2 = pt(+t, -demi_largeur)  # haut-droite bord supérieur
    p3 = pt(+t, +demi_largeur)  # haut-droite bord inférieur
    p4 = pt(-t, +demi_largeur)  # bas-gauche bord inférieur

    return (
        f"M {p1[0]:.1f},{p1[1]:.1f} "
        f"L {p2[0]:.1f},{p2[1]:.1f} "
        f"A {r:.1f},{r:.1f} 0 0 1 {p3[0]:.1f},{p3[1]:.1f} "
        f"L {p4[0]:.1f},{p4[1]:.1f} "
        f"A {r:.1f},{r:.1f} 0 0 1 {p1[0]:.1f},{p1[1]:.1f} Z"
    )


def assembler_svg(largeur_mm_reel: float, hauteur_mm_reel: float, corps: list[str]) -> str:
    """Assemble un document SVG 1.1 propre à l'échelle 1:5 du Cerema."""
    vw = largeur_mm_reel * UNITES_PAR_MM_REEL
    vh = hauteur_mm_reel * UNITES_PAR_MM_REEL
    w_mm = largeur_mm_reel / MM_REEL_PAR_MM_SVG
    h_mm = hauteur_mm_reel / MM_REEL_PAR_MM_SVG
    return "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            f'<svg xmlns="http://www.w3.org/2000/svg" version="1.1" '
            f'width="{w_mm:g}mm" height="{h_mm:g}mm" '
            f'viewBox="0 0 {vw:g} {vh:g}" preserveAspectRatio="xMidYMid" '
            f'fill-rule="evenodd" stroke-linejoin="round">',
            *corps,
            "</svg>",
            "",
        ]
    )


def generer_b14(font: TTFont, vitesse: str) -> tuple[str, tuple[float, float]]:
    """Génère un panneau de limitation de vitesse B14 (gamme normale, Ø 850 mm)."""
    diametre_mm = 850.0
    cx = cy = diametre_mm * UNITES_PAR_MM_REEL / 2.0  # 8500
    r_ext = 8500.0
    r_rouge = 8100.0
    r_blanc = 5700.0

    nb_car = len(vitesse.strip())
    h_cap = 6500.0 if nb_car <= 2 else 5200.0
    balises_txt, larg_txt, _ = centrer_texte_multiligne(font, POLICE_L1, vitesse.strip(), h_cap, cx, cy, fill=NOIR)
    # Garantir une marge nette à l'intérieur du disque blanc Ø 11400.
    max_larg = 9400.0
    if larg_txt > max_larg:
        h_cap *= max_larg / larg_txt
        balises_txt, _, _ = centrer_texte_multiligne(font, POLICE_L1, vitesse.strip(), h_cap, cx, cy, fill=NOIR)

    corps = [
        f'  <path fill="{BLANC}" stroke="{CONTOUR}" stroke-width="12" d="{chemin_cercle(cx, cy, r_ext)}" />',
        f'  <path fill="{ROUGE}" stroke="{ROUGE_TRAIT}" stroke-width="8" d="{chemin_cercle(cx, cy, r_rouge)}" />',
        f'  <path fill="{BLANC}" stroke="none" d="{chemin_cercle(cx, cy, r_blanc)}" />',
        *balises_txt,
    ]
    return assembler_svg(diametre_mm, diametre_mm, corps), (diametre_mm, diametre_mm)


def generer_b33(font: TTFont, vitesse: str) -> tuple[str, tuple[float, float]]:
    """Génère un panneau de fin de limitation de vitesse B33 (gamme normale, Ø 850 mm)."""
    diametre_mm = 850.0
    cx = cy = diametre_mm * UNITES_PAR_MM_REEL / 2.0  # 8500
    r_ext = 8500.0
    r_int = 8100.0

    nb_car = len(vitesse.strip())
    h_cap = 6350.0 if nb_car <= 2 else 5100.0
    balises_halo, larg_txt, _ = centrer_texte_multiligne(
        font,
        POLICE_L1,
        vitesse.strip(),
        h_cap,
        cx,
        cy,
        fill=BLANC,
        stroke=BLANC,
        stroke_width=460.0,
    )
    max_larg = 9800.0
    if larg_txt > max_larg:
        h_cap *= max_larg / larg_txt
        balises_halo, _, _ = centrer_texte_multiligne(
            font,
            POLICE_L1,
            vitesse.strip(),
            h_cap,
            cx,
            cy,
            fill=BLANC,
            stroke=BLANC,
            stroke_width=460.0,
        )
    balises_txt, _, _ = centrer_texte_multiligne(font, POLICE_L1, vitesse.strip(), h_cap, cx, cy, fill=NOIR)

    corps = [
        f'  <path fill="{NOIR}" stroke="{CONTOUR}" stroke-width="12" d="{chemin_cercle(cx, cy, r_ext)}" />',
        f'  <path fill="{BLANC}" stroke="none" d="{chemin_cercle(cx, cy, r_int)}" />',
        f'  <path fill="{NOIR}" stroke="none" d="{chemin_bande_diagonale_dans_cercle(cx, cy, r_int, 1300.0)}" />',
        *balises_halo,
        *balises_txt,
    ]
    return assembler_svg(diametre_mm, diametre_mm, corps), (diametre_mm, diametre_mm)


def parser_taille(valeur: str | None) -> tuple[float, float] | None:
    if not valeur:
        return None
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*[xX×]\s*(\d+(?:\.\d+)?)\s*", valeur)
    if not m:
        raise ValueError(f"Format de taille invalide : {valeur!r} (attendu : LxH en mm réels, ex. 700x200)")
    return (float(m.group(1)), float(m.group(2)))


def choisir_taille_panonceau(nb_lignes: int, taille_forcee: tuple[float, float] | None) -> tuple[float, float]:
    if taille_forcee is not None:
        return taille_forcee
    if nb_lignes >= 2:
        return (700.0, 350.0)
    return (700.0, 200.0)


def _ajuster_texte_dans_boite(
    font: TTFont,
    texte: str,
    h_cap_cible: float,
    centre_x: float,
    centre_y: float,
    max_w: float,
    max_h: float,
    interligne_ratio: float = 1.45,
) -> list[str]:
    balises, w_txt, h_txt = centrer_texte_multiligne(
        font, POLICE_L1, texte, h_cap_cible, centre_x, centre_y, interligne_ratio=interligne_ratio, fill=NOIR
    )
    ratio = min(1.0, max_w / w_txt if w_txt else 1.0, max_h / h_txt if h_txt else 1.0)
    if ratio < 1.0:
        balises, _, _ = centrer_texte_multiligne(
            font,
            POLICE_L1,
            texte,
            h_cap_cible * ratio,
            centre_x,
            centre_y,
            interligne_ratio=interligne_ratio,
            fill=NOIR,
        )
    return balises


def generer_m1(font: TTFont, distance: str, taille: tuple[float, float] | None = None) -> tuple[str, tuple[float, float]]:
    """Génère un panonceau de distance M1 (défaut 700 × 200 mm)."""
    larg_mm, haut_mm = choisir_taille_panonceau(1, taille)
    vw = larg_mm * UNITES_PAR_MM_REEL
    vh = haut_mm * UNITES_PAR_MM_REEL
    rayon = min(40.0 * UNITES_PAR_MM_REEL, vh * 0.22)
    texte = normaliser_texte_l1(distance.strip())
    balises_txt = _ajuster_texte_dans_boite(
        font,
        texte,
        vh * 0.54,
        vw / 2.0,
        vh / 2.0,
        vw * 0.80,
        vh * 0.62,
    )
    corps = [
        f'  <path fill="{BLANC}" stroke="{CONTOUR}" stroke-width="10" d="{chemin_rect_arrondi(0, 0, vw, vh, rayon)}" />',
        *balises_txt,
    ]
    return assembler_svg(larg_mm, haut_mm, corps), (larg_mm, haut_mm)


def generer_m2(font: TTFont, etendue: str, taille: tuple[float, float] | None = None) -> tuple[str, tuple[float, float]]:
    """Génère un panonceau d'étendue M2 avec deux flèches verticales ↑ (défaut 700 × 200 mm)."""
    larg_mm, haut_mm = choisir_taille_panonceau(1, taille)
    vw = larg_mm * UNITES_PAR_MM_REEL
    vh = haut_mm * UNITES_PAR_MM_REEL
    rayon = min(40.0 * UNITES_PAR_MM_REEL, vh * 0.22)
    texte = normaliser_texte_l1(etendue.strip())

    h_fleche = vh * 0.74
    s_fleche = h_fleche / FLECHE_M2_ORIG_H
    marge_x = vh * 0.28
    y_fleche = (vh - h_fleche) / 2.0
    x_gauche = marge_x
    x_droite = vw - marge_x

    balises_txt = _ajuster_texte_dans_boite(
        font,
        texte,
        vh * 0.50,
        vw / 2.0,
        vh / 2.0,
        vw - 2.0 * (marge_x + 1150.0 * s_fleche + vw * 0.04),
        vh * 0.60,
    )

    corps = [
        f'  <path fill="{BLANC}" stroke="{CONTOUR}" stroke-width="10" d="{chemin_rect_arrondi(0, 0, vw, vh, rayon)}" />',
        f'  <path fill="{NOIR}" stroke="none" transform="translate({x_gauche:.1f},{y_fleche:.1f}) scale({s_fleche:.5f})" d="{FLECHE_M2_D}" />',
        f'  <path fill="{NOIR}" stroke="none" transform="translate({x_droite:.1f},{y_fleche:.1f}) scale({s_fleche:.5f})" d="{FLECHE_M2_D}" />',
        *balises_txt,
    ]
    return assembler_svg(larg_mm, haut_mm, corps), (larg_mm, haut_mm)


def generer_m9z(font: TTFont, texte: str, taille: tuple[float, float] | None = None) -> tuple[str, tuple[float, float]]:
    """Génère un panonceau d'indications diverses M9z (mono ou multi-ligne)."""
    texte_norm = normaliser_texte_l1(texte.replace("\\n", "\n"), conserver_unites=True)
    nb_lignes = len([l for l in texte_norm.splitlines() if l.strip()])
    larg_mm, haut_mm = choisir_taille_panonceau(nb_lignes, taille)
    vw = larg_mm * UNITES_PAR_MM_REEL
    vh = haut_mm * UNITES_PAR_MM_REEL
    rayon = min(40.0 * UNITES_PAR_MM_REEL, vh * 0.20)
    h_cap = vh * (0.50 if nb_lignes == 1 else 0.30)
    balises_txt = _ajuster_texte_dans_boite(
        font,
        texte_norm,
        h_cap,
        vw / 2.0,
        vh / 2.0,
        vw * 0.84,
        vh * 0.72,
        interligne_ratio=1.42,
    )
    corps = [
        f'  <path fill="{BLANC}" stroke="{CONTOUR}" stroke-width="10" d="{chemin_rect_arrondi(0, 0, vw, vh, rayon)}" />',
        *balises_txt,
    ]
    return assembler_svg(larg_mm, haut_mm, corps), (larg_mm, haut_mm)


def generer_eb(
    commune: str,
    est_sortie: bool,
    taille: tuple[float, float] | None = None,
) -> tuple[str, tuple[float, float]]:
    """Génère un panneau d'entrée (EB10) ou de sortie (EB20) d'agglomération.

    Sans `taille` : Hb de 125 mm, dimensions normalisées. Avec `taille` : plus grande Hb qui tient dedans.
    """
    type_iisr = "EB20" if est_sortie else "EB10"
    if taille is None:
        svg, meta = generer_eb_direction(type_iisr, commune, 125.0)
    else:
        for hb_mm in HAUTEURS_BASE_EB_MM:
            try:
                svg, meta = generer_eb_direction(type_iisr, commune, hb_mm, taille_mm=taille)
                break
            except TailleInsuffisante as err:
                refus = err
        else:
            raise ValueError(str(refus)) from None
    larg_mm, haut_mm = meta["dimensions_reelles_mm"]
    return svg, (larg_mm, haut_mm)


def generer_ab3a_seul() -> tuple[str, tuple[float, float]]:
    """Extrait les 6 chemins du triangle inversé depuis `signaux/intersections-priorite/AB3a.svg`."""
    if not SOURCE_AB3A.exists():
        raise FileNotFoundError(f"Source introuvable : {SOURCE_AB3A}")
    root = ET.parse(SOURCE_AB3A).getroot()
    groupe = next((e for e in root if e.tag.endswith("g")), None)
    if groupe is None:
        raise RuntimeError("Groupe principal absent dans AB3a.svg")
    transform = groupe.attrib.get("transform", "")
    chemins = [e for e in groupe if e.tag.endswith("path")]
    # Les 6 premiers chemins (path13 à path18) constituent le triangle AB3a sans le panonceau M9c.
    triangle_paths = chemins[:6]
    if len(triangle_paths) != 6:
        raise RuntimeError(f"Nombre inattendu de chemins dans AB3a.svg : {len(chemins)}")

    corps = [f'  <g transform="{transform}">']
    for p in triangle_paths:
        fill = p.attrib.get("fill", "none")
        stroke = p.attrib.get("stroke", "none")
        sw = p.attrib.get("stroke-width")
        slj = p.attrib.get("stroke-linejoin")
        d = p.attrib["d"]
        attrs = [f'fill="{fill}"', f'stroke="{stroke}"']
        if sw:
            attrs.append(f'stroke-width="{sw}"')
        if slj:
            attrs.append(f'stroke-linejoin="{slj}"')
        corps.append(f'    <path {" ".join(attrs)} d="{d}" />')
    corps.append("  </g>")

    svg = "\n".join(
        [
            '<?xml version="1.0" encoding="UTF-8"?>',
            '<svg xmlns="http://www.w3.org/2000/svg" version="1.1" '
            'width="185.18297mm" height="163.08mm" viewBox="0 0 18518.297 16308" '
            'preserveAspectRatio="xMidYMid" fill-rule="evenodd" stroke-width="28.222" stroke-linejoin="round">',
            *corps,
            "</svg>",
            "",
        ]
    )
    # Triangle gamme normale : côté nominal 1 000 mm, hors-tout ≈ 926 × 815 mm (à l'échelle 1:5).
    return svg, (925.915, 815.4)


# Couleurs relevées sur la figure officielle J17 (annexe de l'arrêté du 24/11/1967, p. 47).
J17_DESSUS = "#d6d5d5"
J17_FLANC = "#929292"
J17_FEU = "#ee220c"
J17_FEU_ARRIERE = "#df8d84"


def _feu_j17(cx: float, cy: float, pente: float, couleur: str) -> str:
    """Feu du plot J17 : carré très arrondi, incliné verticalement pour suivre le flanc."""

    def pt(dx: float, dy: float) -> str:
        return f"{cx + dx:g},{cy + dy + pente * dx:.2f}"

    d = (
        f"M {pt(-5.5, -9.5)} L {pt(5.5, -9.5)} "
        f"C {pt(9, -9.5)} {pt(11.5, -5)} {pt(11.5, 0)} "
        f"C {pt(11.5, 5)} {pt(9, 9.5)} {pt(5.5, 9.5)} "
        f"L {pt(-5.5, 9.5)} "
        f"C {pt(-9, 9.5)} {pt(-11.5, 5)} {pt(-11.5, 0)} "
        f"C {pt(-11.5, -5)} {pt(-9, -9.5)} {pt(-5.5, -9.5)} Z"
    )
    return f'    <path fill="{couleur}" d="{d}" />'


def generer_j17() -> tuple[str, tuple[float, float]]:
    """Balise J17 (plot lumineux) : redessin en vue 3/4 d'après la figure officielle.

    Le Cerema ne fournit pas ce SVG. La vue en perspective n'est pas à l'échelle
    (hauteur réglementaire de 20 mm au plus) ; la largeur retenue, 150 mm, correspond
    à un trait T1 de largeur 2u avec u = 7,5 cm (diamètre maximal du plot).
    """
    # Coordonnées du dessin : grille 152 × 89 de la figure officielle.
    larg_dessin, haut_dessin = 152.0, 89.0
    larg_mm = 150.0
    haut_mm = larg_mm * haut_dessin / larg_dessin
    echelle = larg_mm * UNITES_PAR_MM_REEL / larg_dessin

    corps = [
        f'  <g transform="scale({echelle:.6f})">',
        # Flanc puis face supérieure.
        f'    <path fill="{J17_FLANC}" d="M 0,32 L 0,57 A 76,32 0 0 0 152,57 L 152,32 Z" />',
        f'    <ellipse fill="{J17_DESSUS}" cx="76" cy="32" rx="76" ry="32" />',
        # Arête arrière du dessous, vue par transparence.
        f'    <path fill="none" stroke="{J17_FLANC}" stroke-width="0.8" stroke-dasharray="1.8 1.8" '
        f'd="M 6.5,43.2 A 76,32 0 0 1 145.5,43.2" />',
        # Feux arrière (par transparence) puis feux avant.
        _feu_j17(47.8, 15.5, -0.17, J17_FEU_ARRIERE),
        _feu_j17(77.2, 12.8, 0.0, J17_FEU_ARRIERE),
        _feu_j17(107.8, 16.0, 0.17, J17_FEU_ARRIERE),
        _feu_j17(46.3, 73.8, 0.17, J17_FEU),
        _feu_j17(77.2, 76.2, 0.0, J17_FEU),
        _feu_j17(108.0, 73.8, -0.17, J17_FEU),
        "  </g>",
    ]
    return assembler_svg(larg_mm, haut_mm, corps), (larg_mm, haut_mm)


def generer_ideogramme(code: str) -> tuple[str, tuple[float, float]]:
    """Idéogramme absent des SVG du Cerema (voir `ideogrammes_complementaires.py`)."""
    cote_mm = 750.0
    return assembler_svg(cote_mm, cote_mm, IDEOGRAMMES[code][0]()), (cote_mm, cote_mm)


SIGNAUX = {**SIGNAUX_PERMANENTS, **SIGNAUX_SECURITE, **FEUX, **DYNAMIQUES, **TABLEAUX, **SIGNAUX_2026, **CHEVRONS_KR44, **PEAGE_FLUX_LIBRE}


def generer_signal(code: str) -> tuple[str, tuple[float, float]]:
    """Signal ou feu absent des SVG du Cerema (modules `signaux_*.py`, `feux.py`, `tableaux_dynamiques.py`, `chevrons_kr44.py`, `peage_flux_libre.py`)."""
    corps, larg_mm, haut_mm = SIGNAUX[code][1]()
    return assembler_svg(larg_mm, haut_mm, corps), (larg_mm, haut_mm)


# Champs de catalogue propres aux signaux redessinés.
METADONNEES_REDESSINS = {
    **{
        code: {
            "source": f"IISR 5e partie, annexe 7 ; {arrete}",
            "licence": "Etalab-2.0",
            "note": f"Composé d'après la figure officielle (SVG non fourni par le Cerema). {note}",
        }
        for code, (_, arrete, note) in IDEOGRAMMES.items()
    },
    **{
        code: {
            "source": f"Annexe de l'arrêté du 24/11/1967 et IISR ; {arrete}",
            "licence": "Etalab-2.0 ; SIL OFL 1.1 (glyphes Typoroute)" if code in AVEC_TYPOROUTE else "Etalab-2.0",
            "note": f"Composé d'après la figure officielle (SVG non fourni par le Cerema). {note}",
        }
        for code, (_, _, arrete, note) in SIGNAUX.items()
    },
    "J17": {
        "source": "Arrêté du 24/11/1967, annexe, p. 47 ; arrêté IOMS2401910A du 15 mars 2024",
        "licence": "Etalab-2.0",
        "note": "Redessin d'après la figure officielle (SVG non fourni par le Cerema) ; vue en perspective, non à l'échelle.",
    },
}


def ecrire_svg(chemin: Path, contenu: str) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(contenu, encoding="utf-8")


def produire_lot_defaut(font: TTFont) -> None:
    """Génère le lot par défaut dans `signaux-generes/` et son catalogue JSON."""
    dossier = RACINE / "signaux-generes"
    catalogue_path = RACINE / "donnees" / "catalogue-signaux-generes.json"

    taches: list[tuple[str, str, str, str, tuple[str, tuple[float, float]]]] = [
        *(
            (code, "ideogrammes", f"signaux-generes/ideogrammes/{code}.svg", f"ideogramme {code}", generer_ideogramme(code))
            for code in IDEOGRAMMES
        ),
        *(
            (code, dossier_signal, f"signaux-generes/{dossier_signal}/{code}.svg", f"signal {code}", generer_signal(code))
            for code, (dossier_signal, *_) in SIGNAUX.items()
        ),
        ("J17", "balises", "signaux-generes/balises/J17.svg", "j17", generer_j17()),
        ("AB3a-seul", "intersections-priorite", "signaux-generes/intersections-priorite/AB3a-seul.svg", "ab3a-seul", generer_ab3a_seul()),
        ("B14_40", "prescription", "signaux-generes/prescription/B14_40.svg", "b14 40", generer_b14(font, "40")),
        ("B14_60", "prescription", "signaux-generes/prescription/B14_60.svg", "b14 60", generer_b14(font, "60")),
        ("B14_80", "prescription", "signaux-generes/prescription/B14_80.svg", "b14 80", generer_b14(font, "80")),
        ("B33_40", "prescription", "signaux-generes/prescription/B33_40.svg", "b33 40", generer_b33(font, "40")),
        ("B33_60", "prescription", "signaux-generes/prescription/B33_60.svg", "b33 60", generer_b33(font, "60")),
        ("B33_80", "prescription", "signaux-generes/prescription/B33_80.svg", "b33 80", generer_b33(font, "80")),
        ("M1_150m", "panonceaux", "signaux-generes/panonceaux/M1_150m.svg", 'm1 "150 m"', generer_m1(font, "150 m")),
        ("M1_200m", "panonceaux", "signaux-generes/panonceaux/M1_200m.svg", 'm1 "200 m"', generer_m1(font, "200 m")),
        ("M1_300m", "panonceaux", "signaux-generes/panonceaux/M1_300m.svg", 'm1 "300 m"', generer_m1(font, "300 m")),
        ("M1_500m", "panonceaux", "signaux-generes/panonceaux/M1_500m.svg", 'm1 "500 m"', generer_m1(font, "500 m")),
        ("M2_500m", "panonceaux", "signaux-generes/panonceaux/M2_500m.svg", 'm2 "500 m"', generer_m2(font, "500 m")),
        ("M2_1000m", "panonceaux", "signaux-generes/panonceaux/M2_1000m.svg", 'm2 "1 000 m"', generer_m2(font, "1 000 m")),
        ("M9z_RAPPEL", "panonceaux", "signaux-generes/panonceaux/M9z_RAPPEL.svg", 'm9z "RAPPEL"', generer_m9z(font, "RAPPEL")),
        ("M9z_CEDEZ_LE_PASSAGE", "panonceaux", "signaux-generes/panonceaux/M9z_CEDEZ_LE_PASSAGE.svg", 'm9z "CÉDEZ LE\\nPASSAGE"', generer_m9z(font, "CÉDEZ LE\nPASSAGE")),
        # Panonceaux du SR3d : inscription fixée par l'arrêté, sans figure officielle ; composés comme un M9z.
        ("M9k1", "panonceaux", "signaux-generes/panonceaux/M9k1.svg", 'm9z "VOIE\\nRÉSERVÉE"', generer_m9z(font, "VOIE\nRÉSERVÉE")),
        ("M9k2", "panonceaux", "signaux-generes/panonceaux/M9k2.svg", 'm9z "VOIES\\nRÉSERVÉES"', generer_m9z(font, "VOIES\nRÉSERVÉES")),
        ("M9l", "panonceaux", "signaux-generes/panonceaux/M9l.svg", 'm9z "BRUIT"', generer_m9z(font, "BRUIT")),
        ("EB10_DIJON", "localisation", "signaux-generes/localisation/EB10_DIJON.svg", 'eb10 "DIJON"', generer_eb("DIJON", False)),
        ("EB20_DIJON", "localisation", "signaux-generes/localisation/EB20_DIJON.svg", 'eb20 "DIJON"', generer_eb("DIJON", True)),
    ]

    if dossier.exists():
        shutil.rmtree(dossier)

    entrees: list[dict] = []
    for code, categorie, rel, cmd, (svg, (larg_reel, haut_reel)) in taches:
        cible = RACINE / rel
        ecrire_svg(cible, svg)
        octets = cible.read_bytes()
        root = ET.fromstring(octets)
        couleurs = sorted(set(c.lower() for c in COULEUR_RE.findall(svg)))
        entrees.append(
            {
                "code": code,
                "categorie": categorie,
                "chemin": rel,
                "largeur_mm_svg": round(larg_reel / MM_REEL_PAR_MM_SVG, 3),
                "hauteur_mm_svg": round(haut_reel / MM_REEL_PAR_MM_SVG, 3),
                "dimensions_reelles_mm": [round(larg_reel, 1), round(haut_reel, 1)],
                "viewbox": root.attrib.get("viewBox"),
                "couleurs": couleurs,
                "commande_generation": cmd,
                "taille_octets": len(octets),
                "sha256": hashlib.sha256(octets).hexdigest(),
                **METADONNEES_REDESSINS.get(code, {}),
            }
        )

    entrees.sort(key=lambda e: e["chemin"])
    catalogue = {
        "description": "Signaux et panonceaux SVG vectoriels générés localement (échelle 1:5 Cerema, textes entièrement vectorisés).",
        "police_source": "polices/typoroute/ttf/Typoroute2002-L1_100.ttf (SIL OFL 1.1)",
        "geometries_reference": "signaux/ (Cerema, Etalab-2.0)",
        "generateur": "outils/generer-panneau.py (GPL-2.0-or-later)",
        "nombre_signaux": len(entrees),
        "signaux": entrees,
    }
    catalogue_path.write_text(json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Lot par défaut généré : {len(entrees)} fichiers dans signaux-generes/.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Génère des panneaux et panonceaux IISR en SVG vectoriel pur.")
    sub = parser.add_subparsers(dest="commande", required=True)

    p_b14 = sub.add_parser("b14", help="Limitation de vitesse B14 (ex. 80).")
    p_b14.add_argument("vitesse")
    p_b14.add_argument("-o", "--sortie", type=Path, required=True)

    p_b33 = sub.add_parser("b33", help="Fin de limitation de vitesse B33 (ex. 80).")
    p_b33.add_argument("vitesse")
    p_b33.add_argument("-o", "--sortie", type=Path, required=True)

    p_m1 = sub.add_parser("m1", help="Panonceau de distance M1.")
    p_m1.add_argument("distance")
    p_m1.add_argument("--taille", help="Dimensions réelles LxH en mm (ex. 700x200).")
    p_m1.add_argument("-o", "--sortie", type=Path, required=True)

    p_m2 = sub.add_parser("m2", help="Panonceau d'étendue M2.")
    p_m2.add_argument("etendue")
    p_m2.add_argument("--taille", help="Dimensions réelles LxH en mm (ex. 700x200).")
    p_m2.add_argument("-o", "--sortie", type=Path, required=True)

    p_m9z = sub.add_parser("m9z", help="Panonceau d'indications diverses M9z.")
    p_m9z.add_argument("texte")
    p_m9z.add_argument("--taille", help="Dimensions réelles LxH en mm (ex. 700x350).")
    p_m9z.add_argument("-o", "--sortie", type=Path, required=True)

    p_eb10 = sub.add_parser("eb10", help="Entrée d'agglomération EB10.")
    p_eb10.add_argument("commune")
    p_eb10.add_argument("--taille", help="Dimensions réelles LxH en mm (ex. 1300x400).")
    p_eb10.add_argument("-o", "--sortie", type=Path, required=True)

    p_eb20 = sub.add_parser("eb20", help="Sortie d'agglomération EB20.")
    p_eb20.add_argument("commune")
    p_eb20.add_argument("--taille", help="Dimensions réelles LxH en mm (ex. 1300x400).")
    p_eb20.add_argument("-o", "--sortie", type=Path, required=True)

    p_ab3a = sub.add_parser("ab3a-seul", help="Triangle AB3a extrait sans son panonceau M9c.")
    p_ab3a.add_argument("-o", "--sortie", type=Path, required=True)

    p_j17 = sub.add_parser("j17", help="Balise J17 (plot lumineux), redessin.")
    p_j17.add_argument("-o", "--sortie", type=Path, required=True)

    p_id = sub.add_parser("ideogramme", help="Idéogramme absent des SVG du Cerema (ex. ID16c).")
    p_id.add_argument("code", choices=sorted(IDEOGRAMMES))
    p_id.add_argument("-o", "--sortie", type=Path, required=True)

    p_signal = sub.add_parser("signal", help="Signal ou feu absent des SVG du Cerema (ex. B56, R11v).")
    p_signal.add_argument("code", choices=sorted(SIGNAUX))
    p_signal.add_argument("-o", "--sortie", type=Path, required=True)

    sub.add_parser("lot-defaut", help="Génère les 230 fichiers du lot par défaut dans signaux-generes/.")

    args = parser.parse_args()
    font = TTFont(str(POLICE_L1))

    if args.commande == "lot-defaut":
        produire_lot_defaut(font)
        return 0
    if args.commande == "b14":
        svg, _ = generer_b14(font, args.vitesse)
    elif args.commande == "b33":
        svg, _ = generer_b33(font, args.vitesse)
    elif args.commande == "m1":
        svg, _ = generer_m1(font, args.distance, parser_taille(args.taille))
    elif args.commande == "m2":
        svg, _ = generer_m2(font, args.etendue, parser_taille(args.taille))
    elif args.commande == "m9z":
        svg, _ = generer_m9z(font, args.texte, parser_taille(args.taille))
    elif args.commande == "eb10":
        svg, _ = generer_eb(args.commune, False, parser_taille(args.taille))
    elif args.commande == "eb20":
        svg, _ = generer_eb(args.commune, True, parser_taille(args.taille))
    elif args.commande == "ab3a-seul":
        svg, _ = generer_ab3a_seul()
    elif args.commande == "j17":
        svg, _ = generer_j17()
    elif args.commande == "ideogramme":
        svg, _ = generer_ideogramme(args.code)
    elif args.commande == "signal":
        svg, _ = generer_signal(args.code)
    else:
        return 2

    ecrire_svg(args.sortie, svg)
    print(f"Généré : {args.sortie}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
