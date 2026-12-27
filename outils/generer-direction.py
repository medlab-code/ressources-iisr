#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Génère des panneaux de signalisation directionnelle français (IISR 5e partie) en SVG pur.

Familles prises en charge :
- Cartouches d'identification de route `E41`, `E42`, `E43`, `E44`, `E45`, `E47`
- Panneaux de position à pointe de flèche `D21a` (avec distance) et `D21b` (sans distance),
  en lame simple ou en ensemble aligné avec cartouche(s) `E40`
- Panneaux de présignalisation courante `D43` (registres superposés et flèches normalisées)
- Panneaux de présignalisation diagrammatique `D42a` (carrefour plan) et `D42b` (giratoire)

Toutes les mentions sont composées avec `Typoroute2002-L1_100.ttf` (fonds clairs) et les
polices provisoires IISR (`L2`, `L4` clair/foncé), puis entièrement vectorisées en `<path>`
(zéro `<text>`). Échelle physique identique aux SVG officiels du Cerema : 1:5
(`20 unités SVG = 1 mm réel`, `1 mm SVG = 5 mm réels`).

Dépendances :
- Python 3 + `fontTools` (`/usr/bin/python3` si installé via `python3-fonttools`)
- `hb-shape` (paquet `libharfbuzz-bin`) recommandé pour le crénage OpenType (`kern`, `calt`)

Exemples :
    /usr/bin/python3 outils/generer-direction.py lot
    /usr/bin/python3 outils/generer-direction.py cartouche "D 974" --hc 100 -o E43_D974.svg
    /usr/bin/python3 outils/generer-direction.py d21 --sens droite --hb 100 \\
        --cartouche "D 974" --lame "vert:BEAUNE:18\\nCHALON S/ SAÔNE:45" \\
        --lame "blanc:NUITS-ST-GEORGES:6" -o D21_D974.svg
    /usr/bin/python3 outils/generer-direction.py d43 --hb 100 \\
        --registre "vert:haut:DIJON" \\
        --registre "blanc:droite:NUITS-ST-GEORGES\\n~Zone artisanale" -o D43.svg
    /usr/bin/python3 outils/generer-direction.py d42b --hb 100 --distance "150 m" \\
        --branche="-90:blanc:[D 970] AUTUN" \\
        --branche "0:vert:[D 974] DIJON" \\
        --branche "90:bleu:~[A 31] LYON" -o D42b.svg
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
import hashlib
import json
import math
from pathlib import Path
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_POLICES_TYPO = RACINE / "polices" / "typoroute" / "ttf"
DOSSIER_POLICES_PROV = RACINE / "polices" / "provisoires-iisr"

CHEMINS_POLICES: dict[str, Path] = {
    "L1": DOSSIER_POLICES_TYPO / "Typoroute2002-L1_100.ttf",
    "L2": DOSSIER_POLICES_PROV / "IISR2002-L2-provisoire.ttf",
    "L4-clair": DOSSIER_POLICES_PROV / "IISR2002-L4-clair-provisoire.ttf",
    "L4-fonce": DOSSIER_POLICES_PROV / "IISR2002-L4-fonce-provisoire.ttf",
}

# Échelle 1:5 Cerema : 100 unités SVG = 1 mm sur le SVG = 5 mm réels.
UNITES_PAR_MM_REEL = 20.0
MM_REEL_PAR_MM_SVG = 5.0

# Couleurs de référence Cerema / Annexe panneaux 2025.
BLANC = "#fefefe"
NOIR = "#000000"
CONTOUR = "#1b1918"
BLEU = "#006ab3"
VERT = "#009035"
JAUNE = "#ffec00"
ROUGE = "#ff0000"
CYAN = "#0099cc"

# Série réglementaire des hauteurs de caractères (IISR 1re partie, art. 11 § C, p. 31).
SERIE_HC_MM: tuple[float, ...] = (
    20.0,
    25.0,
    30.0,
    40.0,
    50.0,
    62.5,
    80.0,
    100.0,
    125.0,
    160.0,
    200.0,
    250.0,
    320.0,
    400.0,
)

# Ordre réglementaire vertical des couleurs (IISR 5e partie, art. 81-1 § C, p. 44).
ORDRE_COULEURS = {"bleu": 0, "vert": 1, "blanc": 2, "jaune": 3}

STYLES_FOND: dict[str, dict[str, object]] = {
    "bleu": {
        "fond": BLEU,
        "listel": BLANC,
        "texte": BLANC,
        "police_droite": "L2",
        "police_italique": "L4-fonce",
        "est_fonce": True,
    },
    "vert": {
        "fond": VERT,
        "listel": BLANC,
        "texte": BLANC,
        "police_droite": "L2",
        "police_italique": "L4-fonce",
        "est_fonce": True,
    },
    "blanc": {
        "fond": BLANC,
        "listel": NOIR,
        "texte": NOIR,
        "police_droite": "L1",
        "police_italique": "L4-clair",
        "est_fonce": False,
    },
    "jaune": {
        "fond": JAUNE,
        "listel": NOIR,
        "texte": NOIR,
        "police_droite": "L1",
        "police_italique": "L4-clair",
        "est_fonce": False,
    },
}

# Types de cartouches (Arrêté du 24/11/1967, art. 5-7 § B, p. 47 ; annexe panneaux p. 38).
STYLES_CARTOUCHE: dict[str, dict[str, object]] = {
    "E41": {"fond": VERT, "texte": BLANC, "listel": None, "police": "L2", "est_fonce": True},
    "E42": {"fond": ROUGE, "texte": BLANC, "listel": None, "police": "L2", "est_fonce": True},
    "E43": {"fond": JAUNE, "texte": NOIR, "listel": None, "police": "L1", "est_fonce": False},
    "E44": {"fond": BLANC, "texte": NOIR, "listel": CONTOUR, "police": "L1", "est_fonce": False},
    "E45": {"fond": VERT, "texte": BLANC, "listel": None, "police": "L2", "est_fonce": True},
    "E47": {"fond": CYAN, "texte": BLANC, "listel": None, "police": "L2", "est_fonce": True},
}

PREFIXE_VERS_CARTOUCHE: dict[str, str] = {
    "E": "E41",
    "A": "E42",
    "N": "E42",
    "T": "E42",
    "D": "E43",
    "C": "E44",
    "V": "E44",
    "R": "E44",
    "F": "E45",
    "M": "E47",
}

UNITE_MOTS = {"m", "km", "t", "h", "min", "mn", "s"}
COULEUR_RE = re.compile(r"#[0-9a-fA-F]{6}")
ENCART_DEBUT_RE = re.compile(r"^\[([^\]]+)\]\s*(.*)$")
ENCART_FIN_RE = re.compile(r"^(.*?)\s*\[([^\]]+)\]$")
SUR_SOUS_RE = re.compile(r"(S/|/S)", re.IGNORECASE)

_CACHE_POLICES: dict[str, tuple[TTFont, Path]] = {}


def charger_police(cle: str) -> tuple[TTFont, Path]:
    """Charge et met en cache une police Typoroute ou provisoire IISR."""
    if cle not in _CACHE_POLICES:
        chemin = CHEMINS_POLICES[cle]
        if not chemin.exists():
            raise FileNotFoundError(f"Police introuvable : {chemin}")
        _CACHE_POLICES[cle] = (TTFont(str(chemin)), chemin)
    return _CACHE_POLICES[cle]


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


def detecter_type_cartouche(numero: str, force: str | None = None) -> str:
    """Détermine le code E41–E47 à partir du numéro de route (ex. « D 974 » → « E43 »)."""
    if force:
        code = force.upper()
        if code not in STYLES_CARTOUCHE:
            raise ValueError(f"Type de cartouche non pris en charge : {force!r}")
        return code
    nettoye = numero.strip().upper()
    if not nettoye:
        raise ValueError("Numéro de route vide.")
    if nettoye[0] in PREFIXE_VERS_CARTOUCHE:
        return PREFIXE_VERS_CARTOUCHE[nettoye[0]]
    raise ValueError(f"Impossible de déduire le type de cartouche pour {numero!r} ; préciser --type.")


def normaliser_texte(texte: str, police: str) -> str:
    """Normalise apostrophes/espaces ; met en majuscules L1/L2 sauf unités après un chiffre."""
    texte = texte.replace("'", "’").replace("\u00a0", " ").replace("\u202f", " ")
    if police in ("L4-clair", "L4-fonce"):
        return texte

    morceaux = re.split(r"(\s+)", texte)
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
    return "".join(out)


