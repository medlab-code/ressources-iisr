# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Chargement des polices et vectorisation des lignes de texte."""

from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import subprocess

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont

from .constantes import CHEMINS_POLICES, UNITES_PAR_MM_REEL
from .dimensions import gamme_inferieure

UNITE_MOTS = {"m", "km", "t", "h", "min", "mn", "s"}

EXPOSANT_RE = re.compile(r"\^([^\s^]*)")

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
