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

# Article ou préposition à l'intérieur d'un toponyme (« ÉLOI LES MINES », « JEAN D’ANGÉLY »), jamais en tête (« LE PUY »).
PETITS_MOTS_RE = re.compile(r"(?<=\s)(DE|DU|DES|LE|LA|LES|LÈS|LEZ|EN|ET|À|AU|AUX|SUR|SOUS)(?=\s+\S)|(?<=\s)([DL]’)(?=\S)")
# Petit mot marqué à la main, utile quand un nom est coupé sur deux lignes (« MONTAGNY » / « _LES_ BEAUNE »).
PETIT_MOT_MARQUE_RE = re.compile(r"_([^_]+)_")
# Traits d'union à ne pas tracer : contre un article, une préposition ou une abréviation
# courante, soit Saint, Sainte, sur et sous (IISR-5, art. 81-1 § A.a) ; « CLERMONT-F^D » garde le sien (`D42A.svg`).
_MOT_SANS_TRAIT = r"DE|DU|DES|LE|LA|LES|LÈS|LEZ|EN|ET|À|AU|AUX|SUR|SOUS|S/|/S"
TRAIT_AVANT_RE = re.compile(rf"(?<=[^\s-])-(?=(?:{_MOT_SANS_TRAIT})(?:[\s-]|$)|[DL]’|_|S\^TE?\b)")
TRAIT_APRES_RE = re.compile(rf"((?:^|(?<=\s))(?:{_MOT_SANS_TRAIT})|\bS\^TE?|_)-(?=\S)")
ESPACE_PETIT_MOT = 0.55  # blanc de part et d'autre d'un petit mot, en hauteur de capitale (`D31E.svg`)
ESPACE_EXPOSANT = 0.43  # blanc entre un exposant et le mot suivant, en hauteur de capitale (« Sᵀ ÉLOI », `D63C.svg`)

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


def retirer_traits_union(texte: str) -> str:
    """Remplace par un blanc les traits d'union que l'IISR interdit (« ARNAY-LE-DUC » → « ARNAY LE DUC »).

    Ceux entre deux noms restent (« NUITS-SAINT-GEORGES »).
    """
    return TRAIT_APRES_RE.sub(r"\1 ", TRAIT_AVANT_RE.sub(" ", texte))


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
                f"--text={morceau}",  # un texte commençant par « - » n'est pas une option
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


def _etendue(glyph_set, glyphes: list[tuple[str, float, float, float]]) -> tuple[float, float]:
    """Abscisses extrêmes du dessin de glyphes placés."""
    pen = BoundsPen(glyph_set)
    for nom, x_u, y_u, ech in glyphes:
        glyph_set[nom].draw(TransformPen(pen, (ech, 0.0, 0.0, -ech, x_u, y_u)))
    return (pen.bounds[0], pen.bounds[2]) if pen.bounds else (0.0, 0.0)


def _separer_petits_mots(texte: str, automatique: bool) -> list[tuple[str, bool, bool]]:
    """Découpe un texte en (morceau, est un petit mot, blanc réduit avant ce morceau)."""
    trouves = [(m.start(), m.end(), m.group(1).strip()) for m in PETIT_MOT_MARQUE_RE.finditer(texte)]
    if automatique:
        trouves += [(m.start(), m.end(), m.group()) for m in PETITS_MOTS_RE.finditer(texte)]
    if not trouves:
        return [(texte, False, False)]
    morceaux: list[tuple[str, bool, bool]] = []
    debut = 0
    for deb, fin, mot in sorted(trouves):
        avant = texte[debut:deb]
        plein = avant.strip() if debut else avant.rstrip()
        if plein:
            morceaux.append((plein, False, debut > 0 and avant[0].isspace()))
        morceaux.append((mot, True, avant[-1:].isspace()))
        debut = fin
    reste = texte[debut:]
    if reste.strip():
        morceaux.append((reste.lstrip(), False, reste[0].isspace()))
    return morceaux