def _shaper_morceau(
    font: TTFont,
    chemin_police: Path,
    morceau: str,
    cle_police: str,
) -> list[tuple[str, float, float, float]]:
    """Retourne [(nom_glyphe, x_pos, y_pos, avance)] en unités de police, avec rejet .notdef."""
    if not morceau:
        return []

    cmap = font.getBestCmap() or {}
    for ch in morceau:
        if ord(ch) not in cmap:
            raise ValueError(f"Caractère non pris en charge par {cle_police} : {ch!r} (dans {morceau!r})")

    hb_shape = shutil.which("hb-shape")
    ordre_glyphes = font.getGlyphOrder()
    if hb_shape:
        # Ne pas passer --no-positions=false (option incompatible sur hb-shape Ubuntu).
        proc = subprocess.run(
            [
                hb_shape,
                "--features=+kern,+calt",
                "--output-format=json",
                str(chemin_police),
                morceau,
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
            if nom == ".notdef" or (isinstance(gid, int) and gid == 0):
                raise ValueError(f"Glyphe .notdef produit par {cle_police} pour {morceau!r}.")
            ax = float(it.get("ax", 0))
            dx = float(it.get("dx", 0))
            dy = float(it.get("dy", 0))
            resultat.append((nom, x + dx, dy, ax))
            x += ax
        return resultat

    hmtx = font["hmtx"]
    resultat = []
    x = 0.0
    for ch in morceau:
        nom = cmap[ord(ch)]
        if nom == ".notdef":
            raise ValueError(f"Glyphe .notdef dans {cle_police} pour {ch!r}.")
        ax = float(hmtx[nom][0])
        resultat.append((nom, x, 0.0, ax))
        x += ax
    return resultat


def vectoriser_ligne(
    cle_police: str,
    texte: str,
    hauteur_capitale_u: float,
) -> tuple[str, tuple[float, float, float, float], float]:
    """Vectorise une ligne de texte en chemin SVG (ligne de base y=0, sommet capitale y=-H)."""
    font, chemin = charger_police(cle_police)
    texte_norm = normaliser_texte(texte, cle_police)
    if not texte_norm.strip():
        raise ValueError("Tentative de vectorisation d'un texte vide.")

    glyph_set = font.getGlyphSet()
    hmtx = font["hmtx"]
    cap_height = float(getattr(font["OS/2"], "sCapHeight", 0) or round(font["head"].unitsPerEm * 0.7))
    echelle = hauteur_capitale_u / cap_height

    glyphes: list[tuple[str, float, float, float]] = []
    x_courant = 0.0

    # Dans L2 provisoire, S/ et /S sont stockés en glyphes nommés `sur_symbol` / `sous_symbol`.
    if cle_police == "L2" and SUR_SOUS_RE.search(texte_norm):
        segments = SUR_SOUS_RE.split(texte_norm)
    else:
        segments = [texte_norm]

    for seg in segments:
        if not seg:
            continue
        if cle_police == "L2" and seg.upper() in ("S/", "/S"):
            nom_sym = "sur_symbol" if seg.upper() == "S/" else "sous_symbol"
            if nom_sym not in glyph_set:
                raise ValueError(f"Glyphe spécial absent de {cle_police} : {nom_sym}")
            ax = float(hmtx[nom_sym][0])
            glyphes.append((nom_sym, x_courant, 0.0, ax))
            x_courant += ax
        else:
            for nom, x_pos, y_pos, ax in _shaper_morceau(font, chemin, seg, cle_police):
                glyphes.append((nom, x_courant + x_pos, y_pos, ax))
            if glyphes:
                dernier_morceau = _shaper_morceau(font, chemin, seg, cle_police)
                x_courant += sum(it[3] for it in dernier_morceau)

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
        raise ValueError(f"Aucun contour généré pour {texte!r} ({cle_police}).")
    return d, bounds_pen.bounds, x_courant * echelle


def chemin_rect_arrondi(
    x: float,
    y: float,
    w: float,
    h: float,
    r_hg: float,
    r_hd: float | None = None,
    r_bd: float | None = None,
    r_bg: float | None = None,
) -> str:
    """Construit un rectangle SVG à rayons par coin (haut-gauche, haut-droit, bas-droit, bas-gauche)."""
    if r_hd is None:
        r_hd = r_hg
    if r_bd is None:
        r_bd = r_hg
    if r_bg is None:
        r_bg = r_hg
    rmax = min(w / 2.0, h / 2.0)
    r_hg = max(0.0, min(r_hg, rmax))
    r_hd = max(0.0, min(r_hd, rmax))
    r_bd = max(0.0, min(r_bd, rmax))
    r_bg = max(0.0, min(r_bg, rmax))

    def arc(r: float, ex: float, ey: float) -> str:
        return f"A {r:.1f},{r:.1f} 0 0 1 {ex:.1f},{ey:.1f}" if r > 0.0 else f"L {ex:.1f},{ey:.1f}"

    parts = [f"M {x + r_hg:.1f},{y:.1f}", f"H {x + w - r_hd:.1f}"]
    if r_hd > 0:
        parts.append(arc(r_hd, x + w, y + r_hd))
    parts.append(f"V {y + h - r_bd:.1f}")
    if r_bd > 0:
        parts.append(arc(r_bd, x + w - r_bd, y + h))
    parts.append(f"H {x + r_bg:.1f}")
    if r_bg > 0:
        parts.append(arc(r_bg, x, y + h - r_bg))
    parts.append(f"V {y + r_hg:.1f}")
    if r_hg > 0:
        parts.append(arc(r_hg, x + r_hg, y))
    parts.append("Z")
    return " ".join(parts)


def chemin_lame_d21(
    x0: float,
    y0: float,
    w: float,
    h: float,
    sens: str,
    r_talon: float,
    r_pointe: float,
    inset: float = 0.0,
    profondeur_pointe: float | None = None,
) -> str:
    """Construit une lame D21 à pointe de flèche par décalage normal exact (`inset`)."""
    dh = h / 2.0
    cy = y0 + dh
    l_p = profondeur_pointe if profondeur_pointe is not None else 0.48 * h
    diag_len = math.hypot(l_p, dh)
    ux = l_p / diag_len
    uy = dh / diag_len
    nx = -uy
    ny = ux

    x_l = x0 + inset
    y_t = y0 + inset
    y_b = y0 + h - inset

    # Intersection exacte du pan oblique décalé avec le bord supérieur et l'axe médian.
    p1x = x0 + w - l_p + inset * nx
    p1y = y0 + inset * ny
    t_sh = (y_t - p1y) / uy
    x_sh = p1x + t_sh * ux
    t_tip = (cy - p1y) / uy
    x_tip = p1x + t_tip * ux

    theta = math.atan2(dh, l_p)
    r_t = max(r_talon - inset, 0.0)
    r_sh = max(0.08 * h - inset, 0.0)
    r_p = max(r_pointe - inset, 0.0)

    d_sh = r_sh * math.tan(theta / 2.0)
    d_tip = r_p * (dh / l_p)
    # Borne de sécurité pour éviter le croisement d'arcs sur des lames très courtes.
    long_pan = math.hypot(x_tip - x_sh, cy - y_t)
    if d_sh + d_tip > 0.92 * long_pan:
        facteur = 0.92 * long_pan / (d_sh + d_tip)
        d_sh *= facteur
        d_tip *= facteur
        r_sh *= facteur
        r_p *= facteur

    def mx(x: float) -> float:
        return x if sens == "droite" else (2.0 * x0 + w - x)

    sweep = "1" if sens == "droite" else "0"

    def arc(r: float, ex: float, ey: float) -> str:
        if r <= 0.1:
            return f"L {mx(ex):.1f},{ey:.1f}"
        return f"A {r:.1f},{r:.1f} 0 0 {sweep} {mx(ex):.1f},{ey:.1f}"

    parts = [
        f"M {mx(x_l + r_t):.1f},{y_t:.1f}",
        f"L {mx(x_sh - d_sh):.1f},{y_t:.1f}",
        arc(r_sh, x_sh + d_sh * ux, y_t + d_sh * uy),
        f"L {mx(x_tip - d_tip * ux):.1f},{cy - d_tip * uy:.1f}",
        arc(r_p, x_tip - d_tip * ux, cy + d_tip * uy),
        f"L {mx(x_sh + d_sh * ux):.1f},{y_b - d_sh * uy:.1f}",
        arc(r_sh, x_sh - d_sh, y_b),
        f"L {mx(x_l + r_t):.1f},{y_b:.1f}",
        arc(r_t, x_l, y_b - r_t),
        f"L {mx(x_l):.1f},{y_t + r_t:.1f}",
        arc(r_t, x_l + r_t, y_t),
        "Z",
    ]
    return " ".join(parts)


def chemin_fleche_d43(x: float, y: float, hc_u: float, direction: str, fill: str) -> tuple[str, float, float]:
    """Construit la flèche normalisée D43 (ratios mesurés sur `D43a.svg`)."""
    if direction == "haut":
        pts = [
            (0.50, 2.00),
            (0.50, 0.95),
            (0.00, 1.45),
            (0.00, 0.75),
            (0.75, 0.00),
            (1.50, 0.75),
            (1.50, 1.45),
            (1.00, 0.95),
            (1.00, 2.00),
        ]
        w_u, h_u = 1.50 * hc_u, 2.00 * hc_u
    elif direction == "droite":
        base = [
            (0.50, 2.00),
            (0.50, 0.95),
            (0.00, 1.45),
            (0.00, 0.75),
            (0.75, 0.00),
            (1.50, 0.75),
            (1.50, 1.45),
            (1.00, 0.95),
            (1.00, 2.00),
        ]
        # Rotation +90° horaire : (u, v) -> (2 - v, u).
        pts = [(2.00 - v, u) for u, v in base]
        w_u, h_u = 2.00 * hc_u, 1.50 * hc_u
    elif direction == "gauche":
        base = [
            (0.50, 2.00),
            (0.50, 0.95),
            (0.00, 1.45),
            (0.00, 0.75),
            (0.75, 0.00),
            (1.50, 0.75),
            (1.50, 1.45),
            (1.00, 0.95),
            (1.00, 2.00),
        ]
        # Rotation -90° anti-horaire : (u, v) -> (v, 1.5 - u).
        pts = [(v, 1.50 - u) for u, v in base]
        w_u, h_u = 2.00 * hc_u, 1.50 * hc_u
    elif direction in ("haut-droite", "haut-gauche"):
        pts_hd = [
            (0.000, 1.238),
            (0.743, 0.496),
            (0.035, 0.496),
            (0.531, 0.000),
            (1.591, 0.000),
            (1.591, 1.059),
            (1.095, 1.555),
            (1.095, 0.848),
            (0.353, 1.591),
        ]
        pts = pts_hd if direction == "haut-droite" else [(1.591 - u, v) for u, v in pts_hd]
        w_u, h_u = 1.591 * hc_u, 1.591 * hc_u
    else:
        raise ValueError(f"Direction de flèche D43 inconnue : {direction!r}")

    cmds = [f"{'M' if i == 0 else 'L'} {x + u * hc_u:.1f},{y + v * hc_u:.1f}" for i, (u, v) in enumerate(pts)]
    cmds.append("Z")
    return f'  <path fill="{fill}" stroke="none" d="{" ".join(cmds)}" />', w_u, h_u


def assembler_svg(larg_mm_reel: float, haut_mm_reel: float, elements: list[str]) -> str:
    """Enveloppe les primitives SVG dans un document 1:5 Cerema."""
    larg_svg = larg_mm_reel / MM_REEL_PAR_MM_SVG
    haut_svg = haut_mm_reel / MM_REEL_PAR_MM_SVG
    vw = larg_mm_reel * UNITES_PAR_MM_REEL
    vh = haut_mm_reel * UNITES_PAR_MM_REEL
    lignes = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" version="1.1" '
        f'width="{larg_svg:.2f}mm" height="{haut_svg:.2f}mm" '
        f'viewBox="0 0 {vw:.1f} {vh:.1f}" '
        f'preserveAspectRatio="xMidYMid" fill-rule="evenodd" stroke-width="10" stroke-linejoin="round">',
        *elements,
        "</svg>",
        "",
    ]
    return "\n".join(lignes)


@dataclass
class MentionSpec:
    texte: str
    italique: bool = False
    secondaire: bool = False
    distance: str | None = None
    cartouche_debut: str | None = None
    cartouche_fin: str | None = None


def parser_mention(brut: str) -> MentionSpec:
    """Analyse une mention compacte (ex. « ~[A 31] LYON:18 », « ~~Zone nord »)."""
    s = brut.strip()
    italique = False
    secondaire = False
    if s.startswith("~~"):
        italique = True
        secondaire = True
        s = s[2:].strip()
    elif s.startswith("~"):
        italique = True
        s = s[1:].strip()

    distance: str | None = None
    if ":" in s:
        gauche, droite = s.rsplit(":", 1)
        if re.fullmatch(r"\d+(?:[.,]\d+)?(?:\s*(?:km|m))?", droite.strip(), re.I):
            s = gauche.strip()
            distance = droite.strip()

    cart_debut: str | None = None
    cart_fin: str | None = None
    m1 = ENCART_DEBUT_RE.match(s)
    if m1:
        cart_debut = m1.group(1).strip()
        s = m1.group(2).strip()
    else:
        m2 = ENCART_FIN_RE.match(s)
        if m2:
            s = m2.group(1).strip()
            cart_fin = m2.group(2).strip()

    return MentionSpec(
        texte=s,
        italique=italique,
        secondaire=secondaire,
        distance=distance,
        cartouche_debut=cart_debut,
        cartouche_fin=cart_fin,
    )


def construire_cartouche_elements(
    numero: str,
    hc_mm: float,
    x0: float = 0.0,
    y0: float = 0.0,
    type_force: str | None = None,
    mode: str = "pose",
    fond_parent: str | None = None,
    echelle_texte: float = 1.0,
) -> tuple[list[str], float, float, str, str]:
    """Construit un cartouche E41–E47 en mode `pose` ou `encart` ; retourne (balises, w, h, code, police)."""
    code = detecter_type_cartouche(numero, type_force)
    style = STYLES_CARTOUCHE[code]
    police = str(style["police"])
    fond_hex = str(style["fond"])
    texte_hex = str(style["texte"])
    listel_hex = style["listel"]

    hc_u = hc_mm * UNITES_PAR_MM_REEL
    h_txt = hc_u * echelle_texte
    if mode == "pose":
        h = 1.60 * hc_u
        marge_h = 0.35 * hc_u
        w_min = 3.10 * hc_u
        r_haut = 0.25 * hc_u
        r_bas = 0.0
    else:
        h = 1.32 * hc_u
        marge_h = 0.26 * hc_u
        w_min = 2.40 * hc_u
        r_haut = 0.18 * hc_u
        r_bas = 0.18 * hc_u

    jetons = [j for j in numero.strip().split() if j]
    gap_jeton = 0.22 * h_txt
    pieces: list[tuple[str, float, float]] = []
    larg_txt = 0.0
    for idx, jeton in enumerate(jetons):
        d_j, (jmin, _, jmax, _), _ = vectoriser_ligne(police, jeton, h_txt)
        jw = jmax - jmin
        if idx > 0:
            larg_txt += gap_jeton
        pieces.append((d_j, larg_txt - jmin, jw))
        larg_txt += jw
    w = max(w_min, larg_txt + 2.0 * marge_h)

    balises: list[str] = []
    if mode == "encart" and fond_parent is not None and fond_hex == fond_parent:
        ep = max(0.06 * hc_u, 18.0)
        balises.append(
            f'  <path fill="{BLANC}" stroke="none" d="{chemin_rect_arrondi(x0, y0, w, h, r_haut, r_haut, r_bas, r_bas)}" />'
        )
        ri_h = max(r_haut - ep, 0.0)
        ri_b = max(r_bas - ep, 0.0)
        balises.append(
            f'  <path fill="{fond_hex}" stroke="none" '
            f'd="{chemin_rect_arrondi(x0 + ep, y0 + ep, w - 2 * ep, h - 2 * ep, ri_h, ri_h, ri_b, ri_b)}" />'
        )
    elif listel_hex is not None:
        ep = max(0.06 * hc_u, 16.0)
        balises.append(
            f'  <path fill="{listel_hex}" stroke="none" d="{chemin_rect_arrondi(x0, y0, w, h, r_haut, r_haut, r_bas, r_bas)}" />'
        )
        ri_h = max(r_haut - ep, 0.0)
        ri_b = max(r_bas - ep, 0.0)
        balises.append(
            f'  <path fill="{fond_hex}" stroke="none" '
            f'd="{chemin_rect_arrondi(x0 + ep, y0 + ep, w - 2 * ep, h - 2 * ep, ri_h, ri_h, ri_b, ri_b)}" />'
        )
    else:
        stroke_attr = f'stroke="{CONTOUR}" stroke-width="10"' if mode == "pose" else 'stroke="none"'
        balises.append(
            f'  <path fill="{fond_hex}" {stroke_attr} '
            f'd="{chemin_rect_arrondi(x0, y0, w, h, r_haut, r_haut, r_bas, r_bas)}" />'
        )

    # Centrage optique horizontal sur la boîte englobante et vertical sur la capitale.
    x_depart = x0 + (w - larg_txt) / 2.0
    ty = y0 + (h + h_txt) / 2.0
    for d_j, dx_j, _ in pieces:
        balises.append(
            f'  <path fill="{texte_hex}" stroke="none" transform="translate({x_depart + dx_j:.1f},{ty:.1f})" d="{d_j}" />'
        )
    return balises, w, h, code, police


def generer_cartouche(numero: str, hc_mm: float = 100.0, type_force: str | None = None) -> tuple[str, dict]:
    """Génère un cartouche autonome E41–E47 à l'échelle 1:5 Cerema."""
    balises, w_u, h_u, code, police = construire_cartouche_elements(
        numero, hc_mm, x0=0.0, y0=0.0, type_force=type_force, mode="pose"
    )
    larg_mm = w_u / UNITES_PAR_MM_REEL
    haut_mm = h_u / UNITES_PAR_MM_REEL
    svg = assembler_svg(larg_mm, haut_mm, balises)
    meta = {
        "type_iisr": code,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": [police],
        "hc_mm": hc_mm,
    }
    return svg, meta


def _mesurer_mention(
    spec: MentionSpec,
    fond: str,
    hc_mm: float,
) -> tuple[float, float, str, dict]:
    """Mesure une ligne de mention (encart éventuel + texte + distance) et prépare ses données."""
    style = STYLES_FOND[fond]
    fond_hex = str(style["fond"])
    hc_ligne_mm = gamme_inferieure(hc_mm) if spec.secondaire else hc_mm
    h_cap_u = hc_ligne_mm * UNITES_PAR_MM_REEL
    hc_ref_u = hc_mm * UNITES_PAR_MM_REEL
    cle_police = str(style["police_italique"] if spec.italique else style["police_droite"])
    cle_dist = str(style["police_droite"])
    polices_utilisees = {cle_police}

    encart_d: dict | None = None
    encart_g_w = 0.0
    encart_d_w = 0.0
    gap_encart = 0.42 * hc_ref_u

    if spec.cartouche_debut:
        b_e, w_e, h_e, _, p_e = construire_cartouche_elements(
            spec.cartouche_debut,
            hc_ligne_mm,
            mode="encart",
            fond_parent=fond_hex,
            echelle_texte=0.78,
        )
        polices_utilisees.add(p_e)
        encart_d = {"pos": "debut", "num": spec.cartouche_debut, "w": w_e, "h": h_e, "hc_mm": hc_ligne_mm}
        encart_g_w = w_e + gap_encart
    elif spec.cartouche_fin:
        b_e, w_e, h_e, _, p_e = construire_cartouche_elements(
            spec.cartouche_fin,
            hc_ligne_mm,
            mode="encart",
            fond_parent=fond_hex,
            echelle_texte=0.78,
        )
        polices_utilisees.add(p_e)
        encart_d = {"pos": "fin", "num": spec.cartouche_fin, "w": w_e, "h": h_e, "hc_mm": hc_ligne_mm}
        encart_d_w = w_e + gap_encart

    d_txt, (xmin, _, xmax, _), _ = vectoriser_ligne(cle_police, spec.texte, h_cap_u)
    w_txt = xmax - xmin

    w_dist = 0.0
    info_dist = None
    if spec.distance:
        polices_utilisees.add(cle_dist)
        d_dist, (dmin, _, dmax, _), _ = vectoriser_ligne(cle_dist, spec.distance, h_cap_u)
        w_dist = dmax - dmin
        info_dist = (d_dist, dmin, w_dist)

    w_gauche = encart_g_w + w_txt + encart_d_w
    h_vis = max(h_cap_u, encart_d["h"] if encart_d else 0.0)
    data = {
        "spec": spec,
        "hc_ligne_mm": hc_ligne_mm,
        "h_cap_u": h_cap_u,
        "d_txt": d_txt,
        "xmin": xmin,
        "w_txt": w_txt,
        "encart": encart_d,
        "gap_encart": gap_encart,
        "info_dist": info_dist,
        "polices": polices_utilisees,
    }
    return w_gauche, h_vis, cle_police, data


def _dessiner_ligne_mention(
    data: dict,
    fond: str,
    x_gauche: float,
    x_droite_dist: float | None,
    centre_y: float,
) -> list[str]:
    """Émet les balises SVG d'une ligne de mention alignée sur `centre_y`."""
    style = STYLES_FOND[fond]
    fond_hex = str(style["fond"])
    texte_hex = str(style["texte"])
    h_cap_u = float(data["h_cap_u"])
    balises: list[str] = []
    x_cur = x_gauche

    enc = data["encart"]
    if enc and enc["pos"] == "debut":
        b_e, _, _, _, _ = construire_cartouche_elements(
            enc["num"],
            float(enc["hc_mm"]),
            x0=x_cur,
            y0=centre_y - float(enc["h"]) / 2.0,
            mode="encart",
            fond_parent=fond_hex,
            echelle_texte=0.78,
        )
        balises.extend(b_e)
        x_cur += float(enc["w"]) + float(data["gap_encart"])

    tx = x_cur - float(data["xmin"])
    ty = centre_y + h_cap_u / 2.0
    balises.append(f'  <path fill="{texte_hex}" stroke="none" transform="translate({tx:.1f},{ty:.1f})" d="{data["d_txt"]}" />')
    x_cur += float(data["w_txt"])

    if enc and enc["pos"] == "fin":
        x_cur += float(data["gap_encart"])
        b_e, _, _, _, _ = construire_cartouche_elements(
            enc["num"],
            float(enc["hc_mm"]),
            x0=x_cur,
            y0=centre_y - float(enc["h"]) / 2.0,
            mode="encart",
            fond_parent=fond_hex,
            echelle_texte=0.78,
        )
        balises.extend(b_e)

    if data["info_dist"] and x_droite_dist is not None:
        d_dist, dmin, w_dist = data["info_dist"]
        dtx = x_droite_dist - w_dist - dmin
        balises.append(f'  <path fill="{texte_hex}" stroke="none" transform="translate({dtx:.1f},{ty:.1f})" d="{d_dist}" />')

    return balises


def _ordonner_cartouches(cartouches: list[str]) -> list[tuple[str, str]]:
    """Place toujours le cartouche européen E41 à gauche (IISR-5, art. 99-4, p. 80)."""
    paires = [(num, detecter_type_cartouche(num)) for num in cartouches]
    paires.sort(key=lambda item: (0 if item[1] == "E41" else 1))
    return paires


def _dessiner_rangee_cartouches(
    cartouches: list[str],
    hc_cart_mm: float,
    centre_x: float,
    y_haut: float,
) -> tuple[list[str], float, float, set[str]]:
    """Centre une rangée de cartouches E40 sur `centre_x`."""
    if not cartouches:
        return [], 0.0, 0.0, set()
    paires = _ordonner_cartouches(cartouches)
    hc_u = hc_cart_mm * UNITES_PAR_MM_REEL
    gap = 0.35 * hc_u

    mesures: list[tuple[str, str, float, float]] = []
    polices: set[str] = set()
    for num, code in paires:
        _, w_c, h_c, _, p_c = construire_cartouche_elements(num, hc_cart_mm, type_force=code, mode="pose")
        mesures.append((num, code, w_c, h_c))
        polices.add(p_c)

    larg_tot = sum(m[2] for m in mesures) + gap * (len(mesures) - 1)
    haut_max = max(m[3] for m in mesures)
    x_cur = centre_x - larg_tot / 2.0
    balises: list[str] = []
    for num, code, w_c, _ in mesures:
        b_c, _, _, _, _ = construire_cartouche_elements(num, hc_cart_mm, x0=x_cur, y0=y_haut, type_force=code, mode="pose")
        balises.extend(b_c)
        x_cur += w_c + gap
    return balises, larg_tot, haut_max, polices


@dataclass
class LameD21:
    fond: str
    mentions: list[str]


def generer_d21_ensemble(
    lames: list[LameD21],
    sens: str = "droite",
    hb_mm: float = 100.0,
    cartouches: list[str] | None = None,
    conserver_ordre: bool = False,
) -> tuple[str, dict]:
    """Génère une lame D21a/D21b ou un ensemble vertical de lames alignées."""
    if not lames:
        raise ValueError("Au moins une lame D21 est requise.")
    if sens not in ("droite", "gauche"):
        raise ValueError(f"Sens invalide : {sens!r}")

    lames_triees = list(lames) if conserver_ordre else sorted(lames, key=lambda l: ORDRE_COULEURS[l.fond])
    cartouches = cartouches or []

    # Préparation et mesure de chaque lame (avec son Hc propre selon son fond).
    infos_lames: list[dict] = []
    polices: set[str] = set()
    a_distance = False
    hc_max_mm = max(hc_pour_fond(hb_mm, l.fond) for l in lames_triees)
    hc_ref_u = hc_max_mm * UNITES_PAR_MM_REEL

    for lame in lames_triees:
        hc_mm = hc_pour_fond(hb_mm, lame.fond)
        hc_u = hc_mm * UNITES_PAR_MM_REEL
        ep_listel = 0.14 * hc_u
        marge_h = 0.50 * hc_u
        marge_v = 0.55 * hc_u
        interligne = 0.50 * hc_u

        lignes_data = []
        w_gauche_max = 0.0
        w_dist_max = 0.0
        h_bloc = 0.0
        for i, m_brut in enumerate(lame.mentions):
            spec = parser_mention(m_brut)
            wg, hv, _, data = _mesurer_mention(spec, lame.fond, hc_mm)
            lignes_data.append((wg, hv, data))
            w_gauche_max = max(w_gauche_max, wg)
            polices.update(data["polices"])
            if data["info_dist"]:
                a_distance = True
                w_dist_max = max(w_dist_max, float(data["info_dist"][2]))
            h_bloc += hv + (interligne if i > 0 else 0.0)

        h_lame = 2.0 * ep_listel + 2.0 * marge_v + h_bloc
        gap_dist = 2.00 * hc_u if w_dist_max > 0 else 0.0
        # Largeur utile minimale pour la zone rectangulaire.
        w_rect_min = ep_listel + marge_h + w_gauche_max + gap_dist + w_dist_max + 0.35 * hc_u
        infos_lames.append(
            {
                "lame": lame,
                "hc_mm": hc_mm,
                "hc_u": hc_u,
                "ep_listel": ep_listel,
                "marge_h": marge_h,
                "marge_v": marge_v,
                "interligne": interligne,
                "lignes": lignes_data,
                "h_lame": h_lame,
                "h_bloc": h_bloc,
                "w_rect_min": w_rect_min,
            }
        )

    # Profondeur de pointe harmonisée pour aligner à la fois talons et pointes (IISR-5 art. 83 p. 49).
    h_ref_pointe = min(max(i["h_lame"] for i in infos_lames), 3.9 * hc_ref_u)
    l_pointe = 0.48 * h_ref_pointe
    w_rect_commun = max(i["w_rect_min"] for i in infos_lames)
    w_total = w_rect_commun + l_pointe

    # Calcul de la hauteur totale avec cartouche(s) éventuels au-dessus.
    balises_cart: list[str] = []
    h_cart = 0.0
    gap_cart = 0.28 * hc_ref_u if cartouches else 0.0
    if cartouches:
        centre_rect = w_rect_commun / 2.0 if sens == "droite" else l_pointe + w_rect_commun / 2.0
        balises_cart, w_carts, h_cart, p_cart = _dessiner_rangee_cartouches(
            cartouches, hc_max_mm * 0.85, centre_rect, 0.0
        )
        polices.update(p_cart)
        if w_carts > w_rect_commun:
            delta = w_carts - w_rect_commun
            w_rect_commun += delta
            w_total += delta
            centre_rect = w_rect_commun / 2.0 if sens == "droite" else l_pointe + w_rect_commun / 2.0
            balises_cart, _, h_cart, _ = _dessiner_rangee_cartouches(
                cartouches, hc_max_mm * 0.85, centre_rect, 0.0
            )

    inter_lames = 0.35 * hc_ref_u
    y_cur = h_cart + gap_cart
    balises: list[str] = [*balises_cart]

    for idx, info in enumerate(infos_lames):
        if idx > 0:
            y_cur += inter_lames
        lame = info["lame"]
        style = STYLES_FOND[lame.fond]
        hc_u = float(info["hc_u"])
        ep = float(info["ep_listel"])
        h_lame = float(info["h_lame"])
        r_talon = 0.34 * hc_u
        r_pointe = 0.16 * min(h_lame, 3.9 * hc_ref_u)

        d_ext = chemin_lame_d21(0.0, y_cur, w_total, h_lame, sens, r_talon, r_pointe, 0.0, l_pointe)
        d_int = chemin_lame_d21(0.0, y_cur, w_total, h_lame, sens, r_talon, r_pointe, ep, l_pointe)
        balises.append(f'  <path fill="{style["listel"]}" stroke="{CONTOUR}" stroke-width="10" d="{d_ext}" />')
        balises.append(f'  <path fill="{style["fond"]}" stroke="none" d="{d_int}" />')

        if sens == "droite":
            x_texte = ep + float(info["marge_h"])
            x_dist_d = w_total - l_pointe - 0.35 * hc_u
        else:
            x_texte = l_pointe + 0.35 * hc_u
            x_dist_d = w_total - ep - float(info["marge_h"])

        y_ligne = y_cur + (h_lame - float(info["h_bloc"])) / 2.0
        for wg, hv, data in info["lignes"]:
            cy_ligne = y_ligne + hv / 2.0
            balises.extend(_dessiner_ligne_mention(data, lame.fond, x_texte, x_dist_d, cy_ligne))
            y_ligne += hv + float(info["interligne"])

        y_cur += h_lame

    larg_mm = w_total / UNITES_PAR_MM_REEL
    haut_mm = y_cur / UNITES_PAR_MM_REEL
    svg = assembler_svg(larg_mm, haut_mm, balises)
    type_iisr = "D21a" if a_distance else "D21b"
    if len(lames_triees) > 1:
        type_iisr = f"Ensemble {type_iisr}"
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": sorted(polices),
        "hb_mm": hb_mm,
        "hc_mm": sorted({i["hc_mm"] for i in infos_lames}),
    }
    return svg, meta


