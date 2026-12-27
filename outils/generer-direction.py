#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Génère des panneaux de signalisation directionnelle français (IISR 5e partie) en SVG pur.

Familles prises en charge :
- Cartouches d'identification de route `E41` à `E47` (rocade `E46` : « {SU4} » ou « {SU4} rocade »)
- Panneaux de position à pointe de flèche `D21a` (avec distance) et `D21b` (sans distance),
  en lame simple ou en ensemble aligné avec cartouche(s) `E40`
- Panneaux de présignalisation courante `D43` (registres superposés et flèches normalisées)
- Panneaux de confirmation `D61a`/`D61b` (avec distances) et `D62a` à `D62d` (sans distance,
  flèches d'affectation de voies pour `D62c` et `D62d`)
- Panneaux de localisation `E31` (lieu traversé), `E32` (cours d'eau), `E33a` (parc ou espace
  protégé), `E33b` (commune d'un parc), `E34a` à `E34d` (entrée et sortie d'une aire), `E36a`
  (département) et `E36b` (région)
- Entrée et sortie d'agglomération `EB10` et `EB20`, avec cartouche et mention de la commune
- Panneaux de présignalisation diagrammatique `D42a` (carrefour plan) et `D42b` (giratoire)

Toutes les mentions sont composées avec `Typoroute2002-L1_100.ttf` (fonds clairs) et les
polices provisoires IISR (`L2`, `L4` clair/foncé), puis entièrement vectorisées en `<path>`
(zéro `<text>`). Échelle physique identique aux SVG officiels du Cerema : 1:5
(`20 unités SVG = 1 mm réel`, `1 mm SVG = 5 mm réels`).

Les panneaux D, E et EB prennent les dimensions du tableau de l'IISR (1re partie, art. 5-3 § 2) : textes,
flèches, listels et cartouches gardent leur taille et l'espace en plus entoure le contenu (`--ajuste` pour
garder les dimensions exactes de la composition). Les cartouches E40 seuls ne sont pas concernés.

Dépendances :
- Python 3 + `fontTools` (`/usr/bin/python3` si installé via `python3-fonttools`)
- `hb-shape` (paquet `libharfbuzz-bin`) recommandé pour le crénage OpenType (`kern`, `calt`)

Syntaxe des mentions : `~` italique L4, `~~` italique secondaire, `:18` distance, `[D 970]`
cartouche en encart, `{SC17}`, `{SU2}`, `{SU4}`, `{SU5}` symbole (en début ou fin de mention),
`S^T` caractères en exposant (jusqu'à l'espace suivante).

Exemples :
    /usr/bin/python3 outils/generer-direction.py lot
    /usr/bin/python3 outils/generer-direction.py cartouche "D 974" --hc 100 -o E43_D974.svg
    /usr/bin/python3 outils/generer-direction.py d21 --sens droite --hb 100 \\
        --cartouche "D 974" --lame "vert:CHALON S/ SAÔNE:52\\nBEAUNE:22" \\
        --lame "blanc:NUITS S^T GEORGES:6" -o D21_D974.svg
    /usr/bin/python3 outils/generer-direction.py d43 --hb 100 \\
        --registre "vert:haut:DIJON" \\
        --registre "blanc:droite:NUITS S^T GEORGES\\n~zone artisanale" -o D43.svg
    /usr/bin/python3 outils/generer-direction.py d42b --hb 100 --distance "150 m" \\
        --branche="-90:blanc:[D 970] AUTUN" \\
        --branche "0:vert:[D 974] DIJON" \\
        --branche "90:bleu:~A 31 {SC17}" -o D42b.svg
    /usr/bin/python3 outils/generer-direction.py d61a --hb 100 --cartouche "D 974" \\
        --registre "vert:BEAUNE:38" --registre "blanc:NUITS S^T GEORGES:22" -o D61a.svg
    /usr/bin/python3 outils/generer-direction.py d62c --cartouche "A 31" \\
        --registre "bleu:DIJON" --registre "bleu:NUITS S^T GEORGES" --fleches 2 -o D62c.svg
    /usr/bin/python3 outils/generer-direction.py e31 "mont Afrique\\n~~altitude 600 m" -o E31.svg
    /usr/bin/python3 outils/generer-direction.py e31 "Clos de Vougeot" --symbole ID16a -o E31_ID16a.svg
    /usr/bin/python3 outils/generer-direction.py e32 "La Saône" -o E32.svg
    /usr/bin/python3 outils/generer-direction.py e33a "PARC NATUREL RÉGIONAL\\n_DU_ MORVAN" \\
        --ideogramme ID15a22 -o E33a.svg
    /usr/bin/python3 outils/generer-direction.py e34d "aire de\\nGevrey-Chambertin" --cartouche "A 31" -o E34d.svg
    /usr/bin/python3 outils/generer-direction.py e36a "département\\nde la Côte d'Or" --logo logo.svg -o E36a.svg
    /usr/bin/python3 outils/generer-direction.py eb10 "GAMAY" --commune "de SAINT-AUBIN" --cartouche "D 906" -o EB10.svg
"""

from __future__ import annotations

import argparse
from collections.abc import Callable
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
from fontTools.svgLib.path import parse_path
from fontTools.ttLib import TTFont

RACINE = Path(__file__).resolve().parent.parent
DOSSIER_POLICES_TYPO = RACINE / "polices" / "typoroute" / "ttf"
DOSSIER_POLICES_PROV = RACINE / "polices" / "provisoires-iisr"
DOSSIER_SIGNAUX = RACINE / "signaux"

CHEMINS_POLICES: dict[str, Path] = {
    "L1": DOSSIER_POLICES_TYPO / "Typoroute2002-L1_100.ttf",
    "L2": DOSSIER_POLICES_PROV / "IISR2002-L2-provisoire.ttf",
    "L4-clair": DOSSIER_POLICES_PROV / "IISR2002-L4-clair-provisoire.ttf",
    "L4-fonce": DOSSIER_POLICES_PROV / "IISR2002-L4-fonce-provisoire.ttf",
    "L5": DOSSIER_POLICES_PROV / "IISR2002-L5-provisoire.ttf",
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
MARRON = "#826500"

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
    # Localisation seulement : noir pour E31 et E32, marron pour E33 (absents d'ORDRE_COULEURS, donc refusés sur les panneaux D).
    "noir": {
        "fond": NOIR,
        "listel": None,
        "texte": BLANC,
        "police_droite": "L2",
        "police_italique": "L4-fonce",
        "est_fonce": True,
    },
    "marron": {
        "fond": MARRON,
        "listel": BLANC,
        "texte": BLANC,
        "police_droite": "L2",
        "police_italique": "L4-fonce",
        "est_fonce": True,
    },
}

# Types de cartouches (Arrêté du 24/11/1967, art. 5-7 § B, p. 47 ; annexe panneaux p. 38).
STYLES_CARTOUCHE: dict[str, dict[str, object]] = {
    "E41": {"fond": VERT, "texte": BLANC, "listel": None, "police": "L2", "est_fonce": True},
    "E42": {"fond": ROUGE, "texte": BLANC, "listel": None, "police": "L2", "est_fonce": True},
    "E43": {"fond": JAUNE, "texte": NOIR, "listel": None, "police": "L1", "est_fonce": False},
    "E44": {"fond": BLANC, "texte": NOIR, "listel": CONTOUR, "police": "L1", "est_fonce": False},
    "E45": {"fond": VERT, "texte": BLANC, "listel": None, "police": "L2", "est_fonce": True},
    "E46": {"fond": BLANC, "texte": NOIR, "listel": CONTOUR, "police": "L4-clair", "est_fonce": False},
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
# Symboles insérables dans une mention, et recoloration aux teintes du générateur.
SYMBOLES: dict[str, str] = {
    "SC17": "symboles/sc/SC17.svg",
    "SU2": "symboles/su-se/SU2.svg",
    "SU4": "symboles/su-se/SU4.svg",
    "SU5": "symboles/su-se/SU5.svg",
}
# Symboles d'un panneau E31 : rocade, et patrimoine (arrêté du 24/11/1967, idéogrammes ID16).
SYMBOLES_E31: dict[str, str] = {
    "SU4": SYMBOLES["SU4"],
    "ID16A": "ideogrammes/ID16a.svg",
    "ID16B": "ideogrammes/ID16b.svg",
    "ID16D": "ideogrammes/ID16d.svg",
    "ID16E": "ideogrammes/ID16e.svg",
}
# Vagues du panneau E32 : trois tracés de `E31b.svg` (ancien nom du panneau) et leur boîte.
VAGUES_E32 = ("localisation/e/E31b.svg", ("path15", "path16", "path17"), (2701.0, 11262.0, 2386.0, 1530.0))
CARTOUCHE_ROCADE_RE = re.compile(r"^\{SU4\}\s*(.*)$", re.IGNORECASE)
COULEURS_SYMBOLES = {"#0000ff": BLEU, "#ffff00": JAUNE}
# Élément hors texte (encart de cartouche `[…]` ou symbole `{…}`) en début ou en fin de mention.
_ELEMENT = r"(?:\[(?P<encart>[^\]]+)\]|\{(?P<symbole>[A-Za-z0-9]+)\})"
ELEMENT_DEBUT_RE = re.compile(rf"^{_ELEMENT}\s*")
ELEMENT_FIN_RE = re.compile(rf"\s*{_ELEMENT}$")
EXPOSANT_RE = re.compile(r"\^([^\s^]*)")

# Lame D21 à pointe pleine : ratios relevés sur `signaux/temporaire/kd/KD21a.svg` (H = hauteur de lame).
EPAULE_D21 = 0.55  # recul de l'épaule par rapport à l'extrémité de la lame
SOMMET_EXT_D21 = 0.70  # avancée du sommet virtuel extérieur depuis l'épaule
SOMMET_INT_D21 = 0.35  # avancée du sommet vif intérieur depuis l'épaule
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
    if CARTOUCHE_ROCADE_RE.match(nettoye):
        return "E46"
    if nettoye[0] in PREFIXE_VERS_CARTOUCHE:
        return PREFIXE_VERS_CARTOUCHE[nettoye[0]]
    raise ValueError(f"Impossible de déduire le type de cartouche pour {numero!r} ; préciser --type.")


def normaliser_texte(texte: str, police: str) -> str:
    """Normalise apostrophes/espaces ; met en majuscules L1/L2 sauf unités après un chiffre."""
    texte = texte.replace("'", "’").replace("\u00a0", " ").replace("\u202f", " ")
    if police in ("L4-clair", "L4-fonce", "L5"):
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
    # Exposant : caractères réduits de deux gammes (IISR-5, art. 81-1 § A.b), alignés par le haut.
    hauteur_exp_u = gamme_inferieure(gamme_inferieure(hauteur_capitale_u / UNITES_PAR_MM_REEL)) * UNITES_PAR_MM_REEL

    # [(nom_glyphe, x, y, échelle)] ; x et y en unités SVG (ligne de base courante y=0).
    glyphes: list[tuple[str, float, float, float]] = []
    x_courant = 0.0

    # `re.split` avec groupe capturant : les rangs impairs sont les exposants.
    for rang, passage in enumerate(EXPOSANT_RE.split(texte_norm)):
        est_exposant = rang % 2 == 1
        ech = hauteur_exp_u / cap_height if est_exposant else echelle
        dy_base = -(hauteur_capitale_u - hauteur_exp_u) if est_exposant else 0.0

        # Dans L2 provisoire, S/ et /S sont stockés en glyphes nommés `sur_symbol` / `sous_symbol`.
        if cle_police == "L2" and SUR_SOUS_RE.search(passage):
            segments = SUR_SOUS_RE.split(passage)
        else:
            segments = [passage]

        for seg in segments:
            if not seg:
                continue
            if cle_police == "L2" and seg.upper() in ("S/", "/S"):
                nom_sym = "sur_symbol" if seg.upper() == "S/" else "sous_symbol"
                if nom_sym not in glyph_set:
                    raise ValueError(f"Glyphe spécial absent de {cle_police} : {nom_sym}")
                glyphes.append((nom_sym, x_courant, dy_base, ech))
                x_courant += float(hmtx[nom_sym][0]) * ech
            else:
                morceau = _shaper_morceau(font, chemin, seg, cle_police)
                for nom, x_pos, y_pos, _ in morceau:
                    glyphes.append((nom, x_courant + x_pos * ech, dy_base - y_pos * ech, ech))
                x_courant += sum(it[3] for it in morceau) * ech

    svg_pen = SVGPathPen(glyph_set)
    bounds_pen = BoundsPen(glyph_set)
    for nom, x_u, y_u, ech in glyphes:
        if nom not in glyph_set:
            continue
        mat = (ech, 0.0, 0.0, -ech, x_u, y_u)
        glyph_set[nom].draw(TransformPen(svg_pen, mat))
        glyph_set[nom].draw(TransformPen(bounds_pen, mat))

    d = svg_pen.getCommands()
    if not d or bounds_pen.bounds is None:
        raise ValueError(f"Aucun contour généré pour {texte!r} ({cle_police}).")
    return d, bounds_pen.bounds, x_courant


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


def chemins_lame_d21(
    x0: float,
    y0: float,
    w: float,
    h: float,
    sens: str,
    r_talon: float,
    ep: float,
) -> tuple[str, str]:
    """Contour extérieur (listel) et fond intérieur d'une lame D21 à pointe pleine (cf. KD21a)."""
    cy = y0 + h / 2.0
    y_b = y0 + h
    x_sh = x0 + w - EPAULE_D21 * h  # épaule, commune aux deux contours

    # Direction du bord oblique extérieur, de l'épaule vers le sommet virtuel.
    lg = math.hypot(SOMMET_EXT_D21, 0.50)
    ux, uy = SOMMET_EXT_D21 / lg, 0.50 / lg
    x_som = x_sh + SOMMET_EXT_D21 * h
    theta = math.atan2(0.50, SOMMET_EXT_D21)  # inclinaison du bord sur l'horizontale
    r_p = 0.208 * h
    d_p = r_p / math.tan(theta)  # longueur de tangence depuis le sommet
    r_sh = 0.08 * h
    d_sh = r_sh * math.tan(theta / 2.0)

    def mx(x: float) -> str:
        return f"{x if sens == 'droite' else 2.0 * x0 + w - x:.1f}"

    sweep = "1" if sens == "droite" else "0"

    def arc(r: float, ex: float, ey: float) -> str:
        if r <= 0.1:
            return f"L {mx(ex)},{ey:.1f}"
        return f"A {r:.1f},{r:.1f} 0 0 {sweep} {mx(ex)},{ey:.1f}"

    def talon(x_g: float, y_h: float, y_bas: float, r: float) -> list[str]:
        return [
            f"L {mx(x_g + r)},{y_bas:.1f}",
            arc(r, x_g, y_bas - r),
            f"L {mx(x_g)},{y_h + r:.1f}",
            arc(r, x_g + r, y_h),
            "Z",
        ]

    exterieur = [
        f"M {mx(x0 + r_talon)},{y0:.1f}",
        f"L {mx(x_sh - d_sh)},{y0:.1f}",
        arc(r_sh, x_sh + d_sh * ux, y0 + d_sh * uy),
        f"L {mx(x_som - d_p * ux)},{cy - d_p * uy:.1f}",
        arc(r_p, x_som - d_p * ux, cy + d_p * uy),
        f"L {mx(x_sh + d_sh * ux)},{y_b - d_sh * uy:.1f}",
        arc(r_sh, x_sh - d_sh, y_b),
        *talon(x0, y0, y_b, r_talon),
    ]
    r_int = max(r_talon - ep, 0.0)
    interieur = [
        f"M {mx(x0 + ep + r_int)},{y0 + ep:.1f}",
        f"L {mx(x_sh)},{y0 + ep:.1f}",
        f"L {mx(x_sh + SOMMET_INT_D21 * h)},{cy:.1f}",
        f"L {mx(x_sh)},{y_b - ep:.1f}",
        *talon(x0 + ep, y0 + ep, y_b - ep, r_int),
    ]
    return " ".join(exterieur), " ".join(interieur)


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