def vectoriser_ligne(
    cle_police: str,
    texte: str,
    hauteur_capitale_u: float,
    reduire_petits_mots: bool = False,
    interlettrage_u: float = 0.0,
) -> tuple[str, tuple[float, float, float, float], float]:
    """Vectorise une ligne de texte en chemin SVG (ligne de base y=0, sommet capitale y=-H).

    `reduire_petits_mots` : en L1 et L2, articles et prépositions intérieurs réduits de deux gammes, sur la même
    ligne de base (relevé sur `D31E.svg`, `D63C.svg`, `DA31A.svg` ; l'IISR n'énonce pas la règle).
    Les traits d'union voisins d'un petit mot ou d'une abréviation sont d'abord retirés (`retirer_traits_union`).
    Un mot entre soulignés (`_LES_`) est réduit partout dans la ligne, y compris en tête ou en fin.
    Avec cette option, le blanc entre un exposant et le mot suivant est aussi réduit en L1 et L2 (« Sᵀ ÉLOI ») ;
    les panneaux EB gardent un blanc entier, comme `EB10.svg`.
    `interlettrage_u` : blanc ajouté entre deux caractères, espaces compris (registres des panneaux H30).
    """
    font, chemin = charger_police(cle_police)
    texte_norm = normaliser_texte(texte, cle_police)
    if reduire_petits_mots and cle_police in ("L1", "L2"):
        texte_norm = retirer_traits_union(texte_norm)
    if not texte_norm.strip():
        raise ValueError("Tentative de vectorisation d'un texte vide.")

    glyph_set = font.getGlyphSet()
    hmtx = font["hmtx"]
    cap_height = float(getattr(font["OS/2"], "sCapHeight", 0) or round(font["head"].unitsPerEm * 0.7))
    echelle = hauteur_capitale_u / cap_height
    # Exposant et petit mot : caractères réduits de deux gammes (IISR-5, art. 81-1 § A.b) ; exposant aligné par le haut.
    hauteur_exp_u = gamme_inferieure(gamme_inferieure(hauteur_capitale_u / UNITES_PAR_MM_REEL)) * UNITES_PAR_MM_REEL

    # [(nom_glyphe, x, y, échelle)] ; x et y en unités SVG (ligne de base courante y=0).
    glyphes: list[tuple[str, float, float, float]] = []
    x_courant = 0.0

    # `re.split` avec groupe capturant : les rangs impairs sont les exposants.
    for rang, passage in enumerate(EXPOSANT_RE.split(texte_norm)):
        est_exposant = rang % 2 == 1
        ech = hauteur_exp_u / cap_height if est_exposant else echelle
        dy_base = -(hauteur_capitale_u - hauteur_exp_u) if est_exposant else 0.0

        if (
            reduire_petits_mots
            and cle_police in ("L1", "L2")
            and rang
            and not est_exposant
            and passage[:1].isspace()
            and passage.strip()
            and glyphes
        ):
            passage = passage.lstrip()
            droite = _etendue(glyph_set, glyphes)[1]
            nom, x_nom, _, _ = _shaper_morceau(font, chemin, passage[0], cle_police)[0]
            gauche = _etendue(glyph_set, [(nom, x_nom * ech, 0.0, ech)])[0]
            x_courant = droite + ESPACE_EXPOSANT * hauteur_capitale_u - gauche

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
                reduire = reduire_petits_mots and not est_exposant
                pieces = _separer_petits_mots(seg, cle_police in ("L1", "L2")) if reduire else [(seg, False, False)]
                for texte_seg, petit, blanc_reduit in pieces:
                    ech_seg = hauteur_exp_u / cap_height if petit else ech
                    morceau = _shaper_morceau(font, chemin, texte_seg, cle_police)
                    if blanc_reduit and glyphes:
                        droite = _etendue(glyph_set, glyphes)[1]
                        gauche = _etendue(glyph_set, [(nom, x * ech_seg, 0.0, ech_seg) for nom, x, _, _ in morceau])[0]
                        x_courant = droite + ESPACE_PETIT_MOT * hauteur_capitale_u - gauche
                    for nom, x_pos, y_pos, _ in morceau:
                        glyphes.append((nom, x_courant + x_pos * ech_seg, dy_base - y_pos * ech_seg, ech_seg))
                    x_courant += sum(it[3] for it in morceau) * ech_seg

    if interlettrage_u:
        glyphes = [(nom, x + i * interlettrage_u, y, ech) for i, (nom, x, y, ech) in enumerate(glyphes)]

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


def composer_ligne(police: str, texte: str, cap_u: float) -> tuple[str, float, float]:
    """Ligne vectorisée : (tracé, abscisse gauche du dessin, largeur du dessin)."""
    d, (xmin, _, xmax, _), _ = vectoriser_ligne(police, texte, cap_u)
    return d, xmin, xmax - xmin


def ecrire_ligne(ligne: tuple[str, float, float], x: float, base: float, couleur: str) -> str:
    """Dessine une ligne composée : bord gauche en `x`, ligne de base en `base`."""
    d, xmin, _ = ligne
    return f'  <path fill="{couleur}" stroke="none" transform="translate({x - xmin:.1f},{base:.1f})" d="{d}" />'