@dataclass
class RegistreD43:
    fond: str
    direction: str
    mentions: list[str]


def generer_d43(
    registres: list[RegistreD43],
    hb_mm: float = 100.0,
    cartouches: list[str] | None = None,
) -> tuple[str, dict]:
    """Génère un panneau ou ensemble rectangulaire de présignalisation courante D43."""
    if not registres:
        raise ValueError("Au moins un registre D43 est requis.")
    cartouches = cartouches or []

    hc_max_mm = max(hc_pour_fond(hb_mm, r.fond) for r in registres)
    hc_ref_u = hc_max_mm * UNITES_PAR_MM_REEL
    polices: set[str] = set()
    infos: list[dict] = []

    for reg in registres:
        hc_mm = hc_pour_fond(hb_mm, reg.fond)
        hc_u = hc_mm * UNITES_PAR_MM_REEL
        ep = 0.125 * hc_u
        marge_h = 0.50 * hc_u
        marge_v = 0.50 * hc_u
        interligne = 0.50 * hc_u
        gap_fleche = 1.00 * hc_u

        _, fw, fh = chemin_fleche_d43(0.0, 0.0, hc_u, reg.direction, BLANC)
        lignes_data = []
        w_txt_max = 0.0
        h_bloc = 0.0
        for i, m_brut in enumerate(reg.mentions):
            spec = parser_mention(m_brut)
            wg, hv, _, data = _mesurer_mention(spec, reg.fond, hc_mm)
            lignes_data.append((wg, hv, data))
            w_txt_max = max(w_txt_max, wg)
            polices.update(data["polices"])
            h_bloc += hv + (interligne if i > 0 else 0.0)

        h_reg = 2.0 * ep + 2.0 * marge_v + max(h_bloc, fh)
        w_min = 2.0 * ep + 2.0 * marge_h + fw + gap_fleche + w_txt_max
        infos.append(
            {
                "reg": reg,
                "hc_mm": hc_mm,
                "hc_u": hc_u,
                "ep": ep,
                "marge_h": marge_h,
                "interligne": interligne,
                "gap_fleche": gap_fleche,
                "fw": fw,
                "fh": fh,
                "lignes": lignes_data,
                "h_bloc": h_bloc,
                "h_reg": h_reg,
                "w_min": w_min,
            }
        )

    w_total = max(i["w_min"] for i in infos)
    balises_cart: list[str] = []
    h_cart = 0.0
    gap_cart = 0.28 * hc_ref_u if cartouches else 0.0
    if cartouches:
        balises_cart, w_carts, h_cart, p_cart = _dessiner_rangee_cartouches(
            cartouches, hc_max_mm * 0.85, w_total / 2.0, 0.0
        )
        polices.update(p_cart)
        if w_carts > w_total:
            w_total = w_carts
            balises_cart, _, h_cart, _ = _dessiner_rangee_cartouches(
                cartouches, hc_max_mm * 0.85, w_total / 2.0, 0.0
            )

    balises: list[str] = [*balises_cart]
    y_cur = h_cart + gap_cart

    for idx, info in enumerate(infos):
        reg = info["reg"]
        if idx > 0:
            dir_prec = infos[idx - 1]["reg"].direction
            y_cur += (0.38 if dir_prec == reg.direction else 0.65) * hc_ref_u

        style = STYLES_FOND[reg.fond]
        hc_u = float(info["hc_u"])
        ep = float(info["ep"])
        h_reg = float(info["h_reg"])
        r_ext = 0.34 * hc_u
        r_int = max(r_ext - ep, 0.0)

        balises.append(
            f'  <path fill="{style["listel"]}" stroke="{CONTOUR}" stroke-width="10" '
            f'd="{chemin_rect_arrondi(0.0, y_cur, w_total, h_reg, r_ext)}" />'
        )
        balises.append(
            f'  <path fill="{style["fond"]}" stroke="none" '
            f'd="{chemin_rect_arrondi(ep, y_cur + ep, w_total - 2 * ep, h_reg - 2 * ep, r_int)}" />'
        )

        fw = float(info["fw"])
        fh = float(info["fh"])
        marge_h = float(info["marge_h"])
        gap_f = float(info["gap_fleche"])
        fleche_a_droite = reg.direction in ("droite", "haut-droite")

        if fleche_a_droite:
            x_fleche = w_total - ep - marge_h - fw
            x_texte = ep + marge_h
        else:
            x_fleche = ep + marge_h
            x_texte = ep + marge_h + fw + gap_f

        y_fleche = y_cur + (h_reg - fh) / 2.0
        b_fl, _, _ = chemin_fleche_d43(x_fleche, y_fleche, hc_u, reg.direction, str(style["texte"]))
        balises.append(b_fl)

        y_ligne = y_cur + (h_reg - float(info["h_bloc"])) / 2.0
        for _, hv, data in info["lignes"]:
            balises.extend(_dessiner_ligne_mention(data, reg.fond, x_texte, None, y_ligne + hv / 2.0))
            y_ligne += hv + float(info["interligne"])

        y_cur += h_reg

    larg_mm = w_total / UNITES_PAR_MM_REEL
    haut_mm = y_cur / UNITES_PAR_MM_REEL
    svg = assembler_svg(larg_mm, haut_mm, balises)
    meta = {
        "type_iisr": "D43",
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": sorted(polices),
        "hb_mm": hb_mm,
        "hc_mm": sorted({i["hc_mm"] for i in infos}),
    }
    return svg, meta