def _normaliser_panneaux(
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


def _dimensions_panneaux(panneaux: list[tuple[float, float]]) -> list[list[float]]:
    """Métadonnée `dimensions_panneaux_mm` à partir des (longueur, hauteur) en unités SVG."""
    return [[round(w / UNITES_PAR_MM_REEL, 1), round(h / UNITES_PAR_MM_REEL, 1)] for w, h in panneaux]


@dataclass
class MentionSpec:
    texte: str
    italique: bool = False
    secondaire: bool = False
    distance: str | None = None
    # Éléments hors texte, de gauche à droite : ("encart", numéro) ou ("symbole", code).
    avant: list[tuple[str, str]] = field(default_factory=list)
    apres: list[tuple[str, str]] = field(default_factory=list)


def parser_mention(brut: str) -> MentionSpec:
    """Analyse une mention compacte (ex. « ~[A 31] LYON:18 », « {SU2} AUTUN », « ~~Zone nord »)."""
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

    def element(m: re.Match) -> tuple[str, str]:
        if m.group("encart") is not None:
            return ("encart", m.group("encart").strip())
        code = m.group("symbole").upper()
        if code not in SYMBOLES:
            raise ValueError(f"Symbole inconnu : {code!r} (attendu : {', '.join(SYMBOLES)})")
        return ("symbole", code)

    avant: list[tuple[str, str]] = []
    apres: list[tuple[str, str]] = []
    while m := ELEMENT_DEBUT_RE.match(s):
        avant.append(element(m))
        s = s[m.end() :]
    while m := ELEMENT_FIN_RE.search(s):
        apres.insert(0, element(m))
        s = s[: m.start()]

    return MentionSpec(
        texte=s.strip(),
        italique=italique,
        secondaire=secondaire,
        distance=distance,
        avant=avant,
        apres=apres,
    )


_CACHE_SYMBOLES: dict[str, tuple[float, float, str, list[str]]] = {}


def _lire_symbole(chemin: Path) -> tuple[float, float, str, list[str]]:
    """Lit (largeur, hauteur, translation du groupe, balises <path>) d'un symbole SVG du dépôt."""
    racine = ET.parse(chemin).getroot()
    _, _, larg, haut = (float(v) for v in racine.attrib["viewBox"].split())
    translations: list[str] = []
    traces: list[str] = []
    for elem in list(racine.iter())[1:]:
        balise = elem.tag.rsplit("}", 1)[-1]
        if balise == "g":
            if "transform" in elem.attrib:
                translations.append(elem.attrib["transform"])
        elif balise == "path":
            attributs = []
            for nom in ("fill", "stroke", "stroke-width", "stroke-linejoin", "d"):
                if nom in elem.attrib:
                    valeur = COULEURS_SYMBOLES.get(elem.attrib[nom].lower(), elem.attrib[nom])
                    attributs.append(f'{nom}="{valeur}"')
            traces.append(f"    <path {' '.join(attributs)} />")
        else:
            raise ValueError(f"Élément <{balise}> non pris en charge dans {chemin.name}.")
    return larg, haut, " ".join(translations), traces


def _charger_symbole(code: str) -> tuple[float, float, str, list[str]]:
    """Symbole insérable dans une mention ou sur un panneau E31, avec cache."""
    if code not in _CACHE_SYMBOLES:
        _CACHE_SYMBOLES[code] = _lire_symbole(DOSSIER_SIGNAUX / {**SYMBOLES, **SYMBOLES_E31}[code])
    return _CACHE_SYMBOLES[code]


def _dessiner_symbole(code: str, x: float, y: float, hauteur_u: float) -> list[str]:
    """Dessine un symbole de hauteur `hauteur_u` dont le coin haut-gauche est en (x, y)."""
    _, haut, translation, chemins = _charger_symbole(code)
    transformation = f"translate({x:.1f},{y:.1f}) scale({hauteur_u / haut:.6f}) {translation}"
    return [f'  <g transform="{transformation}" stroke-width="28.222">', *chemins, "  </g>"]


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

    rocade = CARTOUCHE_ROCADE_RE.match(numero.strip()) if code == "E46" else None
    if code == "E46" and rocade is None:
        raise ValueError("Un cartouche E46 s'écrit « {SU4} » ou « {SU4} dénomination ».")
    jetons = [j for j in numero.strip().split() if j]
    if rocade:  # symbole de rocade, puis dénomination éventuelle d'un seul tenant
        jetons = [rocade.group(1)] if rocade.group(1) else []
        police = police if jetons else ""
        h_txt = 0.525 * h  # proportions de l'exemple « périphérique » (IISR-5, annexe 24, p. 109)
    gap_jeton = 0.45 * h_txt
    pieces: list[tuple[str, float, float]] = []
    h_symbole = 0.76 * h if rocade else 0.0
    larg_txt = h_symbole + (0.60 * h_txt if rocade and jetons else 0.0)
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
        ep = max(0.03 * hc_u, 16.0)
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
    if rocade:
        balises.extend(_dessiner_symbole("SU4", x_depart, y0 + (h - h_symbole) / 2.0, h_symbole))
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
        "polices": [police] if police else [],
        "hc_mm": hc_mm,
    }
    return svg, meta


def _mesurer_mention(
    spec: MentionSpec,
    fond: str,
    hc_mm: float,
) -> tuple[float, float, str, dict]:
    """Mesure une ligne de mention (encarts, symboles, texte, distance) et prépare ses données."""
    style = STYLES_FOND[fond]
    fond_hex = str(style["fond"])
    hc_ligne_mm = gamme_inferieure(hc_mm) if spec.secondaire else hc_mm
    h_cap_u = hc_ligne_mm * UNITES_PAR_MM_REEL
    hc_ref_u = hc_mm * UNITES_PAR_MM_REEL
    cle_police = str(style["police_italique"] if spec.italique else style["police_droite"])
    polices_utilisees: set[str] = set()

    def mesurer(genre: str, valeur: str) -> dict:
        if genre == "symbole":
            larg, haut, _, _ = _charger_symbole(valeur)
            h_sym = 1.50 * h_cap_u
            return {"type": "symbole", "code": valeur, "w": larg * h_sym / haut, "h": h_sym}
        _, w_e, h_e, _, p_e = construire_cartouche_elements(
            valeur, hc_ligne_mm, mode="encart", fond_parent=fond_hex, echelle_texte=0.78
        )
        polices_utilisees.update({p_e} - {""})
        return {"type": "encart", "num": valeur, "w": w_e, "h": h_e, "hc_mm": hc_ligne_mm}

    elements = [mesurer(*e) for e in spec.avant]
    if spec.texte:
        d_txt, (xmin, _, xmax, _), _ = vectoriser_ligne(cle_police, spec.texte, h_cap_u)
        polices_utilisees.add(cle_police)
        elements.append({"type": "texte", "d": d_txt, "xmin": xmin, "w": xmax - xmin, "h": h_cap_u})
    elements += [mesurer(*e) for e in spec.apres]
    if not elements:
        raise ValueError("Mention vide (ni texte, ni symbole, ni encart).")

    info_dist = None
    if spec.distance:
        # La distance d'une mention italique est composée dans la même police L4.
        polices_utilisees.add(cle_police)
        d_dist, (dmin, _, dmax, _), _ = vectoriser_ligne(cle_police, spec.distance, h_cap_u)
        info_dist = (d_dist, dmin, dmax - dmin)

    gap_encart = 0.42 * hc_ref_u
    largeur = sum(e["w"] for e in elements) + gap_encart * (len(elements) - 1)
    # Un symbole déborde de part et d'autre de la ligne sans en augmenter la hauteur.
    h_vis = max([h_cap_u] + [e["h"] for e in elements if e["type"] == "encart"])
    data = {
        "spec": spec,
        "h_cap_u": h_cap_u,
        "elements": elements,
        "largeur": largeur,
        "gap_encart": gap_encart,
        "a_symbole": any(e["type"] == "symbole" for e in elements),
        "info_dist": info_dist,
        "polices": polices_utilisees,
    }
    return largeur, h_vis, cle_police, data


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
    ty = centre_y + float(data["h_cap_u"]) / 2.0
    balises: list[str] = []
    x_cur = x_gauche

    for elem in data["elements"]:
        if elem["type"] == "texte":
            tx = x_cur - float(elem["xmin"])
            balises.append(f'  <path fill="{texte_hex}" stroke="none" transform="translate({tx:.1f},{ty:.1f})" d="{elem["d"]}" />')
        elif elem["type"] == "symbole":
            balises.extend(_dessiner_symbole(elem["code"], x_cur, centre_y - elem["h"] / 2.0, elem["h"]))
        else:
            b_e, _, _, _, _ = construire_cartouche_elements(
                elem["num"],
                float(elem["hc_mm"]),
                x0=x_cur,
                y0=centre_y - float(elem["h"]) / 2.0,
                mode="encart",
                fond_parent=fond_hex,
                echelle_texte=0.78,
            )
            balises.extend(b_e)
        x_cur += float(elem["w"]) + float(data["gap_encart"])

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


def _refuser_cartouche_rocade(famille: str, cartouches: list[str]) -> None:
    """Le cartouche E46 n'est pas admis au-dessus des panneaux D21 et D43 (IISR-5, art. 99-4)."""
    if any(detecter_type_cartouche(c) == "E46" for c in cartouches):
        raise ValueError(f"Cartouche E46 non admis sur un panneau {famille} (IISR-5, art. 99-4).")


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
        polices.update({p_c} - {""})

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


def _verifier_ordre_distances(lame: LameD21) -> None:
    """Refuse des distances qui ne décroissent pas de haut en bas (IISR-5, art. 81-1 § C, p. 44)."""
    precedente: tuple[float, str] | None = None
    for brut in lame.mentions:
        distance = parser_mention(brut).distance
        if distance is None:
            continue
        m = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*(km|m)?", distance, re.I)
        km = float(m.group(1).replace(",", ".")) / (1000.0 if (m.group(2) or "").lower() == "m" else 1.0)
        if precedente is not None and km > precedente[0]:
            raise ValueError(
                f"Fond {lame.fond} : distances non décroissantes de haut en bas "
                f"({precedente[1]} puis {distance}) ; IISR-5, art. 81-1 § C."
            )
        precedente = (km, distance)


def generer_d21_ensemble(
    lames: list[LameD21],
    sens: str = "droite",
    hb_mm: float = 100.0,
    cartouches: list[str] | None = None,
    conserver_ordre: bool = False,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère une lame D21a/D21b ou un ensemble vertical de lames alignées."""
    if not lames:
        raise ValueError("Au moins une lame D21 est requise.")
    if sens not in ("droite", "gauche"):
        raise ValueError(f"Sens invalide : {sens!r}")

    lames_triees = list(lames) if conserver_ordre else sorted(lames, key=lambda l: ORDRE_COULEURS[l.fond])
    cartouches = cartouches or []
    _refuser_cartouche_rocade("D21", cartouches)

    # Préparation et mesure de chaque lame (avec son Hc propre selon son fond).
    infos_lames: list[dict] = []
    polices: set[str] = set()
    a_distance = False
    hc_max_mm = max(hc_pour_fond(hb_mm, l.fond) for l in lames_triees)
    hc_ref_u = hc_max_mm * UNITES_PAR_MM_REEL

    for lame in lames_triees:
        hc_mm = hc_pour_fond(hb_mm, lame.fond)
        hc_u = hc_mm * UNITES_PAR_MM_REEL
        ep_listel = 0.125 * hc_u
        marge_h = 0.50 * hc_u
        marge_v = 0.55 * hc_u
        interligne = 0.50 * hc_u
        _verifier_ordre_distances(lame)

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
        contenu = w_gauche_max + gap_dist + w_dist_max
        w_sans_pointe = ep_listel + 2.0 * marge_h + contenu
        w_min = w_sans_pointe + EPAULE_D21 * h_lame
        infos_lames.append(
            {
                "lame": lame,
                "hc_mm": hc_mm,
                "hc_u": hc_u,
                "ep_listel": ep_listel,
                "marge_h": marge_h,
                "interligne": interligne,
                "lignes": lignes_data,
                "h_lame": h_lame,
                "h_bloc": h_bloc,
                "w_sans_pointe": w_sans_pointe,
                "w_min": w_min,
            }
        )

    w_carts = 0.0
    if cartouches:
        _, w_carts, _, _ = _dessiner_rangee_cartouches(cartouches, hc_max_mm * 0.85, 0.0, 0.0)

    if not ajuste:

        def largeur_pour(hauteurs: list[float]) -> float:
            reculs = [EPAULE_D21 * h * UNITES_PAR_MM_REEL for h in hauteurs]
            largeurs = [i["w_sans_pointe"] + r for i, r in zip(infos_lames, reculs)]
            if cartouches:
                largeurs.append(w_carts + max(reculs))
            return max(largeurs) / UNITES_PAR_MM_REEL

        longueur, hauteurs = _normaliser_panneaux(
            [i["h_lame"] / UNITES_PAR_MM_REEL for i in infos_lames], largeur_pour, a_pointe=True
        )
        for info, hauteur in zip(infos_lames, hauteurs):
            info["h_lame"] = hauteur * UNITES_PAR_MM_REEL

    # Longueur commune : talons et pointes alignés ; les épaules dépendent de la hauteur de chaque lame.
    w_total = max(i["w_min"] for i in infos_lames) if ajuste else longueur * UNITES_PAR_MM_REEL
    recul_max = EPAULE_D21 * max(i["h_lame"] for i in infos_lames)
    if ajuste and cartouches and w_carts > w_total - recul_max:
        w_total = w_carts + recul_max

    # Calcul de la hauteur totale avec cartouche(s) éventuels au-dessus.
    balises_cart: list[str] = []
    h_cart = 0.0
    gap_cart = 0.28 * hc_ref_u if cartouches else 0.0
    if cartouches:
        # Cartouches centrés sur la partie rectangulaire commune à toutes les lames.
        centre = (w_total - recul_max) / 2.0
        balises_cart, _, h_cart, p_cart = _dessiner_rangee_cartouches(
            cartouches, hc_max_mm * 0.85, centre if sens == "droite" else recul_max + centre, 0.0
        )
        polices.update(p_cart)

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
        d_ext, d_int = chemins_lame_d21(0.0, y_cur, w_total, h_lame, sens, 0.34 * hc_u, ep)
        balises.append(f'  <path fill="{style["listel"]}" stroke="{CONTOUR}" stroke-width="10" d="{d_ext}" />')
        balises.append(f'  <path fill="{style["fond"]}" stroke="none" d="{d_int}" />')

        marge_h = float(info["marge_h"])
        recul = EPAULE_D21 * h_lame  # distance de l'épaule à l'extrémité de la pointe

        y_ligne = y_cur + (h_lame - float(info["h_bloc"])) / 2.0
        for wg, hv, data in info["lignes"]:
            w_dist = float(data["info_dist"][2]) if data["info_dist"] else 0.0
            if sens == "droite":
                x_texte = ep + marge_h
                x_dist_d = w_total - recul - 0.50 * hc_u
            else:
                # Pointe à gauche : distance côté pointe, mentions alignées à droite contre le talon.
                x_texte = w_total - ep - marge_h - wg
                x_dist_d = recul + 0.50 * hc_u + w_dist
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
        "dimensions_panneaux_mm": _dimensions_panneaux([(w_total, i["h_lame"]) for i in infos_lames]),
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
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau ou ensemble rectangulaire de présignalisation courante D43."""
    if not registres:
        raise ValueError("Au moins un registre D43 est requis.")
    cartouches = cartouches or []
    _refuser_cartouche_rocade("D43", cartouches)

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
                "fw": fw,
                "fh": fh,
                "lignes": lignes_data,
                "h_bloc": h_bloc,
                "h_reg": h_reg,
                "w_min": w_min,
            }
        )

    w_total = max(i["w_min"] for i in infos)
    if cartouches:
        _, w_carts, _, _ = _dessiner_rangee_cartouches(cartouches, hc_max_mm * 0.85, 0.0, 0.0)
        w_total = max(w_total, w_carts)
    if not ajuste:
        longueur, hauteurs = _normaliser_panneaux(
            [i["h_reg"] / UNITES_PAR_MM_REEL for i in infos], lambda _: w_total / UNITES_PAR_MM_REEL
        )
        w_total = longueur * UNITES_PAR_MM_REEL
        for info, hauteur in zip(infos, hauteurs):
            info["h_reg"] = hauteur * UNITES_PAR_MM_REEL

    balises_cart: list[str] = []
    h_cart = 0.0
    gap_cart = 0.28 * hc_ref_u if cartouches else 0.0
    if cartouches:
        balises_cart, _, h_cart, p_cart = _dessiner_rangee_cartouches(
            cartouches, hc_max_mm * 0.85, w_total / 2.0, 0.0
        )
        polices.update(p_cart)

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
        fleche_a_droite = reg.direction in ("haut", "droite", "haut-droite")

        x_fleche = w_total - ep - marge_h - fw if fleche_a_droite else ep + marge_h

        y_fleche = y_cur + (h_reg - fh) / 2.0
        b_fl, _, _ = chemin_fleche_d43(x_fleche, y_fleche, hc_u, reg.direction, str(style["texte"]))
        balises.append(b_fl)

        y_ligne = y_cur + (h_reg - float(info["h_bloc"])) / 2.0
        for wg, hv, data in info["lignes"]:
            # Flèche à droite : texte aligné à gauche ; flèche à gauche : texte aligné à droite.
            x_texte = ep + marge_h if fleche_a_droite else w_total - ep - marge_h - wg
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
        "dimensions_panneaux_mm": _dimensions_panneaux([(w_total, i["h_reg"]) for i in infos]),
    }
    return svg, meta


# Panneaux de confirmation (arrêté du 24/11/1967, art. 5-3 ; IISR-5, art. 83-8).
TYPES_D60: dict[str, dict] = {
    "D61a": {"fonds": ("bleu", "vert", "blanc"), "distances": True, "fleches": None, "hb": 100.0},
    "D61b": {"fonds": ("bleu",), "distances": True, "fleches": None, "hb": 200.0},
    "D62a": {"fonds": ("bleu", "vert", "blanc"), "distances": False, "fleches": None, "hb": 100.0},
    "D62b": {"fonds": ("bleu",), "distances": False, "fleches": None, "hb": 250.0},
    "D62c": {"fonds": ("bleu",), "distances": False, "fleches": "verticale", "hb": 250.0},
    "D62d": {"fonds": ("bleu",), "distances": False, "fleches": "coudee", "hb": 250.0},
}
CARTOUCHES_D60 = ("E41", "E42", "E43", "E44", "E46", "E47")
# Flèches d'affectation relevées sur `D62C.svg` et `D62D.svg` (en multiples de Hc).
FLECHE_D62C = [(1.18, 0.0), (1.21, 0.82), (0.0, 0.59), (1.5, 2.0), (3.0, 0.59), (1.79, 0.82), (1.82, 0.0)]
FLECHE_D62D = (  # pointe vers le bas à droite
    ("M", (0.401, 0.0)), ("L", (0.445, 1.224)), ("L", (1.047, 1.783)), ("L", (0.047, 2.367)),
    ("C", (0.012, 2.386), (0.0, 2.43), (0.018, 2.464)), ("C", (0.032, 2.489), (0.059, 2.503), (0.086, 2.502)),
    ("L", (2.019, 2.442)), ("C", (2.071, 2.44), (2.114, 2.398), (2.116, 2.345)), ("L", (2.176, 0.411)),
    ("C", (2.178, 0.371), (2.148, 0.338), (2.108, 0.335)), ("C", (2.08, 0.333), (2.054, 0.347), (2.041, 0.372)),
    ("L", (1.458, 1.372)), ("L", (1.095, 0.983)), ("L", (1.131, 0.0)),
)  # fmt: skip
ENTRAXE_FLECHES_D62 = 8.7  # entre axes de flèches voisines sur `D62C.svg` (en multiples de Hc)


@dataclass
class RegistreD60:
    fond: str
    mentions: list[str]


def _chemin_fleche_d62(x: float, y: float, hc_u: float, sens: str) -> str:
    """Flèche d'affectation de voie dont le coin haut-gauche est en (x, y) ; `sens` : bas, gauche ou droite."""
    if sens == "bas":
        commandes = [("M" if i == 0 else "L", p) for i, p in enumerate(FLECHE_D62C)]
    else:
        commandes = list(FLECHE_D62D)

    def point(u: float, v: float) -> str:
        if sens == "gauche":
            u = 2.178 - u
        return f"{x + u * hc_u:.1f},{y + v * hc_u:.1f}"

    return " ".join(f"{cmd} {' '.join(point(*p) for p in pts)}" for cmd, *pts in commandes) + " Z"


def _controler_d60(type_iisr: str, registres: list[RegistreD60], cartouches: list[str]) -> None:
    """Vérifie fonds, distances, nombre et ordre des mentions, et cartouches."""
    regles = TYPES_D60[type_iisr]
    if not registres:
        raise ValueError(f"Au moins un registre est requis pour un panneau {type_iisr}.")
    par_fond: dict[str, list[str]] = {}
    for reg in registres:
        if reg.fond not in regles["fonds"]:
            raise ValueError(f"{type_iisr} : fond {reg.fond} interdit (attendu : {', '.join(regles['fonds'])}).")
        if not reg.mentions:
            raise ValueError(f"{type_iisr} : registre {reg.fond} sans mention.")
        par_fond.setdefault(reg.fond, []).extend(reg.mentions)

    total = 0
    for fond, mentions in par_fond.items():
        principales = [s for s in map(parser_mention, mentions) if not s.secondaire]
        total += len(principales)
        if len(principales) > 4:
            raise ValueError(f"{type_iisr} : plus de 4 mentions sur fond {fond} (IISR-5, art. 81-1 § C).")
        for spec in principales:
            if regles["distances"] and not spec.distance:
                raise ValueError(f"{type_iisr} : distance manquante pour {spec.texte!r}.")
        if not regles["distances"] and any(parser_mention(m).distance for m in mentions):
            raise ValueError(f"{type_iisr} : ce panneau ne comporte pas de distances.")
        _verifier_ordre_distances(LameD21(fond, mentions))
    if total > 6:
        raise ValueError(f"{type_iisr} : plus de 6 mentions au total (IISR-5, art. 81-1 § C).")

    codes = [detecter_type_cartouche(c) for c in cartouches]
    for numero, code in zip(cartouches, codes):
        if code not in CARTOUCHES_D60:
            raise ValueError(f"{type_iisr} : cartouche {code} ({numero}) non admis (IISR-5, art. 83-8).")
    if codes and set(codes) == {"E41"}:
        raise ValueError("Le cartouche européen E41 ne peut pas être utilisé seul (IISR-5, art. 99-4).")
    if not codes:
        print(f"Attention : un {type_iisr} est normalement surmonté d'un cartouche (IISR-5, art. 83-8).", file=sys.stderr)