@dataclass
class BlocD42:
    fond: str
    lignes: list[str]


@dataclass
class BrancheD42:
    angle_deg: float  # 0 = haut, -90 = gauche, +90 = droite
    blocs: list[BlocD42] = field(default_factory=list)


def _chemin_fleche_branche_d42(
    x_depart: float,
    y_depart: float,
    ux: float,
    uy: float,
    longueur_fut: float,
    largeur_fut: float,
    hb_u: float,
) -> tuple[str, float, float]:
    """Trace un fût + tête de flèche normalisée (`D42B_ex1.svg`). Retourne (d, x_pointe, y_pointe)."""
    # Normale gauche dans le repère SVG (Y vers le bas) : rotation -90° de (ux, uy).
    nx = uy
    ny = -ux
    demi_f = largeur_fut / 2.0
    x_fin_fut = x_depart + ux * longueur_fut
    y_fin_fut = y_depart + uy * longueur_fut

    # Sommets de la tête de flèche mesurés sur D42B_ex1.svg (en multiples de Hb).
    tete = [
        (0.000, +demi_f / hb_u),
        (-0.700, +1.050),
        (+0.233, +1.050),
        (+1.166, 0.000),
        (+0.233, -1.050),
        (-0.700, -1.050),
        (0.000, -demi_f / hb_u),
    ]

    pts = [
        (x_depart - nx * demi_f, y_depart - ny * demi_f),
        (x_depart + nx * demi_f, y_depart + ny * demi_f),
    ]
    for u_loc, n_loc in tete:
        pts.append((x_fin_fut + (u_loc * ux + n_loc * nx) * hb_u, y_fin_fut + (u_loc * uy + n_loc * ny) * hb_u))

    d = " ".join(f"{'M' if i == 0 else 'L'} {px:.1f},{py:.1f}" for i, (px, py) in enumerate(pts)) + " Z"
    x_pointe = x_fin_fut + 1.166 * hb_u * ux
    y_pointe = y_fin_fut + 1.166 * hb_u * uy
    return d, x_pointe, y_pointe


def _chemin_anneau_giratoire(cx: float, cy: float, r_int: float, r_ext: float) -> str:
    """Anneau de giratoire D42b ouvert en bas à gauche (angles SVG 112,5° → 157,5°)."""
    # L'ouverture en bas à gauche correspond à la zone d'entrée par le bas en sens anti-horaire.
    a_deb = math.radians(112.5)
    a_fin = math.radians(157.5)

    def pt(r: float, a: float) -> tuple[float, float]:
        return cx + r * math.cos(a), cy + r * math.sin(a)

    x1, y1 = pt(r_ext, a_deb)
    x2, y2 = pt(r_ext, a_fin)
    x3, y3 = pt(r_int, a_fin)
    x4, y4 = pt(r_int, a_deb)
    return (
        f"M {x1:.1f},{y1:.1f} "
        f"A {r_ext:.1f},{r_ext:.1f} 0 1 0 {x2:.1f},{y2:.1f} "
        f"L {x3:.1f},{y3:.1f} "
        f"A {r_int:.1f},{r_int:.1f} 0 1 1 {x4:.1f},{y4:.1f} Z"
    )


def _mesurer_pile_blocs_d42(blocs: list[BlocD42], hb_mm: float) -> tuple[list[dict], float, float, set[str]]:
    """Mesure une pile verticale d'encarts/mentions associée à une branche D42."""
    hb_u = hb_mm * UNITES_PAR_MM_REEL
    gap_blocs = 0.25 * hb_u
    infos: list[dict] = []
    w_max = 0.0
    h_tot = 0.0
    polices: set[str] = set()

    for idx, bloc in enumerate(blocs):
        est_encart = bloc.fond != "blanc"
        hc_mm = hc_pour_fond(hb_mm, bloc.fond)
        hc_u = hc_mm * UNITES_PAR_MM_REEL
        pad_h = 0.45 * hc_u if est_encart else 0.0
        pad_v = 0.35 * hc_u if est_encart else 0.0
        inter = 0.42 * hc_u

        lignes_m = []
        w_txt = 0.0
        h_txt = 0.0
        for i, l_brut in enumerate(bloc.lignes):
            spec = parser_mention(l_brut)
            wg, hv, _, data = _mesurer_mention(spec, bloc.fond, hc_mm)
            lignes_m.append((wg, hv, data))
            w_txt = max(w_txt, wg)
            polices.update(data["polices"])
            h_txt += hv + (inter if i > 0 else 0.0)

        bw = w_txt + 2.0 * pad_h
        bh = h_txt + 2.0 * pad_v
        infos.append(
            {
                "bloc": bloc,
                "est_encart": est_encart,
                "hc_mm": hc_mm,
                "hc_u": hc_u,
                "pad_h": pad_h,
                "pad_v": pad_v,
                "inter": inter,
                "lignes": lignes_m,
                "h_txt": h_txt,
                "w": bw,
                "h": bh,
            }
        )
        w_max = max(w_max, bw)
        h_tot += bh + (gap_blocs if idx > 0 else 0.0)

    return infos, w_max, h_tot, polices