def generer_d60(
    type_iisr: str,
    registres: list[RegistreD60],
    hb_mm: float | None = None,
    cartouches: list[str] | None = None,
    nb_fleches: int = 2,
    sens_fleches: str = "droite",
    entraxe_mm: float | None = None,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau de confirmation D61a, D61b ou D62a à D62d (registres superposés)."""
    regles = TYPES_D60[type_iisr]
    cartouches = cartouches or []
    _controler_d60(type_iisr, registres, cartouches)
    hb_mm = regles["hb"] if hb_mm is None else hb_mm
    registres = sorted(registres, key=lambda r: ORDRE_COULEURS[r.fond])

    hc_max_mm = max(hc_pour_fond(hb_mm, r.fond) for r in registres)
    hc_ref_u = hc_max_mm * UNITES_PAR_MM_REEL
    ep = 0.10 * hc_ref_u  # listel et rayon communs à tous les registres
    r_ext = 0.20 * hc_ref_u
    polices: set[str] = set()
    infos: list[dict] = []
    for reg in registres:
        hc_mm = hc_pour_fond(hb_mm, reg.fond)
        hc_u = hc_mm * UNITES_PAR_MM_REEL
        lignes = []
        for brut in reg.mentions:
            largeur, hauteur, _, data = _mesurer_mention(parser_mention(brut), reg.fond, hc_mm)
            polices.update(data["polices"])
            lignes.append((largeur, hauteur, data))
        h_bloc = sum(l[1] for l in lignes) + 0.50 * hc_u * (len(lignes) - 1)
        w_dist = max((float(l[2]["info_dist"][2]) for l in lignes if l[2]["info_dist"]), default=0.0)
        w_min = 2.0 * ep + hc_u + max(l[0] for l in lignes) + (2.0 * hc_u + w_dist if w_dist else 0.0)
        infos.append(
            {"reg": reg, "hc_mm": hc_mm, "hc_u": hc_u, "lignes": lignes, "h_bloc": h_bloc,
             "h_fleches": 0.0, "w_min": w_min, "h_reg": 2.0 * ep + hc_u + h_bloc}
        )  # fmt: skip

    w_total = max(i["w_min"] for i in infos)
    fleche_w = entraxe_u = 0.0
    if regles["fleches"]:
        if nb_fleches < 1:
            raise ValueError(f"{type_iisr} : au moins une flèche d'affectation est requise.")
        fleche_w, fleche_h, blanc_haut = (3.0, 2.0, 1.0) if regles["fleches"] == "verticale" else (2.178, 2.502, 0.5)
        entraxe_u = ENTRAXE_FLECHES_D62 * hc_ref_u if entraxe_mm is None else entraxe_mm * UNITES_PAR_MM_REEL
        if nb_fleches > 1 and entraxe_u < (fleche_w + 0.5) * hc_ref_u:
            raise ValueError(f"{type_iisr} : entraxe trop faible, les flèches se toucheraient.")
        infos[-1]["h_fleches"] = (blanc_haut + fleche_h) * hc_ref_u
        infos[-1]["h_reg"] += infos[-1]["h_fleches"]
        w_total = max(w_total, 2.0 * ep + (1.0 + fleche_w) * hc_ref_u + (nb_fleches - 1) * entraxe_u)

    if cartouches:
        # Cartouches composés une gamme en dessous du registre le plus haut (modèles D61B à D62D).
        hc_cart_mm = gamme_inferieure(hc_max_mm)
        _, w_carts, _, _ = _dessiner_rangee_cartouches(cartouches, hc_cart_mm, 0.0, 0.0)
        w_total = max(w_total, w_carts)

    # `ajout` : hauteur gagnée par registre, répartie moitié au-dessus et moitié au-dessous du contenu.
    for info in infos:
        info["ajout"] = 0.0
    if not ajuste:
        longueur, hauteurs = _normaliser_panneaux(
            [i["h_reg"] / UNITES_PAR_MM_REEL for i in infos], lambda _: w_total / UNITES_PAR_MM_REEL
        )
        w_total = longueur * UNITES_PAR_MM_REEL
        for info, hauteur in zip(infos, hauteurs):
            info["ajout"] = hauteur * UNITES_PAR_MM_REEL - info["h_reg"]
            info["h_reg"] = hauteur * UNITES_PAR_MM_REEL

    balises: list[str] = []
    y_cur = 0.0
    if cartouches:
        balises, _, h_cart, p_cart = _dessiner_rangee_cartouches(cartouches, hc_cart_mm, w_total / 2.0, 0.0)
        polices.update(p_cart)
        y_cur = h_cart + 0.25 * hc_ref_u

    for idx, info in enumerate(infos):
        if idx > 0:
            y_cur += 0.27 * hc_ref_u
        reg, hc_u, h_reg = info["reg"], info["hc_u"], info["h_reg"]
        style = STYLES_FOND[reg.fond]
        balises.append(
            f'  <path fill="{style["listel"]}" stroke="{CONTOUR}" stroke-width="10" '
            f'd="{chemin_rect_arrondi(0.0, y_cur, w_total, h_reg, r_ext)}" />'
        )
        balises.append(
            f'  <path fill="{style["fond"]}" stroke="none" '
            f'd="{chemin_rect_arrondi(ep, y_cur + ep, w_total - 2 * ep, h_reg - 2 * ep, r_ext - ep)}" />'
        )
        y_ligne = y_cur + ep + 0.50 * hc_u + info["ajout"] / 2.0
        for largeur, hauteur, data in info["lignes"]:
            # Mentions centrées avec des flèches d'affectation, alignées à gauche sinon.
            x_texte = (w_total - largeur) / 2.0 if regles["fleches"] else ep + 0.50 * hc_u
            x_dist = w_total - ep - 0.50 * hc_u
            balises.extend(_dessiner_ligne_mention(data, reg.fond, x_texte, x_dist, y_ligne + hauteur / 2.0))
            y_ligne += hauteur + 0.50 * hc_u
        if info["h_fleches"]:
            y_fleche = y_cur + h_reg - ep - (0.50 + fleche_h) * hc_ref_u - info["ajout"] / 2.0
            x_axe = w_total / 2.0 - (nb_fleches - 1) * entraxe_u / 2.0
            sens = "bas" if regles["fleches"] == "verticale" else sens_fleches
            for n in range(nb_fleches):
                d = _chemin_fleche_d62(x_axe + n * entraxe_u - fleche_w * hc_ref_u / 2.0, y_fleche, hc_ref_u, sens)
                balises.append(f'  <path fill="{style["texte"]}" stroke="none" d="{d}" />')
        y_cur += h_reg

    larg_mm = w_total / UNITES_PAR_MM_REEL
    haut_mm = y_cur / UNITES_PAR_MM_REEL
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": sorted(polices),
        "hb_mm": hb_mm,
        "hc_mm": sorted({i["hc_mm"] for i in infos}),
        "dimensions_panneaux_mm": _dimensions_panneaux([(w_total, i["h_reg"]) for i in infos]),
    }
    return assembler_svg(larg_mm, haut_mm, balises), meta


def _charger_vagues_e32() -> list[str]:
    """Tracés des vagues du panneau E32, extrait du modèle du Cerema."""
    fichier, identifiants, _ = VAGUES_E32
    racine = ET.parse(DOSSIER_SIGNAUX / fichier).getroot()
    traces = {e.attrib.get("id"): e.attrib.get("d", "") for e in racine.iter()}
    return [traces[i] for i in identifiants]


def generer_e30(
    type_iisr: str,
    lignes: list[str],
    hb_mm: float = 100.0,
    symbole: str | None = None,
    alignement: str | None = None,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau de localisation E31 (lieu) ou E32 (cours d'eau), blanc sur fond noir."""
    if not lignes:
        raise ValueError(f"Un panneau {type_iisr} porte au moins une ligne de texte.")
    if symbole is not None:
        symbole = symbole.upper()
        if type_iisr != "E31" or symbole not in SYMBOLES_E31:
            raise ValueError(f"Symbole {symbole} non admis sur un {type_iisr} (E31 : {', '.join(SYMBOLES_E31)}).")

    # Exception de l'art. 99-1 de l'IISR-5 : Hc = Hb malgré le fond foncé.
    hc_u = hb_mm * UNITES_PAR_MM_REEL
    marge = 0.38 * hc_u
    mesures = []
    polices: set[str] = set()
    for brut in lignes:
        spec = parser_mention(brut)
        if spec.distance or spec.avant or spec.apres:
            raise ValueError(f"{type_iisr} : ni distance, ni encart, ni symbole dans le texte ({brut!r}).")
        spec.italique = True
        largeur, hauteur, _, data = _mesurer_mention(spec, "noir", hb_mm)
        polices.update(data["polices"])
        mesures.append((largeur, hauteur, data))
    h_bloc = sum(m[1] for m in mesures) + 0.50 * hc_u * (len(mesures) - 1)
    w_texte = max(m[0] for m in mesures)
    h = h_bloc + 2.0 * marge

    def debut_texte(haut: float) -> float:
        """Abscisse du bloc de texte, après les vagues ou le symbole, pour un panneau de hauteur `haut`."""
        if type_iisr == "E32":
            _, _, l0, h0 = VAGUES_E32[2]
            return 0.19 * hc_u + l0 * (1.22 * hc_u / h0) + 0.59 * hc_u
        if symbole:
            return 0.20 * hc_u + (haut - 0.40 * hc_u) + 0.38 * hc_u
        return marge

    w = debut_texte(h) + w_texte + marge
    h_nat = h
    if not ajuste:
        longueur, hauteurs = _normaliser_panneaux(
            [h / UNITES_PAR_MM_REEL],
            lambda hs: (debut_texte(hs[0] * UNITES_PAR_MM_REEL) + w_texte + marge) / UNITES_PAR_MM_REEL,
        )
        w, h = longueur * UNITES_PAR_MM_REEL, hauteurs[0] * UNITES_PAR_MM_REEL

    balises: list[str] = []
    x_texte = debut_texte(h)
    # Espace ajouté : le contenu reste centré (à droite du symbole quand il y en a un).
    dx = 0.0 if ajuste else (w - (x_texte + w_texte + marge)) / 2.0
    dy = (h - h_nat) / 2.0
    if type_iisr == "E32":
        x0, y0, l0, h0 = VAGUES_E32[2]
        ech = 1.22 * hc_u / h0
        transformation = f"translate({0.19 * hc_u + dx:.1f},{(h - 1.22 * hc_u) / 2.0:.1f}) scale({ech:.6f}) translate({-x0:g},{-y0:g})"
        for d in _charger_vagues_e32():
            balises.append(f'  <path fill="{BLANC}" stroke="none" transform="{transformation}" d="{d}" />')
    elif symbole:
        balises.extend(_dessiner_symbole(symbole, 0.20 * hc_u, 0.20 * hc_u, h - 0.40 * hc_u))
    x_texte += dx

    # Texte centré, ou aligné à gauche à côté d'un symbole.
    alignement = alignement or ("gauche" if symbole or type_iisr == "E32" else "centre")
    y = marge + dy
    for largeur, hauteur, data in mesures:
        x = x_texte + ((w_texte - largeur) / 2.0 if alignement == "centre" else 0.0)
        balises.extend(_dessiner_ligne_mention(data, "noir", x, None, y + hauteur / 2.0))
        y += hauteur + 0.50 * hc_u

    fond = f'  <path fill="{NOIR}" stroke="{CONTOUR}" stroke-width="10" d="{chemin_rect_arrondi(0.0, 0.0, w, h, 0.16 * hc_u)}" />'
    larg_mm = w / UNITES_PAR_MM_REEL
    haut_mm = h / UNITES_PAR_MM_REEL
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": sorted(polices),
        "hb_mm": hb_mm,
        "hc_mm": [hb_mm],
        "dimensions_panneaux_mm": _dimensions_panneaux([(w, h)]),
    }
    return assembler_svg(larg_mm, haut_mm, [fond, *balises]), meta


# Idéogrammes des espaces protégés (E33) : parcs naturels régionaux ID15a1 à ID15a47 (Morvan : ID15a22),
# parc national ID15b, réserve naturelle ID15c, Conservatoire du littoral ID15d.
IDEOGRAMME_E33_RE = re.compile(r"ID15(a\d{1,2}|[bcd])", re.IGNORECASE)
PETITS_MOTS_RE = re.compile(r"_([^_]+)_")


def _est_cadre_id15(trace: str) -> bool:
    """Vrai pour le cadre d'un idéogramme isolé (fond blanc, filet, bordure marron), que la case du panneau remplace."""
    if 'fill="none" stroke="#1b1918"' in trace:
        return True
    pen = BoundsPen(None)
    parse_path(re.search(r' d="([^"]+)"', trace)[1], pen)
    if pen.bounds is None:
        return False
    # Le cadre touche la bordure (x < 4300 ou x > 16000) ; aucun emblème ne va aussi loin.
    return pen.bounds[0] < 4300.0 or pen.bounds[2] > 16000.0