def _dessiner_pile_blocs_d42(
    infos: list[dict],
    hb_mm: float,
    x_ancre: float,
    y_haut: float,
    w_pile: float,
    alignement: str,
) -> list[str]:
    """Dessine une pile de blocs alignés à `gauche`, `droite` ou `centre`."""
    hb_u = hb_mm * UNITES_PAR_MM_REEL
    gap_blocs = 0.25 * hb_u
    balises: list[str] = []
    y_cur = y_haut

    for info in infos:
        bloc = info["bloc"]
        style = STYLES_FOND[bloc.fond]
        bw = float(info["w"])
        bh = float(info["h"])
        if alignement == "droite":
            bx = x_ancre + (w_pile - bw)
        elif alignement == "centre":
            bx = x_ancre + (w_pile - bw) / 2.0
        else:
            bx = x_ancre

        if info["est_encart"]:
            r_enc = 0.08 * float(info["hc_u"])
            balises.append(
                f'  <path fill="{style["fond"]}" stroke="none" '
                f'd="{chemin_rect_arrondi(bx, y_cur, bw, bh, r_enc)}" />'
            )

        y_l = y_cur + (bh - float(info["h_txt"])) / 2.0
        x_txt = bx + float(info["pad_h"])
        for _, hv, data in info["lignes"]:
            balises.extend(_dessiner_ligne_mention(data, bloc.fond, x_txt, None, y_l + hv / 2.0))
            y_l += hv + float(info["inter"])
        y_cur += bh + gap_blocs

    return balises


def generer_d42(
    branches: list[BrancheD42],
    est_giratoire: bool,
    hb_mm: float = 100.0,
    distance_m: str = "150 m",
    encoche_distance: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau diagrammatique D42b (giratoire) ou D42a (carrefour plan)."""
    if not branches:
        raise ValueError("Au moins une branche est requise pour un panneau D42.")

    hb_u = hb_mm * UNITES_PAR_MM_REEL
    ep_listel = 0.25 * hb_u
    r_ext_p = 0.45 * hb_u
    r_int_p = max(r_ext_p - ep_listel, 0.0)
    marge_p = 0.85 * hb_u
    largeur_branche = 0.70 * hb_u
    r_int_gir = 2.00 * hb_u
    r_ext_gir = 3.50 * hb_u
    cx = 0.0
    cy = 0.0

    # Mesure des blocs de chaque branche.
    polices: set[str] = {"L4-clair"}
    etats: list[dict] = []
    branches_hautes = [b for b in branches if -45.0 < b.angle_deg < 45.0]
    deux_hautes = len(branches_hautes) >= 2

    for br in branches:
        infos, bw, bh, p_b = _mesurer_pile_blocs_d42(br.blocs, hb_mm)
        polices.update(p_b)
        l_fut = (2.80 if est_giratoire else 3.80) * hb_u
        if est_giratoire and deux_hautes and -45.0 < br.angle_deg < 45.0:
            l_fut = 3.20 * hb_u
        etats.append({"br": br, "infos": infos, "bw": bw, "bh": bh, "l_fut": l_fut})

    # Placement initial des pointes et boîtes de mentions (en repère centré sur le diagramme).
    def placer_tout(extra_h_hautes: float = 0.0) -> tuple[list[dict], list[str], float, float, float, float]:
        diag_d: list[str] = []
        boites: list[dict] = []
        min_x = -r_ext_gir if est_giratoire else -1.0 * hb_u
        max_x = r_ext_gir if est_giratoire else 1.0 * hb_u
        min_y = -r_ext_gir if est_giratoire else -1.0 * hb_u
        max_y = r_ext_gir if est_giratoire else 1.0 * hb_u

        for e in etats:
            br: BrancheD42 = e["br"]
            rad = math.radians(br.angle_deg)
            ux = math.sin(rad)
            uy = -math.cos(rad)
            if est_giratoire:
                x0 = cx + (r_ext_gir - 0.18 * hb_u) * ux
                y0 = cy + (r_ext_gir - 0.18 * hb_u) * uy
                larg_b = largeur_branche
            else:
                x0 = cx
                y0 = cy
                larg_b = 0.85 * hb_u if abs(br.angle_deg) < 5.0 else largeur_branche

            l_fut = float(e["l_fut"]) + (extra_h_hautes if -45.0 < br.angle_deg < 45.0 else 0.0)
            d_br, xp, yp = _chemin_fleche_branche_d42(x0, y0, ux, uy, l_fut, larg_b, hb_u)
            diag_d.append(d_br)
            min_x = min(min_x, xp - 1.1 * hb_u)
            max_x = max(max_x, xp + 1.1 * hb_u)
            min_y = min(min_y, yp - 1.1 * hb_u)
            max_y = max(max_y, yp + 1.1 * hb_u)

            bw, bh = float(e["bw"]), float(e["bh"])
            if br.angle_deg <= -45.0:
                align = "droite"
                bx = xp - 0.72 * hb_u - bw
                by = yp - bh / 2.0
            elif br.angle_deg >= 45.0:
                align = "gauche"
                bx = xp + 0.72 * hb_u
                by = yp - bh / 2.0
            elif deux_hautes and br.angle_deg < 0.0:
                align = "droite"
                bx = min(xp + 0.30 * hb_u, cx - 0.55 * hb_u) - bw
                by = yp - 0.70 * hb_u - bh
            elif deux_hautes and br.angle_deg > 0.0:
                align = "gauche"
                bx = max(xp - 0.30 * hb_u, cx + 0.55 * hb_u)
                by = yp - 0.70 * hb_u - bh
            else:
                align = "centre"
                bx = xp - bw / 2.0
                by = yp - 0.70 * hb_u - bh

            boites.append({"e": e, "bx": bx, "by": by, "bw": bw, "bh": bh, "align": align})
            min_x = min(min_x, bx)
            max_x = max(max_x, bx + bw)
            min_y = min(min_y, by)
            max_y = max(max_y, by + bh)

        return boites, diag_d, min_x, max_x, min_y, max_y

    # Rehausser automatiquement les branches hautes si elles s'approchent trop des blocs latéraux.
    boites, diag_d, min_x, max_x, min_y, max_y = placer_tout(0.0)
    hautes_b = [b for b in boites if -45.0 < b["e"]["br"].angle_deg < 45.0]
    lat_b = [b for b in boites if abs(b["e"]["br"].angle_deg) >= 45.0]
    if hautes_b and lat_b:
        y_bas_hautes = max(b["by"] + b["bh"] for b in hautes_b)
        y_haut_lat = min(b["by"] for b in lat_b)
        ecart = y_haut_lat - y_bas_hautes
        if ecart < 0.85 * hb_u:
            boites, diag_d, min_x, max_x, min_y, max_y = placer_tout(0.85 * hb_u - ecart + 0.30 * hb_u)

    # Distance d'implantation en bas à gauche (L4-clair, IISR-1 art. 11 § E).
    d_dist, (dxmin, _, dxmax, _), _ = vectoriser_ligne("L4-clair", distance_m, hb_u)
    w_dist = dxmax - dxmin
    h_dist = hb_u

    # Espace minimal sous le diagramme pour le tronc d'entrée et la distance.
    y_entree_bas = max(max_y + 1.1 * hb_u, (r_ext_gir + 2.6 * hb_u) if est_giratoire else (3.4 * hb_u))
    if encoche_distance:
        w_enc = w_dist + 1.15 * hb_u
        h_enc = h_dist + 0.90 * hb_u
        min_x = min(min_x, -w_enc - 1.3 * hb_u)
        h_zone_dist = h_enc + 0.70 * hb_u
    else:
        min_x = min(min_x, -w_dist - 1.7 * hb_u)
        h_zone_dist = h_dist + 2.75 * hb_u

    # Évite que la distance d'implantation ne colle sous la mention d'une branche gauche.
    blocs_gauche_bas = [b for b in boites if b["e"]["br"].angle_deg <= -45.0]
    if blocs_gauche_bas:
        y_bas_gauche = max(float(b["by"]) + float(b["bh"]) for b in blocs_gauche_bas)
        y_entree_bas = max(y_entree_bas, y_bas_gauche + h_zone_dist)

    # Enveloppe finale du panneau (coords locales → translate pour que viewBox débute à 0,0).
    x_panel_min = min_x - marge_p - ep_listel
    x_panel_max = max_x + marge_p + ep_listel
    y_panel_min = min_y - marge_p - ep_listel
    y_panel_max = y_entree_bas + ep_listel

    vw = x_panel_max - x_panel_min
    vh = y_panel_max - y_panel_min
    tx = -x_panel_min
    ty = -y_panel_min

    balises: list[str] = [
        f'  <path fill="{NOIR}" stroke="{CONTOUR}" stroke-width="10" '
        f'd="{chemin_rect_arrondi(0.0, 0.0, vw, vh, r_ext_p)}" />',
        f'  <path fill="{BLANC}" stroke="none" '
        f'd="{chemin_rect_arrondi(ep_listel, ep_listel, vw - 2 * ep_listel, vh - 2 * ep_listel, r_int_p)}" />',
    ]

    # Diagramme noir (anneau + branches + tronc d'entrée jusqu'au bord intérieur bas).
    balises.append(f'  <g transform="translate({tx:.1f},{ty:.1f})">')
    if est_giratoire:
        balises.append(f'    <path fill="{NOIR}" stroke="none" d="{_chemin_anneau_giratoire(cx, cy, r_int_gir, r_ext_gir)}" />')
        y_entree_haut = cy + r_ext_gir - 0.18 * hb_u
        w_entree = largeur_branche
    else:
        y_entree_haut = cy
        w_entree = 0.85 * hb_u if any(abs(b.angle_deg) < 5.0 for b in branches) else largeur_branche

    balises.append(
        f'    <path fill="{NOIR}" stroke="none" '
        f'd="M {cx - w_entree / 2:.1f},{y_entree_haut:.1f} '
        f'H {cx + w_entree / 2:.1f} V {y_entree_bas + 1.0:.1f} H {cx - w_entree / 2:.1f} Z" />'
    )
    for d_br in diag_d:
        balises.append(f'    <path fill="{NOIR}" stroke="none" d="{d_br}" />')
    balises.append("  </g>")

    # Blocs de mentions par branche.
    for b in boites:
        balises.extend(
            _dessiner_pile_blocs_d42(
                b["e"]["infos"],
                hb_mm,
                float(b["bx"]) + tx,
                float(b["by"]) + ty,
                float(b["bw"]),
                str(b["align"]),
            )
        )

    # Distance d'implantation (bas gauche).
    if encoche_distance:
        w_enc = w_dist + 1.15 * hb_u
        h_enc = h_dist + 0.90 * hb_u
        ex = ep_listel
        ey = vh - ep_listel - h_enc
        ep_enc = 0.18 * hb_u
        balises.append(
            f'  <path fill="{NOIR}" stroke="none" '
            f'd="M {ex:.1f},{ey:.1f} H {ex + w_enc:.1f} V {ey + h_enc:.1f} '
            f'H {ex + w_enc - ep_enc:.1f} V {ey + ep_enc:.1f} H {ex:.1f} Z" />'
        )
        dtx = ex + (w_enc - ep_enc - w_dist) / 2.0 - dxmin
        dty = ey + ep_enc + (h_enc - ep_enc + h_dist) / 2.0
    else:
        dtx = ep_listel + 0.65 * hb_u - dxmin
        dty = vh - ep_listel - 0.65 * hb_u
    balises.append(f'  <path fill="{NOIR}" stroke="none" transform="translate({dtx:.1f},{dty:.1f})" d="{d_dist}" />')

    larg_mm = vw / UNITES_PAR_MM_REEL
    haut_mm = vh / UNITES_PAR_MM_REEL
    svg = assembler_svg(larg_mm, haut_mm, balises)
    meta = {
        "type_iisr": "D42b" if est_giratoire else "D42a",
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": sorted(polices),
        "hb_mm": hb_mm,
        "distance_m": distance_m,
    }
    return svg, meta


def _parser_lame_cli(spec: str) -> LameD21:
    if ":" not in spec:
        raise ValueError(f"Format lame invalide (attendu fond:mentions) : {spec!r}")
    fond, reste = spec.split(":", 1)
    fond = fond.strip().lower()
    if fond not in STYLES_FOND:
        raise ValueError(f"Fond inconnu : {fond!r}")
    mentions = [m.strip() for m in reste.replace("\\n", "\n").splitlines() if m.strip()]
    return LameD21(fond=fond, mentions=mentions)


def _parser_registre_cli(spec: str) -> RegistreD43:
    parts = spec.split(":", 2)
    if len(parts) != 3:
        raise ValueError(f"Format registre invalide (attendu fond:direction:mentions) : {spec!r}")
    fond, direction, reste = parts[0].strip().lower(), parts[1].strip().lower(), parts[2]
    if fond not in STYLES_FOND:
        raise ValueError(f"Fond inconnu : {fond!r}")
    mentions = [m.strip() for m in reste.replace("\\n", "\n").splitlines() if m.strip()]
    return RegistreD43(fond=fond, direction=direction, mentions=mentions)


def _parser_branches_cli(specs: list[str]) -> list[BrancheD42]:
    par_angle: dict[float, BrancheD42] = {}
    for spec in specs:
        parts = spec.split(":", 2)
        if len(parts) != 3:
            raise ValueError(f"Format branche invalide (attendu angle:fond:lignes) : {spec!r}")
        angle = float(parts[0].strip())
        fond = parts[1].strip().lower()
        if fond not in STYLES_FOND:
            raise ValueError(f"Fond inconnu : {fond!r}")
        lignes = [l.strip() for l in parts[2].replace("\\n", "\n").splitlines() if l.strip()]
        br = par_angle.setdefault(angle, BrancheD42(angle_deg=angle))
        br.blocs.append(BlocD42(fond=fond, lignes=lignes))
    return sorted(par_angle.values(), key=lambda b: b.angle_deg)


def ecrire_svg(chemin: Path, contenu: str) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(contenu, encoding="utf-8")


def produire_lot_defaut() -> None:
    """Génère les 18 panneaux directionnels de démonstration et `donnees/catalogue-direction.json`."""
    dossier = RACINE / "direction"
    catalogue_path = RACINE / "donnees" / "catalogue-direction.json"

    taches: list[tuple[str, str, str, str, tuple[str, dict]]] = [
        # Cartouches E41–E47 (7)
        ("E41_E15", "cartouche", "direction/cartouches/E41_E15.svg", 'cartouche "E 15" --hc 100', generer_cartouche("E 15", 100.0)),
        ("E42_A31", "cartouche", "direction/cartouches/E42_A31.svg", 'cartouche "A 31" --hc 100', generer_cartouche("A 31", 100.0)),
        ("E42_N74", "cartouche", "direction/cartouches/E42_N74.svg", 'cartouche "N 74" --hc 100', generer_cartouche("N 74", 100.0)),
        ("E43_D974", "cartouche", "direction/cartouches/E43_D974.svg", 'cartouche "D 974" --hc 100', generer_cartouche("D 974", 100.0)),
        ("E44_C4", "cartouche", "direction/cartouches/E44_C4.svg", 'cartouche "C 4" --hc 100', generer_cartouche("C 4", 100.0)),
        ("E45_F7", "cartouche", "direction/cartouches/E45_F7.svg", 'cartouche "F 7" --hc 100', generer_cartouche("F 7", 100.0)),
        ("E47_M974", "cartouche", "direction/cartouches/E47_M974.svg", 'cartouche "M 974" --hc 100', generer_cartouche("M 974", 100.0)),
        # Panneaux D21a / D21b et ensembles (6)
        (
            "D21a_vert_droite_BEAUNE",
            "d21",
            "direction/d21/D21a_vert_droite_BEAUNE.svg",
            'd21 --sens droite --hb 100 --lame "vert:BEAUNE:18\\nCHALON S/ SAÔNE:45"',
            generer_d21_ensemble([LameD21("vert", ["BEAUNE:18", "CHALON S/ SAÔNE:45"])], "droite", 100.0),
        ),
        (
            "D21a_blanc_gauche_NUITS",
            "d21",
            "direction/d21/D21a_blanc_gauche_NUITS.svg",
            'd21 --sens gauche --hb 100 --lame "blanc:NUITS-ST-GEORGES:6\\n~Zone d\'activités:1,5"',
            generer_d21_ensemble([LameD21("blanc", ["NUITS-ST-GEORGES:6", "~Zone d'activités:1,5"])], "gauche", 100.0),
        ),
        (
            "D21b_bleu_droite_A31",
            "d21",
            "direction/d21/D21b_bleu_droite_A31.svg",
            'd21 --sens droite --hb 100 --cartouche "A 31" --lame "bleu:~LYON\\n~DIJON"',
            generer_d21_ensemble([LameD21("bleu", ["~LYON", "~DIJON"])], "droite", 100.0, ["A 31"]),
        ),
        (
            "D21b_jaune_droite_DEVIATION",
            "d21",
            "direction/d21/D21b_jaune_droite_DEVIATION.svg",
            'd21 --sens droite --hb 100 --lame "jaune:AUTUN\\n~Itinéraire Bis"',
            generer_d21_ensemble([LameD21("jaune", ["AUTUN", "~Itinéraire Bis"])], "droite", 100.0),
        ),
        (
            "D21a_ensemble_D974_droite",
            "d21",
            "direction/d21/D21a_ensemble_D974_droite.svg",
            'd21 --sens droite --hb 100 --cartouche "D 974" --lame "vert:BEAUNE:18\\nCHALON S/ SAÔNE:45" --lame "blanc:NUITS-ST-GEORGES:6\\n~Gevrey-Chambertin:12"',
            generer_d21_ensemble(
                [
                    LameD21("vert", ["BEAUNE:18", "CHALON S/ SAÔNE:45"]),
                    LameD21("blanc", ["NUITS-ST-GEORGES:6", "~Gevrey-Chambertin:12"]),
                ],
                "droite",
                100.0,
                ["D 974"],
            ),
        ),
        (
            "D21b_ensemble_A31_E15_gauche",
            "d21",
            "direction/d21/D21b_ensemble_A31_E15_gauche.svg",
            'd21 --sens gauche --hb 100 --cartouche "E 15" --cartouche "A 31" --lame "bleu:~LYON\\n~Péage" --lame "vert:BEAUNE"',
            generer_d21_ensemble(
                [
                    LameD21("bleu", ["~LYON", "~Péage"]),
                    LameD21("vert", ["BEAUNE"]),
                ],
                "gauche",
                100.0,
                ["E 15", "A 31"],
            ),
        ),
        # Présignalisation courante D43 (2)
        (
            "D43_carrefour_D974",
            "d43",
            "direction/d43/D43_carrefour_D974.svg",
            'd43 --hb 100 --cartouche "D 974" --registre "vert:haut:DIJON" --registre "blanc:droite:NUITS-ST-GEORGES\\n~Zone artisanale" --registre "blanc:gauche:CHAMBŒUF"',
            generer_d43(
                [
                    RegistreD43("vert", "haut", ["DIJON"]),
                    RegistreD43("blanc", "droite", ["NUITS-ST-GEORGES", "~Zone artisanale"]),
                    RegistreD43("blanc", "gauche", ["CHAMBŒUF"]),
                ],
                100.0,
                ["D 974"],
            ),
        ),
        (
            "D43_rabattement_A31",
            "d43",
            "direction/d43/D43_rabattement_A31.svg",
            'd43 --hb 100 --registre "bleu:haut-droite:~[A 31] LYON" --registre "vert:haut:BEAUNE"',
            generer_d43(
                [
                    RegistreD43("bleu", "haut-droite", ["~[A 31] LYON"]),
                    RegistreD43("vert", "haut", ["BEAUNE"]),
                ],
                100.0,
            ),
        ),
        # Diagrammatiques D42b / D42a (3)
        (
            "D42b_giratoire_3branches",
            "d42",
            "direction/d42/D42b_giratoire_3branches.svg",
            'd42b --hb 100 --distance "150 m" --branche="-90:blanc:[D 970] AUTUN" --branche "0:vert:[D 974] DIJON" --branche "90:bleu:~[A 31] LYON" --branche "90:blanc:~Gevrey-Chambertin"',
            generer_d42(
                [
                    BrancheD42(-90.0, [BlocD42("blanc", ["[D 970] AUTUN"])]),
                    BrancheD42(0.0, [BlocD42("vert", ["[D 974] DIJON"])]),
                    BrancheD42(90.0, [BlocD42("bleu", ["~[A 31] LYON"]), BlocD42("blanc", ["~Gevrey-Chambertin"])]),
                ],
                True,
                100.0,
                "150 m",
                False,
            ),
        ),
        (
            "D42b_giratoire_4branches",
            "d42",
            "direction/d42/D42b_giratoire_4branches.svg",
            'd42b --hb 100 --distance "100 m" --encoche-distance --branche="-90:blanc:NOLAY" --branche="-35:vert:BEAUNE" --branche "35:vert:DIJON" --branche "90:blanc:SEURRE\\n~Zone industrielle"',
            generer_d42(
                [
                    BrancheD42(-90.0, [BlocD42("blanc", ["NOLAY"])]),
                    BrancheD42(-35.0, [BlocD42("vert", ["BEAUNE"])]),
                    BrancheD42(35.0, [BlocD42("vert", ["DIJON"])]),
                    BrancheD42(90.0, [BlocD42("blanc", ["SEURRE", "~Zone industrielle"])]),
                ],
                True,
                100.0,
                "100 m",
                True,
            ),
        ),
        (
            "D42a_carrefour_croix",
            "d42",
            "direction/d42/D42a_carrefour_croix.svg",
            'd42a --hb 100 --distance "150 m" --branche="-90:blanc:NOLAY\\n~Hôpital" --branche "0:vert:BEAUNE" --branche "90:blanc:SEURRE"',
            generer_d42(
                [
                    BrancheD42(-90.0, [BlocD42("blanc", ["NOLAY", "~Hôpital"])]),
                    BrancheD42(0.0, [BlocD42("vert", ["BEAUNE"])]),
                    BrancheD42(90.0, [BlocD42("blanc", ["SEURRE"])]),
                ],
                False,
                100.0,
                "150 m",
                False,
            ),
        ),
    ]

    if dossier.exists():
        shutil.rmtree(dossier)

    entrees: list[dict] = []
    for code, famille, rel, cmd, (svg, meta) in taches:
        cible = RACINE / rel
        ecrire_svg(cible, svg)
        octets = cible.read_bytes()
        root = ET.fromstring(octets)
        larg_reel, haut_reel = meta["dimensions_reelles_mm"]
        couleurs = sorted({c.lower() for c in COULEUR_RE.findall(svg)})
        entree = {
            "code": code,
            "famille": famille,
            "type_iisr": meta["type_iisr"],
            "chemin": rel,
            "largeur_mm_svg": round(larg_reel / MM_REEL_PAR_MM_SVG, 3),
            "hauteur_mm_svg": round(haut_reel / MM_REEL_PAR_MM_SVG, 3),
            "dimensions_reelles_mm": [larg_reel, haut_reel],
            "viewbox": root.attrib.get("viewBox"),
            "polices": meta["polices"],
            "couleurs": couleurs,
            "commande_generation": cmd,
            "taille_octets": len(octets),
            "sha256": hashlib.sha256(octets).hexdigest(),
        }
        if "hb_mm" in meta:
            entree["hb_mm"] = meta["hb_mm"]
        if "hc_mm" in meta:
            entree["hc_mm"] = meta["hc_mm"]
        entrees.append(entree)

    entrees.sort(key=lambda e: e["chemin"])
    catalogue = {
        "description": "Panneaux directionnels SVG vectoriels (IISR 5e partie : cartouches E41–E47, D21, D42, D43) à l'échelle 1:5 Cerema, textes entièrement vectorisés.",
        "references": "donnees/signalisation-directionnelle-iisr.json",
        "polices_sources": [
            "polices/typoroute/ttf/Typoroute2002-L1_100.ttf (SIL OFL 1.1)",
            "polices/provisoires-iisr/IISR2002-L2-provisoire.ttf (Etalab-2.0)",
            "polices/provisoires-iisr/IISR2002-L4-clair-provisoire.ttf (Etalab-2.0)",
            "polices/provisoires-iisr/IISR2002-L4-fonce-provisoire.ttf (Etalab-2.0)",
        ],
        "generateur": "outils/generer-direction.py (GPL-2.0-or-later)",
        "nombre_panneaux": len(entrees),
        "panneaux": entrees,
    }
    catalogue_path.write_text(json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Lot directionnel généré : {len(entrees)} fichiers dans direction/.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Génère des panneaux directionnels IISR (5e partie) en SVG pur.")
    sub = parser.add_subparsers(dest="commande", required=True)

    p_cart = sub.add_parser("cartouche", help="Cartouche E41–E47.")
    p_cart.add_argument("numero", help="Identifiant de route (ex. 'D 974', 'A 31', 'M 974').")
    p_cart.add_argument("--type", dest="type_cart", help="Forcer le type (E41, E42, E43, E44, E45, E47).")
    p_cart.add_argument("--hc", type=float, default=100.0, help="Hauteur de composition Hc en mm réels.")
    p_cart.add_argument("-o", "--sortie", type=Path, required=True)

    p_d21 = sub.add_parser("d21", help="Lame D21a/D21b ou ensemble vertical de lames.")
    p_d21.add_argument("--sens", choices=("droite", "gauche"), default="droite")
    p_d21.add_argument("--hb", type=float, default=100.0)
    p_d21.add_argument("--cartouche", action="append", default=[])
    p_d21.add_argument("--lame", action="append", required=True, help="Format 'fond:mention1\\nmention2'.")
    p_d21.add_argument("--conserver-ordre", action="store_true")
    p_d21.add_argument("-o", "--sortie", type=Path, required=True)

    p_d43 = sub.add_parser("d43", help="Panneau de présignalisation courante D43.")
    p_d43.add_argument("--hb", type=float, default=100.0)
    p_d43.add_argument("--cartouche", action="append", default=[])
    p_d43.add_argument("--registre", action="append", required=True, help="Format 'fond:direction:mention1\\nmention2'.")
    p_d43.add_argument("-o", "--sortie", type=Path, required=True)

    for cmd_nom, aide in (("d42b", "Giratoire diagrammatique D42b."), ("d42a", "Carrefour plan diagrammatique D42a.")):
        p_d42 = sub.add_parser(cmd_nom, help=aide)
        p_d42.add_argument("--hb", type=float, default=100.0)
        p_d42.add_argument("--distance", default="150 m")
        p_d42.add_argument("--encoche-distance", action="store_true")
        p_d42.add_argument("--branche", action="append", required=True, help="Format 'angle:fond:ligne1\\nligne2'.")
        p_d42.add_argument("-o", "--sortie", type=Path, required=True)

    sub.add_parser("lot", help="Génère les 18 fichiers du lot directionnel par défaut dans direction/.")

    args = parser.parse_args()
    if args.commande == "lot":
        produire_lot_defaut()
        return 0
    if args.commande == "cartouche":
        svg, _ = generer_cartouche(args.numero, args.hc, args.type_cart)
    elif args.commande == "d21":
        lames = [_parser_lame_cli(s) for s in args.lame]
        svg, _ = generer_d21_ensemble(lames, args.sens, args.hb, args.cartouche, args.conserver_ordre)
    elif args.commande == "d43":
        regs = [_parser_registre_cli(s) for s in args.registre]
        svg, _ = generer_d43(regs, args.hb, args.cartouche)
    elif args.commande in ("d42b", "d42a"):
        branches = _parser_branches_cli(args.branche)
        svg, _ = generer_d42(branches, args.commande == "d42b", args.hb, args.distance, args.encoche_distance)
    else:
        return 2

    ecrire_svg(args.sortie, svg)
    print(f"Généré : {args.sortie}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