def _charger_ideogramme_e33(code: str) -> tuple[float, tuple[float, float], list[str]]:
    """Retourne (échelle pour une case de hauteur 1, centre, tracés) de l'emblème d'un idéogramme ID15, sans son cadre."""
    if not IDEOGRAMME_E33_RE.fullmatch(code):
        raise ValueError(f"Idéogramme {code!r} non admis sur un E33 (ID15a1 à ID15a47, ID15b, ID15c ou ID15d).")
    code = "ID15" + code[4:].lower()
    chemin = DOSSIER_SIGNAUX / "ideogrammes" / f"{code}.svg"
    if not chemin.exists():
        raise ValueError(f"Idéogramme absent du dépôt : {code}.")
    larg, haut, translation, traces = _lire_symbole(chemin)
    tx, ty = (float(v) for v in re.fullmatch(r"translate\(([-\d.]+),([-\d.]+)\)", translation).groups())
    # Ovale des parcs régionaux : 14 000 unités pour 0,765 ; autres : carré blanc de 12 000 unités pour 0,84.
    echelle = 0.765 / 14000.0 if code.startswith("ID15a") else 0.84 / 12000.0
    return echelle, (larg / 2.0 - tx, haut / 2.0 - ty), [t for t in traces if not _est_cadre_id15(t)]


def _habiller_panneau_a_case(
    w: float, h: float, ep: float, rayon: float, fond: str, listel: str, contenu: list[str] | None
) -> list[str]:
    """Fond et listel d'un panneau E33 ou E36, avec sa case carrée à gauche quand `contenu` est fourni."""
    r_int = rayon - ep
    balises = [
        f'  <path fill="{listel}" stroke="{CONTOUR}" stroke-width="10" d="{chemin_rect_arrondi(0.0, 0.0, w, h, rayon)}" />'
    ]
    if contenu is None:
        d = chemin_rect_arrondi(ep, ep, w - 2.0 * ep, h - 2.0 * ep, r_int)
        return [*balises, f'  <path fill="{fond}" stroke="none" d="{d}" />']
    return [
        *balises,
        f'  <path fill="{fond}" stroke="none" '
        f'd="{chemin_rect_arrondi(ep, ep, h - 2.0 * ep, h - 2.0 * ep, r_int, 0.0, 0.0, r_int)}" />',
        f'  <path fill="{BLANC}" stroke="none" d="{chemin_rect_arrondi(0.08 * h, 0.08 * h, 0.84 * h, 0.84 * h, 0.0)}" />',
        *contenu,
        f'  <path fill="{fond}" stroke="none" '
        f'd="{chemin_rect_arrondi(h, ep, w - h - ep, h - 2.0 * ep, 0.0, r_int, r_int, 0.0)}" />',
    ]


def generer_e33(
    type_iisr: str,
    lignes: list[str],
    ideogramme: str,
    hb_mm: float = 100.0,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau E33a (espace protégé) ou E33b (commune d'un espace protégé), blanc sur fond marron."""
    if not lignes:
        raise ValueError(f"Un panneau {type_iisr} porte au moins une ligne de texte.")
    if type_iisr == "E33b" and not lignes[0].lower().startswith("commune d"):
        raise ValueError("Un E33b commence par « Commune du », « Commune de »… ; pour l'espace lui-même, utiliser E33a.")
    echelle, (cx, cy), traces = _charger_ideogramme_e33(ideogramme)

    hc_mm = hc_pour_fond(hb_mm, "marron")
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    # Lignes centrées ; un petit mot de liaison `_DU_` est réduit de deux gammes, sur la même ligne de base.
    petit_u = gamme_inferieure(gamme_inferieure(hc_mm)) * UNITES_PAR_MM_REEL
    composees = []
    for ligne in lignes:
        morceaux, x = [], 0.0
        for rang, texte in enumerate(PETITS_MOTS_RE.split(ligne)):
            if not texte.strip():
                continue
            d, (xmin, _, xmax, _), _ = vectoriser_ligne("L4-fonce", texte.strip(), petit_u if rang % 2 else hc_u)
            x += 0.85 * hc_u if morceaux else 0.0
            morceaux.append((d, x - xmin))
            x += xmax - xmin
        composees.append((x, morceaux))

    # Proportions relevées sur `E33a_ex1.svg`, `E33a_ex2.svg` et `E33b.svg` ; la case de l'idéogramme est carrée.
    h = (len(lignes) * hc_u + (len(lignes) - 1) * 0.35 * hc_u + hc_u) / 0.93
    ep = 0.035 * h
    w_texte = max(c[0] for c in composees)
    w = h + w_texte + hc_u + ep
    rayon = 0.095 * h
    h_nat = h
    if not ajuste:
        # La case carrée suit la hauteur : la longueur en dépend ; listel et rayon ne changent pas.
        longueur, hauteurs = _normaliser_panneaux(
            [h / UNITES_PAR_MM_REEL],
            lambda hs: (hs[0] * UNITES_PAR_MM_REEL + w_texte + hc_u + ep) / UNITES_PAR_MM_REEL,
        )
        w, h = longueur * UNITES_PAR_MM_REEL, hauteurs[0] * UNITES_PAR_MM_REEL
    balises = _habiller_panneau_a_case(w, h, ep, rayon, MARRON, BLANC, [
        f'  <g transform="translate({h / 2.0:.1f},{h / 2.0:.1f}) scale({echelle * h:.6f}) '
        f'translate({-cx:g},{-cy:g})" stroke-width="28.222">',
        *traces,
        "  </g>",
    ])
    y = ep + 0.50 * hc_u + hc_u + (h - h_nat) / 2.0
    for largeur, morceaux in composees:
        x0 = h + (w - h - ep - largeur) / 2.0
        for d, dx in morceaux:
            balises.append(f'  <path fill="{BLANC}" stroke="none" transform="translate({x0 + dx:.1f},{y:.1f})" d="{d}" />')
        y += 1.35 * hc_u

    larg_mm = w / UNITES_PAR_MM_REEL
    haut_mm = h / UNITES_PAR_MM_REEL
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": ["L4-fonce"],
        "hb_mm": hb_mm,
        "hc_mm": [hc_mm],
        "dimensions_panneaux_mm": _dimensions_panneaux([(w, h)]),
    }
    return assembler_svg(larg_mm, haut_mm, balises), meta


# Aires E34 : fond, et cartouches dont l'un doit surmonter le panneau de sortie (IISR-5, art. 99-3 et 99-4).
TYPES_E34: dict[str, tuple[str, tuple[str, ...]]] = {
    "E34a": ("noir", ()),
    "E34b": ("noir", ("E42", "E43", "E47")),
    "E34c": ("bleu", ()),
    "E34d": ("bleu", ("E42",)),
}


def _barre_de_sortie(x: float, y: float, w: float, h: float, b: float, r: float) -> str:
    """Barre rouge du coin bas gauche au coin haut droit, arrondie comme le cadre qu'elle traverse."""
    return (
        f'  <path fill="{ROUGE}" stroke="none" transform="translate({x:.1f},{y:.1f})" '
        f'd="M 0,{h - b:.1f} L {w - b:.1f},0 H {w - r:.1f} A {r:.1f},{r:.1f} 0 0 1 {w:.1f},{r:.1f} V {b:.1f} '
        f'L {b:.1f},{h:.1f} H {r:.1f} A {r:.1f},{r:.1f} 0 0 1 0,{h - r:.1f} Z" />'
    )


def generer_e34(
    type_iisr: str,
    lignes: list[str],
    hb_mm: float = 100.0,
    cartouche: str | None = None,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau d'entrée (E34a, E34c) ou de sortie barrée (E34b, E34d) d'une aire."""
    if not lignes:
        raise ValueError(f"Un panneau {type_iisr} porte au moins une ligne de texte.")
    fond, admis = TYPES_E34[type_iisr]
    if admis and cartouche is None:
        raise ValueError(f"Un {type_iisr} est surmonté d'un cartouche {' ou '.join(admis)} (IISR-5, art. 99-4).")
    if cartouche is not None and detecter_type_cartouche(cartouche) not in admis:
        raise ValueError(
            f"Cartouche {cartouche!r} non admis sur un {type_iisr} "
            f"({' ou '.join(admis) if admis else 'aucun cartouche'} ; IISR-5, art. 99-4)."
        )

    # L'exception Hc = Hb de l'art. 99-1 ne vise que E31 et E32.
    hc_mm = hc_pour_fond(hb_mm, fond)
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    composees = [vectoriser_ligne("L4-fonce", ligne, hc_u) for ligne in lignes]

    # Proportions relevées sur `E34A.svg` (une ligne) et `E35A.svg` (deux lignes, ancien nom du E34c).
    marge_v = (0.38 if len(lignes) == 1 else 0.55) * hc_u
    w = max(b[2] - b[0] for _, b, _ in composees) + 0.76 * hc_u
    h = (len(lignes) + 0.67 * (len(lignes) - 1)) * hc_u + 2.0 * marge_v
    rayon = 0.16 * hc_u
    h_nat = h
    if not ajuste:
        longueur, hauteurs = _normaliser_panneaux([h / UNITES_PAR_MM_REEL], lambda _: w / UNITES_PAR_MM_REEL)
        w, h = longueur * UNITES_PAR_MM_REEL, hauteurs[0] * UNITES_PAR_MM_REEL
    polices = {"L4-fonce"}
    balises: list[str] = []
    x_p, y_p, w_total = 0.0, 0.0, w
    if cartouche is not None:
        hc_cart_mm = gamme_inferieure(hc_mm)
        _, w_cart, _, _ = _dessiner_rangee_cartouches([cartouche], hc_cart_mm, 0.0, 0.0)
        w_total = max(w, w_cart)
        x_p = (w_total - w) / 2.0
        balises, _, h_cart, p_cart = _dessiner_rangee_cartouches([cartouche], hc_cart_mm, w_total / 2.0, 0.0)
        polices |= p_cart
        y_p = h_cart + 0.02 * hc_u

    balises.append(
        f'  <path fill="{STYLES_FOND[fond]["fond"]}" stroke="{CONTOUR}" stroke-width="10" '
        f'd="{chemin_rect_arrondi(x_p, y_p, w, h, rayon)}" />'
    )
    y = y_p + marge_v + hc_u + (h - h_nat) / 2.0
    for d, (xmin, _, xmax, _), _ in composees:
        x = x_p + (w - (xmax - xmin)) / 2.0 - xmin
        balises.append(f'  <path fill="{BLANC}" stroke="none" transform="translate({x:.1f},{y:.1f})" d="{d}" />')
        y += 1.67 * hc_u
    if admis:
        balises.append(_barre_de_sortie(x_p, y_p, w, h, 0.28 * hc_u, rayon))

    larg_mm = w_total / UNITES_PAR_MM_REEL
    haut_mm = (y_p + h) / UNITES_PAR_MM_REEL
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": sorted(polices),
        "hb_mm": hb_mm,
        "hc_mm": [hc_mm],
        "dimensions_panneaux_mm": _dimensions_panneaux([(w, h)]),
    }
    return assembler_svg(larg_mm, haut_mm, balises), meta


ESPACE_SVG = "http://www.w3.org/2000/svg"
BALISES_LOGO_REFUSEES = {"text", "image", "script", "foreignObject"}


def _inserer_logo(chemin: Path, x: float, y: float, cote: float) -> str:
    """Insère un logotype SVG fourni par l'utilisateur, centré dans un carré, sans le déformer."""
    try:
        racine = ET.parse(chemin).getroot()
    except (OSError, ET.ParseError) as err:
        raise ValueError(f"Logotype SVG illisible : {chemin} ({err}).") from err
    if racine.tag != f"{{{ESPACE_SVG}}}svg":
        raise ValueError(f"Le logotype {chemin.name} n'est pas un fichier SVG.")
    refusees = {e.tag.rsplit("}", 1)[-1] for e in racine.iter() if isinstance(e.tag, str)} & BALISES_LOGO_REFUSEES
    if refusees:
        raise ValueError(f"Logotype {chemin.name} : tracés vectoriels seulement (trouvé : {', '.join(sorted(refusees))}).")
    if "viewBox" not in racine.attrib:
        try:
            larg, haut = (float(racine.attrib[k].removesuffix("px")) for k in ("width", "height"))
        except (KeyError, ValueError) as err:
            raise ValueError(f"Logotype {chemin.name} : attribut viewBox absent.") from err
        racine.set("viewBox", f"0 0 {larg:g} {haut:g}")
    for nom, valeur in (("x", x), ("y", y), ("width", cote), ("height", cote)):
        racine.set(nom, f"{valeur:.1f}")
    racine.set("preserveAspectRatio", "xMidYMid meet")
    ET.register_namespace("", ESPACE_SVG)
    return "  " + ET.tostring(racine, encoding="unicode").strip()


def generer_e36(
    type_iisr: str,
    lignes: list[str],
    hb_mm: float = 100.0,
    logo: Path | None = None,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau E36a (département) ou E36b (région), jaune sur fond bleu, logotype facultatif."""
    if not lignes:
        raise ValueError(f"Un panneau {type_iisr} porte au moins une ligne de texte.")
    hc_mm = hc_pour_fond(hb_mm, "bleu")
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    composees = [vectoriser_ligne("L5", ligne, hc_u) for ligne in lignes]

    # Proportions relevées sur `E36a-exemple.svg` et `E36b-exemple.svg` ; la case du logotype est carrée.
    n = len(lignes)
    h = (n + 0.67 * (n - 1) + 1.41) * hc_u / 0.924
    ep = 0.038 * h
    x_zone = h if logo else ep
    w_texte = max(b[2] - b[0] for _, b, _ in composees)
    w = x_zone + w_texte + 2.40 * hc_u + ep
    rayon = 0.107 * h
    h_nat = h
    if not ajuste:
        # La case du logotype suit la hauteur : la longueur en dépend ; listel et rayon ne changent pas.
        longueur, hauteurs = _normaliser_panneaux(
            [h / UNITES_PAR_MM_REEL],
            lambda hs: ((hs[0] * UNITES_PAR_MM_REEL if logo else ep) + w_texte + 2.40 * hc_u + ep) / UNITES_PAR_MM_REEL,
        )
        w, h = longueur * UNITES_PAR_MM_REEL, hauteurs[0] * UNITES_PAR_MM_REEL
        x_zone = h if logo else ep
    contenu = [_inserer_logo(logo, 0.12 * h, 0.12 * h, 0.76 * h)] if logo else None
    balises = _habiller_panneau_a_case(w, h, ep, rayon, BLEU, JAUNE, contenu)
    y = ep + 1.705 * hc_u + (h - h_nat) / 2.0
    for d, (xmin, _, xmax, _), _ in composees:
        x = x_zone + (w - x_zone - ep - (xmax - xmin)) / 2.0 - xmin
        balises.append(f'  <path fill="{JAUNE}" stroke="none" transform="translate({x:.1f},{y:.1f})" d="{d}" />')
        y += 1.67 * hc_u

    larg_mm = w / UNITES_PAR_MM_REEL
    haut_mm = h / UNITES_PAR_MM_REEL
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": ["L5"],
        "hb_mm": hb_mm,
        "hc_mm": [hc_mm],
        "dimensions_panneaux_mm": _dimensions_panneaux([(w, h)]),
    }
    return assembler_svg(larg_mm, haut_mm, balises), meta


CARTOUCHES_EB = ("E42", "E43", "E44", "E47")
COMMUNE_EB_RE = re.compile(r"(de la |de l['’]|des |du |de |d['’])(\S.*)")


class TailleInsuffisante(ValueError):
    """La composition d'un panneau ne tient pas dans la taille imposée."""


def generer_eb(
    type_iisr: str,
    nom: str,
    hb_mm: float = 100.0,
    cartouche: str | None = None,
    commune: str | None = None,
    abrege: bool = False,
    ajuste: bool = False,
    taille_mm: tuple[float, float] | None = None,
) -> tuple[str, dict]:
    """Génère un panneau d'entrée EB10 ou de sortie EB20 d'agglomération.

    `commune` s'écrit avec sa préposition en minuscules (« de SAINT-AUBIN »). `abrege` met « c^ne de » sur la
    même ligne que le nom. `ajuste` garde les dimensions exactes de la composition, hors tableau de l'IISR.
    `taille_mm` (longueur, hauteur) impose les dimensions du panneau et l'emporte sur `ajuste`.
    """
    if not nom.strip():
        raise ValueError(f"Un {type_iisr} porte le nom de l'agglomération.")
    if cartouche is not None and detecter_type_cartouche(cartouche) not in CARTOUCHES_EB:
        raise ValueError(f"Cartouche {cartouche!r} non admis sur un {type_iisr} ({', '.join(CARTOUCHES_EB)} ; IISR-5, art. 99-2).")
    if abrege and commune is None:
        raise ValueError("L'abréviation « c^ne » suppose une commune (--commune).")

    hc_mm = hc_pour_fond(hb_mm, "blanc")
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    petit_u = gamme_inferieure(gamme_inferieure(hc_mm)) * UNITES_PAR_MM_REEL
    polices = {"L1"}

    # Lignes : (écart au-dessus, hauteur, [(police, texte)]) ; proportions relevées sur `EB10.svg`.
    lignes: list[tuple[float, float, list[tuple[str, str]]]] = [(0.0, hc_u, [("L1", nom.strip())])]
    if commune is not None:
        trouve = COMMUNE_EB_RE.fullmatch(commune.strip())
        if trouve is None:
            raise ValueError("La commune s'écrit avec sa préposition en minuscules : « de SAINT-AUBIN », « d'ARCEAU »…")
        preposition, nom_commune = trouve[1].strip(), trouve[2]
        polices.add("L4-clair")
        if abrege:
            lignes.append((0.48 * hc_u, petit_u, [("L4-clair", f"c^ne {preposition}"), ("L1", nom_commune)]))
        else:
            lignes.append((0.36 * hc_u, petit_u, [("L4-clair", f"commune {preposition}")]))
            lignes.append((0.31 * hc_u, petit_u, [("L1", nom_commune)]))
    composees = []
    for ecart, hauteur, morceaux in lignes:
        traces, x = [], 0.0
        for cle, texte in morceaux:
            d, (xmin, _, xmax, _), _ = vectoriser_ligne(cle, texte, hauteur)
            if traces:
                x += (0.20 if morceaux[0][1][-1] in "'’" else 0.75) * hauteur
            traces.append((d, x - xmin))
            x += xmax - xmin
        composees.append((ecart, hauteur, x, traces))

    # Cadre : liseré blanc et bordure rouge (EB10) ou listel noir jusqu'au bord (EB20).
    entree = type_iisr == "EB10"
    lisere, bord = (0.126 * hc_u, 0.333 * hc_u) if entree else (0.0, 0.16 * hc_u)
    marge_v, marge_l = (0.48 * hc_u, 0.48 * hc_u) if entree else (0.42 * hc_u, 0.80 * hc_u)
    cadre = lisere + bord
    h_texte = sum(c[0] + c[1] for c in composees)
    w = max(c[2] for c in composees) + 2.0 * (marge_l + cadre)
    h = h_texte + 2.0 * (marge_v + cadre)
    if taille_mm is not None:
        larg_t, haut_t = taille_mm
        if w / UNITES_PAR_MM_REEL > larg_t + 0.01 or h / UNITES_PAR_MM_REEL > haut_t + 0.01:
            raise TailleInsuffisante(
                f"Taille {larg_t:g} x {haut_t:g} mm trop petite pour ce {type_iisr} : il faut au moins "
                f"{w / UNITES_PAR_MM_REEL:.0f} x {h / UNITES_PAR_MM_REEL:.0f} mm avec Hb = {hb_mm:g} mm."
            )
        w, h = larg_t * UNITES_PAR_MM_REEL, haut_t * UNITES_PAR_MM_REEL
    elif not ajuste:
        longueur, hauteurs = _normaliser_panneaux([h / UNITES_PAR_MM_REEL], lambda _: w / UNITES_PAR_MM_REEL)
        w, h = longueur * UNITES_PAR_MM_REEL, hauteurs[0] * UNITES_PAR_MM_REEL

    balises: list[str] = []
    x_p, y_p, w_total = 0.0, 0.0, w
    if cartouche is not None:
        _, w_cart, _, _ = _dessiner_rangee_cartouches([cartouche], hc_mm, 0.0, 0.0)
        w_total = max(w, w_cart)
        x_p = (w_total - w) / 2.0
        balises, _, h_cart, p_cart = _dessiner_rangee_cartouches([cartouche], hc_mm, w_total / 2.0, 0.0)
        polices |= p_cart
        y_p = h_cart + 0.02 * hc_u

    def cadre_plein(retrait: float, rayon: float, couleur: str, contour: str = 'stroke="none"') -> str:
        d = chemin_rect_arrondi(x_p + retrait, y_p + retrait, w - 2.0 * retrait, h - 2.0 * retrait, rayon)
        return f'  <path fill="{couleur}" {contour} d="{d}" />'

    filet = f'stroke="{CONTOUR}" stroke-width="10"'
    if entree:
        balises.append(cadre_plein(0.0, 0.40 * hc_u, BLANC, filet))
        balises.append(cadre_plein(lisere, 0.28 * hc_u, ROUGE))
        balises.append(cadre_plein(cadre, 0.0, BLANC))
    else:
        balises.append(cadre_plein(0.0, 0.44 * hc_u, NOIR, filet))
        balises.append(cadre_plein(cadre, 0.28 * hc_u, BLANC))
    y = y_p + (h - h_texte) / 2.0
    for ecart, hauteur, largeur, traces in composees:
        y += ecart + hauteur
        x0 = x_p + (w - largeur) / 2.0
        for d, dx in traces:
            balises.append(f'  <path fill="{NOIR}" stroke="none" transform="translate({x0 + dx:.1f},{y:.1f})" d="{d}" />')
    if not entree:
        balises.append(
            _barre_de_sortie(x_p + cadre, y_p + cadre, w - 2.0 * cadre, h - 2.0 * cadre, 0.28 * hc_u, 0.28 * hc_u)
        )

    larg_mm = w_total / UNITES_PAR_MM_REEL
    haut_mm = (y_p + h) / UNITES_PAR_MM_REEL
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": sorted(polices),
        "hb_mm": hb_mm,
        "hc_mm": [hc_mm],
        "dimensions_panneaux_mm": _dimensions_panneaux([(w, h)]),
    }
    return assembler_svg(larg_mm, haut_mm, balises), meta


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
        a_symbole = False
        w_txt = 0.0
        h_txt = 0.0
        for i, l_brut in enumerate(bloc.lignes):
            spec = parser_mention(l_brut)
            wg, hv, _, data = _mesurer_mention(spec, bloc.fond, hc_mm)
            lignes_m.append((wg, hv, data))
            w_txt = max(w_txt, wg)
            a_symbole = a_symbole or data["a_symbole"]
            polices.update(data["polices"])
            h_txt += hv + (inter if i > 0 else 0.0)

        if est_encart and a_symbole:
            pad_v = 0.45 * hc_u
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
            balises.append(
                f'  <path fill="{style["fond"]}" stroke="none" '
                f'd="{chemin_rect_arrondi(bx, y_cur, bw, bh, 0.0)}" />'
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
    ajuste: bool = False,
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
    # La distance est toujours encadrée dans l'angle bas gauche.
    w_enc = w_dist + 1.15 * hb_u
    h_enc = h_dist + 0.90 * hb_u
    min_x = min(min_x, -w_enc - 1.3 * hb_u)
    h_zone_dist = h_enc + 0.70 * hb_u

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

    if not ajuste:
        # Espace ajouté réparti à parts égales ; le tronc d'entrée descend jusqu'au nouveau bord.
        larg_nat = x_panel_max - x_panel_min
        haut_nat = y_panel_max - y_panel_min
        longueur, hauteurs = _normaliser_panneaux(
            [haut_nat / UNITES_PAR_MM_REEL], lambda _: larg_nat / UNITES_PAR_MM_REEL
        )
        dx = (longueur * UNITES_PAR_MM_REEL - larg_nat) / 2.0
        dy = (hauteurs[0] * UNITES_PAR_MM_REEL - haut_nat) / 2.0
        x_panel_min -= dx
        x_panel_max += dx
        y_panel_min -= dy
        y_entree_bas += dy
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
        "dimensions_panneaux_mm": _dimensions_panneaux([(vw, vh)]),
    }
    return svg, meta


def _parser_lame_cli(spec: str) -> LameD21:
    if ":" not in spec:
        raise ValueError(f"Format lame invalide (attendu fond:mentions) : {spec!r}")
    fond, reste = spec.split(":", 1)
    fond = fond.strip().lower()
    if fond not in ORDRE_COULEURS:
        raise ValueError(f"Fond inconnu : {fond!r}")
    mentions = [m.strip() for m in reste.replace("\\n", "\n").splitlines() if m.strip()]
    return LameD21(fond=fond, mentions=mentions)


def _parser_registre_d60_cli(spec: str) -> RegistreD60:
    lame = _parser_lame_cli(spec)
    return RegistreD60(fond=lame.fond, mentions=lame.mentions)


def _parser_registre_cli(spec: str) -> RegistreD43:
    parts = spec.split(":", 2)
    if len(parts) != 3:
        raise ValueError(f"Format registre invalide (attendu fond:direction:mentions) : {spec!r}")
    fond, direction, reste = parts[0].strip().lower(), parts[1].strip().lower(), parts[2]
    if fond not in ORDRE_COULEURS:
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
        if fond not in ORDRE_COULEURS:
            raise ValueError(f"Fond inconnu : {fond!r}")
        lignes = [l.strip() for l in parts[2].replace("\\n", "\n").splitlines() if l.strip()]
        br = par_angle.setdefault(angle, BrancheD42(angle_deg=angle))
        br.blocs.append(BlocD42(fond=fond, lignes=lignes))
    return sorted(par_angle.values(), key=lambda b: b.angle_deg)


def ecrire_svg(chemin: Path, contenu: str) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(contenu, encoding="utf-8")


def produire_lot_defaut() -> None:
    """Génère les 46 panneaux directionnels de démonstration et `donnees/catalogue-direction.json`."""
    dossier = RACINE / "direction"
    catalogue_path = RACINE / "donnees" / "catalogue-direction.json"

    taches: list[tuple[str, str, str, str, tuple[str, dict]]] = [
        # Cartouches E41–E47 (9)
        ("E41_E15", "cartouche", "direction/cartouches/E41_E15.svg", 'cartouche "E 15" --hc 100', generer_cartouche("E 15", 100.0)),
        ("E42_A31", "cartouche", "direction/cartouches/E42_A31.svg", 'cartouche "A 31" --hc 100', generer_cartouche("A 31", 100.0)),
        ("E42_N74", "cartouche", "direction/cartouches/E42_N74.svg", 'cartouche "N 74" --hc 100', generer_cartouche("N 74", 100.0)),
        ("E43_D974", "cartouche", "direction/cartouches/E43_D974.svg", 'cartouche "D 974" --hc 100', generer_cartouche("D 974", 100.0)),
        ("E44_C4", "cartouche", "direction/cartouches/E44_C4.svg", 'cartouche "C 4" --hc 100', generer_cartouche("C 4", 100.0)),
        ("E45_F7", "cartouche", "direction/cartouches/E45_F7.svg", 'cartouche "F 7" --hc 100', generer_cartouche("F 7", 100.0)),
        ("E47_M974", "cartouche", "direction/cartouches/E47_M974.svg", 'cartouche "M 974" --hc 100', generer_cartouche("M 974", 100.0)),
        ("E46_rocade", "cartouche", "direction/cartouches/E46_rocade.svg", 'cartouche "{SU4}" --hc 100', generer_cartouche("{SU4}", 100.0)),
        ("E46_rocade_de_Dijon", "cartouche", "direction/cartouches/E46_rocade_de_Dijon.svg", 'cartouche "{SU4} rocade de Dijon" --hc 100', generer_cartouche("{SU4} rocade de Dijon", 100.0)),
        # Panneaux D21a / D21b et ensembles (6)
        (
            "D21a_vert_droite_BEAUNE",
            "d21",
            "direction/d21/D21a_vert_droite_BEAUNE.svg",
            'd21 --sens droite --hb 100 --lame "vert:CHALON S/ SAÔNE:45\\nBEAUNE:18"',
            generer_d21_ensemble([LameD21("vert", ["CHALON S/ SAÔNE:45", "BEAUNE:18"])], "droite", 100.0),
        ),
        (
            "D21a_blanc_gauche_NUITS",
            "d21",
            "direction/d21/D21a_blanc_gauche_NUITS.svg",
            'd21 --sens gauche --hb 100 --lame "blanc:NUITS S^T GEORGES:6\\n~zone d\'activités:1,5"',
            generer_d21_ensemble([LameD21("blanc", ["NUITS S^T GEORGES:6", "~zone d'activités:1,5"])], "gauche", 100.0),
        ),
        (
            "D21b_bleu_droite_A31",
            "d21",
            "direction/d21/D21b_bleu_droite_A31.svg",
            'd21 --sens droite --hb 100 --cartouche "D 974" --lame "bleu:~A 31 {SC17}"',
            generer_d21_ensemble([LameD21("bleu", ["~A 31 {SC17}"])], "droite", 100.0, ["D 974"]),
        ),
        (
            "D21b_jaune_droite_BIS",
            "d21",
            "direction/d21/D21b_jaune_droite_BIS.svg",
            'd21 --sens droite --hb 100 --lame "jaune:{SU2} AUTUN"',
            generer_d21_ensemble([LameD21("jaune", ["{SU2} AUTUN"])], "droite", 100.0),
        ),
        (
            "D21a_ensemble_D974_droite",
            "d21",
            "direction/d21/D21a_ensemble_D974_droite.svg",
            'd21 --sens droite --hb 100 --cartouche "D 974" --lame "vert:CHALON S/ SAÔNE:52\\nBEAUNE:22" --lame "blanc:NUITS S^T GEORGES:6\\nVOSNE-ROMANÉE:3"',
            generer_d21_ensemble(
                [
                    LameD21("vert", ["CHALON S/ SAÔNE:52", "BEAUNE:22"]),
                    LameD21("blanc", ["NUITS S^T GEORGES:6", "VOSNE-ROMANÉE:3"]),
                ],
                "droite",
                100.0,
                ["D 974"],
            ),
        ),
        (
            "D21b_ensemble_E23_N57_gauche",
            "d21",
            "direction/d21/D21b_ensemble_E23_N57_gauche.svg",
            'd21 --sens gauche --hb 100 --cartouche "E 23" --cartouche "N 57" --lame "bleu:~A 36 {SC17}" --lame "vert:BESANÇON"',
            generer_d21_ensemble(
                [
                    LameD21("bleu", ["~A 36 {SC17}"]),
                    LameD21("vert", ["BESANÇON"]),
                ],
                "gauche",
                100.0,
                ["E 23", "N 57"],
            ),
        ),
        # Présignalisation courante D43 (2)
        (
            "D43_carrefour",
            "d43",
            "direction/d43/D43_carrefour.svg",
            'd43 --hb 100 --registre "vert:haut:DIJON" --registre "blanc:droite:NUITS S^T GEORGES\\n~zone artisanale" --registre "blanc:gauche:CHAMBŒUF"',
            generer_d43(
                [
                    RegistreD43("vert", "haut", ["DIJON"]),
                    RegistreD43("blanc", "droite", ["NUITS S^T GEORGES", "~zone artisanale"]),
                    RegistreD43("blanc", "gauche", ["CHAMBŒUF"]),
                ],
                100.0,
            ),
        ),
        (
            "D43_rabattement_A31",
            "d43",
            "direction/d43/D43_rabattement_A31.svg",
            'd43 --hb 100 --registre "bleu:haut-droite:~A 31 {SC17}" --registre "vert:haut:BEAUNE"',
            generer_d43(
                [
                    RegistreD43("bleu", "haut-droite", ["~A 31 {SC17}"]),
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
            'd42b --hb 100 --distance "150 m" --branche="-90:blanc:AUTUN" --branche "0:vert:DIJON" --branche "90:bleu:~A 31 {SC17}" --branche "90:blanc:GEVREY-CHAMBERTIN"',
            generer_d42(
                [
                    BrancheD42(-90.0, [BlocD42("blanc", ["AUTUN"])]),
                    BrancheD42(0.0, [BlocD42("vert", ["DIJON"])]),
                    BrancheD42(90.0, [BlocD42("bleu", ["~A 31 {SC17}"]), BlocD42("blanc", ["GEVREY-CHAMBERTIN"])]),
                ],
                True,
                100.0,
                "150 m",
            ),
        ),
        (
            "D42b_giratoire_4branches",
            "d42",
            "direction/d42/D42b_giratoire_4branches.svg",
            'd42b --hb 100 --distance "100 m" --branche="-90:blanc:NOLAY" --branche="-35:vert:BEAUNE" --branche "35:vert:DIJON" --branche "90:blanc:SEURRE\\n~zone industrielle"',
            generer_d42(
                [
                    BrancheD42(-90.0, [BlocD42("blanc", ["NOLAY"])]),
                    BrancheD42(-35.0, [BlocD42("vert", ["BEAUNE"])]),
                    BrancheD42(35.0, [BlocD42("vert", ["DIJON"])]),
                    BrancheD42(90.0, [BlocD42("blanc", ["SEURRE", "~zone industrielle"])]),
                ],
                True,
                100.0,
                "100 m",
            ),
        ),
        (
            "D42a_carrefour_croix",
            "d42",
            "direction/d42/D42a_carrefour_croix.svg",
            'd42a --hb 100 --distance "150 m" --branche="-90:blanc:NOLAY\\n~hôpital" --branche "0:vert:BEAUNE" --branche "90:blanc:SEURRE"',
            generer_d42(
                [
                    BrancheD42(-90.0, [BlocD42("blanc", ["NOLAY", "~hôpital"])]),
                    BrancheD42(0.0, [BlocD42("vert", ["BEAUNE"])]),
                    BrancheD42(90.0, [BlocD42("blanc", ["SEURRE"])]),
                ],
                False,
                100.0,
                "150 m",
            ),
        ),
    ]

    # Panneaux de confirmation D61 / D62 (6)
    exemples_d60: list[tuple[str, str, float, list[str], list[RegistreD60], dict]] = [
        ("D61a_D974", "D61a", 100.0, ["D 974"],
         [RegistreD60("vert", ["BEAUNE:38"]), RegistreD60("blanc", ["NUITS S^T GEORGES:22", "GEVREY-CHAMBERTIN:12"])], {}),
        ("D61b_A31", "D61b", 200.0, ["E 17", "A 31"],
         [RegistreD60("bleu", ["BEAUNE:38"]), RegistreD60("bleu", ["NUITS S^T GEORGES:22"])], {}),
        ("D62a_N274", "D62a", 100.0, ["N 274", "{SU4}"],
         [RegistreD60("vert", ["BEAUNE"]), RegistreD60("blanc", ["CHENÔVE", "LONGVIC"])], {}),
        ("D62b_A38", "D62b", 250.0, ["A 38"],
         [RegistreD60("bleu", ["DIJON"]), RegistreD60("bleu", ["SOMBERNON"])], {}),
        ("D62c_A31", "D62c", 250.0, ["E 17", "A 31"],
         [RegistreD60("bleu", ["DIJON"]), RegistreD60("bleu", ["NUITS S^T GEORGES"])], {"nb_fleches": 2}),
        ("D62d_A6", "D62d", 250.0, ["E 15", "A 6"],
         [RegistreD60("bleu", ["BEAUNE"])], {"nb_fleches": 2, "sens_fleches": "gauche"}),
    ]  # fmt: skip
    for code, type_d60, hb, carts, regs, options in exemples_d60:
        cmd = f"{type_d60.lower()} --hb {hb:g}"
        cmd += "".join(f' --cartouche "{c}"' for c in carts)
        cmd += "".join(f' --registre "{r.fond}:' + "\\n".join(r.mentions) + '"' for r in regs)
        if options:
            cmd += f" --fleches {options['nb_fleches']}"
        if "sens_fleches" in options:
            cmd += f" --sens-fleches {options['sens_fleches']}"
        taches.append((code, "d60", f"direction/d60/{code}.svg", cmd, generer_d60(type_d60, regs, hb, carts, **options)))

    # Panneaux de localisation E31 / E32 (6)
    exemples_e30: list[tuple[str, str, list[str], str | None]] = [
        ("E31_combe_Lavaux", "E31", ["combe Lavaux"], None),
        ("E31_foret_de_Citeaux", "E31", ["forêt", "de Cîteaux"], None),
        ("E31_mont_Afrique", "E31", ["mont Afrique", "~~altitude 600 m"], None),
        ("E31_Clos_de_Vougeot", "E31", ["Clos", "de Vougeot"], "ID16a"),
        ("E31_rocade_de_Dijon", "E31", ["rocade", "de Dijon"], "SU4"),
        ("E32_La_Saone", "E32", ["La Saône"], None),
    ]
    for code, type_e30, textes, symbole in exemples_e30:
        cmd = f'{type_e30.lower()} "' + "\\n".join(textes) + '" --hb 100' + (f" --symbole {symbole}" if symbole else "")
        taches.append((code, "e30", f"direction/e30/{code}.svg", cmd, generer_e30(type_e30, textes, 100.0, symbole)))

    # Espaces protégés E33a / E33b (4)
    exemples_e33: list[tuple[str, str, list[str], str]] = [
        ("E33a_PNR_Morvan", "E33a", ["PARC NATUREL RÉGIONAL", "_DU_ MORVAN"], "ID15a22"),
        ("E33a_Parc_national_de_forets", "E33a", ["PARC NATIONAL", "_DE_ FORÊTS"], "ID15b"),
        ("E33a_reserve_combe_Lavaux", "E33a", ["RÉSERVE NATURELLE", "_DE LA_ COMBE LAVAUX"], "ID15c"),
        ("E33b_commune_PNR_Morvan", "E33b", ["Commune du", "PARC NATUREL RÉGIONAL", "_DU_ MORVAN"], "ID15a22"),
    ]
    for code, type_e33, textes, ideo in exemples_e33:
        cmd = f'{type_e33.lower()} "' + "\\n".join(textes) + f'" --hb 100 --ideogramme {ideo}'
        taches.append((code, "e30", f"direction/e30/{code}.svg", cmd, generer_e33(type_e33, textes, ideo, 100.0)))

    # Aires E34 (4), département et région E36 (2)
    exemples_e34: list[tuple[str, str, list[str], str | None]] = [
        ("E34a_aire_du_Val_Suzon", "E34a", ["aire du Val Suzon"], None),
        ("E34b_aire_du_Val_Suzon", "E34b", ["aire du Val Suzon"], "D 971"),
        ("E34c_aire_de_Gevrey_Chambertin", "E34c", ["aire de", "Gevrey-Chambertin"], None),
        ("E34d_aire_de_Gevrey_Chambertin", "E34d", ["aire de", "Gevrey-Chambertin"], "A 31"),
    ]
    for code, type_e34, textes, cart in exemples_e34:
        cmd = f'{type_e34.lower()} "' + "\\n".join(textes) + '" --hb 100' + (f' --cartouche "{cart}"' if cart else "")
        taches.append((code, "e30", f"direction/e30/{code}.svg", cmd, generer_e34(type_e34, textes, 100.0, cart)))
    exemples_e36: list[tuple[str, str, list[str]]] = [
        ("E36a_Cote_d_Or", "E36a", ["département", "de la Côte d'Or"]),
        ("E36b_Bourgogne_Franche_Comte", "E36b", ["région", "Bourgogne-Franche-Comté"]),
    ]
    for code, type_e36, textes in exemples_e36:
        cmd = f'{type_e36.lower()} "' + "\\n".join(textes) + '" --hb 100'
        taches.append((code, "e30", f"direction/e30/{code}.svg", cmd, generer_e36(type_e36, textes, 100.0)))

    # Entrée et sortie d'agglomération EB10 / EB20 (4)
    exemples_eb: list[tuple[str, str, str, dict]] = [
        ("EB10_Beaune", "EB10", "BEAUNE", {"cartouche": "D 974"}),
        ("EB10_Gamay", "EB10", "GAMAY", {"cartouche": "D 906", "commune": "de SAINT-AUBIN"}),
        ("EB10_Orches", "EB10", "ORCHES", {"commune": "de BAUBIGNY", "abrege": True}),
        ("EB20_Nuits_Saint_Georges", "EB20", "NUITS-SAINT-GEORGES", {"cartouche": "D 974"}),
    ]
    for code, type_eb, nom, options in exemples_eb:
        cmd = f'{type_eb.lower()} "{nom}" --hb 100' + "".join(
            f" --{cle}" if valeur is True else f' --{cle} "{valeur}"' for cle, valeur in options.items()
        )
        taches.append((code, "eb", f"direction/eb/{code}.svg", cmd, generer_eb(type_eb, nom, 100.0, **options)))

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
        if "dimensions_panneaux_mm" in meta:
            entree["dimensions_panneaux_mm"] = meta["dimensions_panneaux_mm"]
        entrees.append(entree)

    entrees.sort(key=lambda e: e["chemin"])
    catalogue = {
        "description": "Panneaux directionnels SVG vectoriels (IISR 5e partie : cartouches E41–E47, D21, D42, D43, D61, D62, localisation E31 à E34, E36, EB10 et EB20) à l'échelle 1:5 Cerema, textes entièrement vectorisés.",
        "references": "donnees/signalisation-directionnelle-iisr.json",
        "polices_sources": [
            "polices/typoroute/ttf/Typoroute2002-L1_100.ttf (SIL OFL 1.1)",
            "polices/provisoires-iisr/IISR2002-L2-provisoire.ttf (Etalab-2.0)",
            "polices/provisoires-iisr/IISR2002-L4-clair-provisoire.ttf (Etalab-2.0)",
            "polices/provisoires-iisr/IISR2002-L4-fonce-provisoire.ttf (Etalab-2.0)",
            "polices/provisoires-iisr/IISR2002-L5-provisoire.ttf (Etalab-2.0)",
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
    p_cart.add_argument("numero", help="Identifiant de route (ex. 'D 974', 'A 31', '{SU4} rocade').")
    p_cart.add_argument("--type", dest="type_cart", help="Forcer le type (E41 à E47).")
    p_cart.add_argument("--hc", type=float, default=100.0, help="Hauteur de composition Hc en mm réels.")
    p_cart.add_argument("-o", "--sortie", type=Path, required=True)

    p_d21 = sub.add_parser("d21", help="Lame D21a/D21b ou ensemble vertical de lames.")
    p_d21.add_argument("--sens", choices=("droite", "gauche"), default="droite")
    p_d21.add_argument("--hb", type=float, default=100.0)
    p_d21.add_argument("--cartouche", action="append", default=[])
    p_d21.add_argument("--lame", action="append", required=True, help="Format 'fond:mention1\\nmention2'.")
    p_d21.add_argument("--conserver-ordre", action="store_true")
    p_d21.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
    p_d21.add_argument("-o", "--sortie", type=Path, required=True)

    p_d43 = sub.add_parser("d43", help="Panneau de présignalisation courante D43.")
    p_d43.add_argument("--hb", type=float, default=100.0)
    p_d43.add_argument("--cartouche", action="append", default=[])
    p_d43.add_argument("--registre", action="append", required=True, help="Format 'fond:direction:mention1\\nmention2'.")
    p_d43.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
    p_d43.add_argument("-o", "--sortie", type=Path, required=True)

    for cmd_nom, aide in (("d42b", "Giratoire diagrammatique D42b."), ("d42a", "Carrefour plan diagrammatique D42a.")):
        p_d42 = sub.add_parser(cmd_nom, help=aide)
        p_d42.add_argument("--hb", type=float, default=100.0)
        p_d42.add_argument("--distance", default="150 m")
        p_d42.add_argument("--branche", action="append", required=True, help="Format 'angle:fond:ligne1\\nligne2'.")
        p_d42.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_d42.add_argument("-o", "--sortie", type=Path, required=True)

    for type_d60, regles in TYPES_D60.items():
        p_d60 = sub.add_parser(type_d60.lower(), help=f"Panneau de confirmation {type_d60}.")
        p_d60.set_defaults(type_d60=type_d60)
        p_d60.add_argument("--hb", type=float, default=regles["hb"])
        p_d60.add_argument("--cartouche", action="append", default=[])
        p_d60.add_argument("--registre", action="append", required=True, help="Format 'fond:mention1\\nmention2'.")
        if regles["fleches"]:
            p_d60.add_argument("--fleches", type=int, default=2, help="Nombre de flèches (une par voie).")
            p_d60.add_argument("--entraxe", type=float, help="Entraxe des flèches en mm réels (défaut : 8,7 × Hc).")
        if regles["fleches"] == "coudee":
            p_d60.add_argument("--sens-fleches", choices=("droite", "gauche"), default="droite")
        p_d60.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_d60.add_argument("-o", "--sortie", type=Path, required=True)

    for type_e30, aide in (("E31", "Localisation d'un lieu traversé E31."), ("E32", "Localisation d'un cours d'eau E32.")):
        p_e30 = sub.add_parser(type_e30.lower(), help=aide)
        p_e30.set_defaults(type_e30=type_e30)
        p_e30.add_argument("texte", help="Lignes séparées par \\n ; préfixe ~~ pour une ligne secondaire.")
        p_e30.add_argument("--hb", type=float, default=100.0)
        if type_e30 == "E31":
            p_e30.add_argument("--symbole", help="SU4 (rocade), ID16a, ID16b, ID16d ou ID16e.")
        p_e30.add_argument("--alignement", choices=("gauche", "centre"))
        p_e30.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_e30.add_argument("-o", "--sortie", type=Path, required=True)

    for type_e33, aide in (("E33a", "Parc ou espace protégé E33a."), ("E33b", "Commune d'un parc ou espace protégé E33b.")):
        p_e33 = sub.add_parser(type_e33.lower(), help=aide)
        p_e33.set_defaults(type_e33=type_e33)
        p_e33.add_argument("texte", help="Lignes séparées par \\n ; petit mot de liaison entre soulignés (« _DU_ MORVAN »).")
        p_e33.add_argument("--ideogramme", required=True, help="ID15a1 à ID15a47, ID15b, ID15c ou ID15d.")
        p_e33.add_argument("--hb", type=float, default=100.0)
        p_e33.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_e33.add_argument("-o", "--sortie", type=Path, required=True)

    for type_e34, aide in (
        ("E34a", "Entrée d'une aire sur route E34a."),
        ("E34b", "Sortie d'une aire sur route E34b."),
        ("E34c", "Entrée d'une aire sur autoroute E34c."),
        ("E34d", "Sortie d'une aire sur autoroute E34d."),
    ):
        p_e34 = sub.add_parser(type_e34.lower(), help=aide)
        p_e34.set_defaults(type_e34=type_e34)
        p_e34.add_argument("texte", help="Lignes séparées par \\n.")
        if TYPES_E34[type_e34][1]:
            p_e34.add_argument("--cartouche", help=f"Obligatoire : {' ou '.join(TYPES_E34[type_e34][1])}.")
        p_e34.add_argument("--hb", type=float, default=100.0)
        p_e34.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_e34.add_argument("-o", "--sortie", type=Path, required=True)

    for type_e36, aide in (("E36a", "Département E36a."), ("E36b", "Région E36b.")):
        p_e36 = sub.add_parser(type_e36.lower(), help=aide)
        p_e36.set_defaults(type_e36=type_e36)
        p_e36.add_argument("texte", help="Lignes séparées par \\n.")
        p_e36.add_argument("--logo", type=Path, help="Logotype SVG facultatif, placé dans une case blanche à gauche.")
        p_e36.add_argument("--hb", type=float, default=100.0)
        p_e36.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_e36.add_argument("-o", "--sortie", type=Path, required=True)

    for type_eb, aide in (("EB10", "Entrée d'agglomération EB10."), ("EB20", "Sortie d'agglomération EB20.")):
        p_eb = sub.add_parser(type_eb.lower(), help=aide)
        p_eb.set_defaults(type_eb=type_eb)
        p_eb.add_argument("nom", help="Nom officiel de l'agglomération, traits d'union compris.")
        p_eb.add_argument("--cartouche", help="Numéro de la route (E42, E43, E44 ou E47).")
        p_eb.add_argument("--commune", help="Commune de rattachement avec sa préposition (« de SAINT-AUBIN »).")
        p_eb.add_argument("--abrege", action="store_true", help="Écrit « cne de » sur la même ligne que la commune.")
        p_eb.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_eb.add_argument("--hb", type=float, default=100.0)
        p_eb.add_argument("-o", "--sortie", type=Path, required=True)

    sub.add_parser("lot", help="Génère les 46 fichiers du lot directionnel par défaut dans direction/.")

    args = parser.parse_args()
    if args.commande == "lot":
        produire_lot_defaut()
        return 0
    if args.commande == "cartouche":
        svg, _ = generer_cartouche(args.numero, args.hc, args.type_cart)
    elif args.commande == "d21":
        lames = [_parser_lame_cli(s) for s in args.lame]
        svg, _ = generer_d21_ensemble(lames, args.sens, args.hb, args.cartouche, args.conserver_ordre, args.ajuste)
    elif args.commande == "d43":
        regs = [_parser_registre_cli(s) for s in args.registre]
        svg, _ = generer_d43(regs, args.hb, args.cartouche, args.ajuste)
    elif hasattr(args, "type_eb"):
        svg, _ = generer_eb(args.type_eb, args.nom, args.hb, args.cartouche, args.commune, args.abrege, args.ajuste)
    elif hasattr(args, "type_e34"):
        textes = [t.strip() for t in args.texte.replace("\\n", "\n").splitlines() if t.strip()]
        svg, _ = generer_e34(args.type_e34, textes, args.hb, getattr(args, "cartouche", None), args.ajuste)
    elif hasattr(args, "type_e36"):
        textes = [t.strip() for t in args.texte.replace("\\n", "\n").splitlines() if t.strip()]
        svg, _ = generer_e36(args.type_e36, textes, args.hb, args.logo, args.ajuste)
    elif hasattr(args, "type_e33"):
        textes = [t.strip() for t in args.texte.replace("\\n", "\n").splitlines() if t.strip()]
        svg, _ = generer_e33(args.type_e33, textes, args.ideogramme, args.hb, args.ajuste)
    elif hasattr(args, "type_e30"):
        textes = [t.strip() for t in args.texte.replace("\\n", "\n").splitlines() if t.strip()]
        svg, _ = generer_e30(
            args.type_e30, textes, args.hb, getattr(args, "symbole", None), args.alignement, args.ajuste
        )
    elif hasattr(args, "type_d60"):
        svg, _ = generer_d60(
            args.type_d60,
            [_parser_registre_d60_cli(s) for s in args.registre],
            args.hb,
            args.cartouche,
            getattr(args, "fleches", 2),
            getattr(args, "sens_fleches", "droite"),
            getattr(args, "entraxe", None),
            args.ajuste,
        )
    elif args.commande in ("d42b", "d42a"):
        branches = _parser_branches_cli(args.branche)
        svg, _ = generer_d42(branches, args.commande == "d42b", args.hb, args.distance, args.ajuste)
    else:
        return 2

    ecrire_svg(args.sortie, svg)
    print(f"Généré : {args.sortie}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
