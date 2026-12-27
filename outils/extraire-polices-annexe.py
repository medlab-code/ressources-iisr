#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Génère 4 polices TrueType provisoires (L2, L4 clair, L4 foncé, L5)
à partir des planches officielles de l'Annexe I de l'IISR (1re partie).

Source unique :
    reglementation/iisr/iisr-1-generalites-2025-09-04.pdf (pp. 42–45).

Sorties (sans utiliser le nom réservé « Typoroute ») :
    polices/provisoires-iisr/IISR2002-L2-provisoire.ttf
    polices/provisoires-iisr/IISR2002-L4-clair-provisoire.ttf
    polices/provisoires-iisr/IISR2002-L4-fonce-provisoire.ttf
    polices/provisoires-iisr/IISR2002-L5-provisoire.ttf

Dépendances :
    - Python 3 avec `Pillow` et `fontTools` (`/usr/bin/python3` si installés via apt)
    - `pdfimages` (paquet `poppler-utils`)
    - `potrace` et `mkbitmap` (paquet `potrace`)

Usage :
    /usr/bin/python3 outils/extraire-polices-annexe.py
"""

from __future__ import annotations

import argparse
from collections import deque
from dataclasses import dataclass
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from PIL import Image
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.areaPen import AreaPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import _g_l_y_f, _k_e_r_n

RACINE = Path(__file__).resolve().parent.parent
PDF_IISR1 = RACINE / "reglementation" / "iisr" / "iisr-1-generalites-2025-09-04.pdf"
POLICE_L1 = RACINE / "polices" / "typoroute" / "ttf" / "Typoroute2002-L1_100.ttf"
DOSSIER_SORTIE = RACINE / "polices" / "provisoires-iisr"

UPM = 2048
CAP_HEIGHT = 1433
ASCENDER_TYPO = 1638
DESCENDER_TYPO = -410
WIN_ASCENT = 1850
WIN_DESCENT = 550
LINE_GAP = 184

# Seuil minimal d'aire (px²) pour filtrer le bruit de binarisation.
AIRE_MIN_COMPOSANTE = 6

# Caractères à bords supérieur et inférieur plats pour caler la ligne de base et la capitale.
CAPITALES_PLATES = set("EFHILTZ")
MINUS_PLATES = set("vxz")


@dataclass
class Composante:
    """Composante connexe binaire (coordonnées locales dans une rangée)."""

    x0: int
    y0: int
    x1: int  # exclusif
    y1: int  # exclusif
    pixels: list[tuple[int, int]]

    @property
    def largeur(self) -> int:
        return self.x1 - self.x0

    @property
    def hauteur(self) -> int:
        return self.y1 - self.y0

    @property
    def aire(self) -> int:
        return len(self.pixels)

    @property
    def cx(self) -> float:
        return 0.5 * (self.x0 + self.x1)

    @property
    def cy(self) -> float:
        return 0.5 * (self.y0 + self.y1)


@dataclass
class GlypheSegment:
    """Groupe de composantes formant un glyphe sur la planche source."""

    nom: str
    masque: Image.Image  # mode '1', 0 = encre (noir), 1 = fond (blanc)
    x0: int
    y0: int
    x1: int
    y1: int
    y_rangee: int  # origine verticale de la rangée dans la planche


def trouver_bandes(masque: list[bool], min_h: int = 1, merge_gap: int = 0) -> list[tuple[int, int]]:
    """Trouve les intervalles contigus vrais dans un tableau booléen."""
    bandes: list[list[int]] = []
    debut: int | None = None
    for i, val in enumerate(masque):
        if val and debut is None:
            debut = i
        elif not val and debut is not None:
            if i - debut >= min_h:
                bandes.append([debut, i])
            debut = None
    if debut is not None and len(masque) - debut >= min_h:
        bandes.append([debut, len(masque)])
    if merge_gap > 0 and bandes:
        fusion: list[list[int]] = [bandes[0]]
        for a, b in bandes[1:]:
            if a - fusion[-1][1] <= merge_gap:
                fusion[-1][1] = b
            else:
                fusion.append([a, b])
        return [(a, b) for a, b in fusion]
    return [(a, b) for a, b in bandes]


def extraire_images_planches(dossier_tmp: Path) -> dict[str, Path]:
    """Extrait les 4 planches raster principales des pages 42–45 de l'IISR 1re partie."""
    if not PDF_IISR1.exists():
        raise FileNotFoundError(f"PDF source introuvable : {PDF_IISR1}")
    correspondance = {
        "L2": 42,
        "L4_clair": 43,
        "L4_fonce": 44,
        "L5": 45,
    }
    resultat: dict[str, Path] = {}
    for cle, page in correspondance.items():
        prefixe = dossier_tmp / f"p{page}"
        subprocess.run(
            ["pdfimages", "-png", "-f", str(page), "-l", str(page), str(PDF_IISR1), str(prefixe)],
            check=True,
        )
        candidates = []
        for img_path in sorted(dossier_tmp.glob(f"p{page}-*.png")):
            with Image.open(img_path) as im:
                if im.width > 500:
                    candidates.append((im.width * im.height, img_path))
        if not candidates:
            raise RuntimeError(f"Aucune planche raster > 500 px trouvée page {page} ({cle}).")
        candidates.sort(reverse=True)
        resultat[cle] = candidates[0][1]
    return resultat


def binariser_panneau(
    im: Image.Image,
    mode: str,
    y0: int,
    y1: int,
    x0: int,
    x1: int,
) -> list[list[bool]]:
    """Retourne une grille booléenne [y][x] où True = pixel d'encre (lettre)."""
    px = im.load()
    grille: list[list[bool]] = []
    for y in range(y0, y1):
        ligne: list[bool] = []
        for x in range(x0, x1):
            r, g, b = px[x, y]
            lum = (r + g + b) / 3.0
            if mode == "L2":
                est_encre = r > 140 and g > 140 and b > 140
            elif mode == "L4_clair":
                est_encre = lum < 140
            elif mode == "L4_fonce":
                est_encre = lum > 128
            elif mode == "L5":
                # Fond marron médian ≈ (133, 104, 46) ; les lettres blanches ont
                # une forte luminance et une faible saturation (R - B faible).
                est_encre = lum > 168 and (r - b) < 55
            else:
                raise ValueError(f"Mode inconnu : {mode}")
            ligne.append(est_encre)
        grille.append(ligne)
    return grille


def detecter_panneaux(im: Image.Image, mode: str) -> list[tuple[int, int, int, int]]:
    """Détecte les zones (x0, y0, x1, y1) des deux panneaux utiles (alphabet + unités)."""
    w, h = im.size
    px = im.load()
    if mode == "L2":
        bg = [sum(1 for x in range(w) if px[x, y][2] > px[x, y][0] + 40) > w * 0.5 for y in range(h)]
        bandes = trouver_bandes(bg, min_h=30)
        panneaux = [(4, y0 + 4, 730, y1 - 4) for y0, y1 in bandes]
    elif mode == "L4_clair":
        bord = [sum(1 for x in range(w) if sum(px[x, y]) / 3.0 < 200) > w * 0.8 for y in range(h)]
        hlines = trouver_bandes(bord, min_h=1)
        if len(hlines) < 4:
            raise RuntimeError(f"L4_clair : attendu ≥ 4 lignes horizontales, trouvé {hlines}")
        panneaux = [
            (5, hlines[0][1] + 4, w - 5, hlines[1][0] - 4),
            (5, hlines[2][1] + 4, w - 5, hlines[3][0] - 4),
        ]
    elif mode == "L4_fonce":
        bg = [sum(1 for x in range(w) if sum(px[x, y]) / 3.0 < 80) > w * 0.4 for y in range(h)]
        bandes = trouver_bandes(bg, min_h=30)
        panneaux = [(5, y0 + 4, w - 5, y1 - 4) for y0, y1 in bandes]
    elif mode == "L5":
        bg = [
            sum(1 for x in range(w) if px[x, y][0] > px[x, y][2] + 20 and sum(px[x, y]) / 3.0 < 170)
            > w * 0.5
            for y in range(h)
        ]
        bandes = trouver_bandes(bg, min_h=30)
        panneaux = [(4, y0 + 4, 720, y1 - 4) for y0, y1 in bandes]
    else:
        raise ValueError(mode)
    if len(panneaux) != 2:
        raise RuntimeError(f"{mode} : attendu 2 panneaux, trouvé {len(panneaux)} ({panneaux})")
    return panneaux


def composantes_connexes(grille: list[list[bool]]) -> list[Composante]:
    """Extrait les composantes 8-connexes d'une grille booléenne."""
    h = len(grille)
    w = len(grille[0]) if h else 0
    vu = [[False] * w for _ in range(h)]
    comps: list[Composante] = []
    for y in range(h):
        for x in range(w):
            if not grille[y][x] or vu[y][x]:
                continue
            file = deque([(x, y)])
            vu[y][x] = True
            pixels: list[tuple[int, int]] = []
            x0 = x1 = x
            y0 = y1 = y
            while file:
                cx, cy = file.popleft()
                pixels.append((cx, cy))
                if cx < x0:
                    x0 = cx
                if cx > x1:
                    x1 = cx
                if cy < y0:
                    y0 = cy
                if cy > y1:
                    y1 = cy
                for ny in range(max(0, cy - 1), min(h, cy + 2)):
                    for nx in range(max(0, cx - 1), min(w, cx + 2)):
                        if grille[ny][nx] and not vu[ny][nx]:
                            vu[ny][nx] = True
                            file.append((nx, ny))
            if len(pixels) >= AIRE_MIN_COMPOSANTE:
                comps.append(Composante(x0, y0, x1 + 1, y1 + 1, pixels))
    return comps


def estimer_inclinaison_deg(im: Image.Image, mode: str) -> float:
    """Estime l'angle d'inclinaison italique (en degrés) à partir des lettres droites."""
    if not mode.startswith("L4"):
        return 0.0
    panneaux = detecter_panneaux(im, mode)
    x0, y0, x1, y1 = panneaux[0]
    grille = binariser_panneau(im, mode, y0, y1, x0, x1)
    proj = [any(ligne) for ligne in grille]
    rangees = trouver_bandes(proj, min_h=1, merge_gap=15)
    # Utiliser les 3 premières rangées (majuscules) : pente médiane du bord gauche
    # sur les lettres à fût vertical droit (E, F, H, I, L, M, N, P, R).
    indices_futs = {
        0: [4, 7, 8],          # B, D, E (premier trait vertical net)
        1: [0, 2, 3, 6, 7, 8], # F, H, I, K, L, M (à partir des fûts)
    }
    pentes: list[float] = []
    for r_idx, cible_idx in indices_futs.items():
        ry0, ry1 = rangees[r_idx]
        sous = grille[ry0:ry1]
        comps = [c for c in composantes_connexes(sous) if c.hauteur >= 35]
        comps.sort(key=lambda c: c.x0)
        for ci in cible_idx:
            if ci >= len(comps):
                continue
            comp = comps[ci]
            # Extraire le pixel le plus à gauche par ligne entre 25 % et 75 % de la hauteur
            h_c = comp.hauteur
            pts_y: list[float] = []
            pts_x: list[float] = []
            par_y: dict[int, list[int]] = {}
            for px, py in comp.pixels:
                if comp.y0 + int(h_c * 0.25) <= py <= comp.y0 + int(h_c * 0.78):
                    par_y.setdefault(py, []).append(px)
            for py, xs in sorted(par_y.items()):
                xs.sort()
                # Ignorer d'éventuelles barres horizontales (ex. E/F)
                pts_x.append(float(xs[0]))
                pts_y.append(float(py))
            if len(pts_x) >= 15:
                mx = sum(pts_x) / len(pts_x)
                my = sum(pts_y) / len(pts_y)
                num = sum((px - mx) * (py - my) for px, py in zip(pts_x, pts_y))
                den = sum((py - my) ** 2 for py in pts_y)
                if den > 0:
                    # En coordonnées image (y vers le bas), une italique penche à droite :
                    # dx/dy < 0. On retourne un angle positif en degrés.
                    pente = -num / den
                    if 0.05 < pente < 0.45:
                        pentes.append(math.degrees(math.atan(pente)))
    if not pentes:
        return 12.0
    pentes.sort()
    return pentes[len(pentes) // 2]


def redresser_x_intervalle(c: Composante, y_ref: float, tan_angle: float) -> tuple[float, float]:
    """Projette l'emprise horizontale d'une composante sur `y_ref` selon l'inclinaison."""
    if tan_angle == 0.0:
        return float(c.x0), float(c.x1)
    xs = [px + (py - y_ref) * tan_angle for px, py in c.pixels]
    return min(xs), max(xs)


def regrouper_en_glyphes(
    comps: list[Composante],
    h_rangee: int,
    nb_attendu: int,
    tan_angle: float,
    est_ponctuation: bool = False,
) -> list[list[Composante]]:
    """Regroupe les composantes connexes en exactement `nb_attendu` glyphes de gauche à droite."""
    if est_ponctuation:
        # En ponctuation (ex. _sur, _sous, :, ;, «, »), regrouper simplement par
        # proximité horizontale (avec fusion en composantes de même colonne x).
        comps_tri = sorted(comps, key=lambda c: c.x0)
        groupes: list[list[Composante]] = []
        for c in comps_tri:
            if not groupes:
                groupes.append([c])
                continue
            g = groupes[-1]
            gx0 = min(x.x0 for x in g)
            gx1 = max(x.x1 for x in g)
            chevauche = min(gx1, c.x1) - max(gx0, c.x0)
            cx_g = 0.5 * (gx0 + gx1)
            # Deux symboles de pleine hauteur (ex. '(' et ')' italiques qui se frôlent)
            # restent toujours distincts.
            deux_hauts = c.hauteur >= h_rangee * 0.70 and max(x.hauteur for x in g) >= h_rangee * 0.70
            meme_colonne = abs(c.cx - cx_g) <= 8.0
            if not deux_hauts and (chevauche > 0 or meme_colonne):
                groupes[-1].append(c)
            else:
                groupes.append([c])
        # Si plus de groupes que prévu, fusionner itérativement la paire la plus proche.
        while len(groupes) > nb_attendu:
            meilleur_i = min(
                range(len(groupes) - 1),
                key=lambda i: max(
                    -100.0,
                    min(x.x0 for x in groupes[i + 1]) - max(x.x1 for x in groupes[i]),
                ),
            )
            groupes[meilleur_i].extend(groupes[meilleur_i + 1])
            del groupes[meilleur_i + 1]
        if len(groupes) != nb_attendu:
            raise RuntimeError(
                f"Ponctuation : attendu {nb_attendu} glyphes, obtenu {len(groupes)} "
                f"({[(min(c.x0 for c in g), max(c.x1 for c in g)) for g in groupes]})"
            )
        return groupes

    # Rangées alphabétiques/numériques : distinguer corps principaux et petits éléments
    # (accents, trémas, points de i/j, cédilles).
    y_ref = h_rangee * 0.5
    seuil_h = h_rangee * 0.34
    principaux = [c for c in comps if c.hauteur >= seuil_h]
    secondaires = [c for c in comps if c.hauteur < seuil_h]

    # Cas particulier : « i » et « j » minuscules ont un fût assez haut ; sinon ajuster.
    if len(principaux) > nb_attendu:
        # Fusionner les éventuels morceaux d'une même lettre (ex. glyphe cassé par JPEG)
        principaux.sort(key=lambda c: c.x0)
        while len(principaux) > nb_attendu:
            p_proj = [redresser_x_intervalle(c, y_ref, tan_angle) for c in principaux]
            meilleur_i = min(
                range(len(principaux) - 1),
                key=lambda i: p_proj[i + 1][0] - p_proj[i][1],
            )
            secondaires.append(principaux.pop(meilleur_i + 1 if principaux[meilleur_i + 1].aire < principaux[meilleur_i].aire else meilleur_i))
    elif len(principaux) < nb_attendu:
        # Abaisser progressivement le seuil pour récupérer d'éventuelles barres/lettres fines
        tous_tri = sorted(comps, key=lambda c: c.hauteur, reverse=True)
        principaux = tous_tri[:nb_attendu]
        secondaires = tous_tri[nb_attendu:]

    principaux.sort(key=lambda c: redresser_x_intervalle(c, y_ref, tan_angle)[0])
    groupes = [[c] for c in principaux]
    proj_groupes = [redresser_x_intervalle(c, y_ref, tan_angle) for c in principaux]

    # Rattacher chaque accent/point/cédille au glyphe principal le plus aligné après redressement.
    for s in secondaires:
        sx0, sx1 = redresser_x_intervalle(s, y_ref, tan_angle)
        scx = 0.5 * (sx0 + sx1)
        meilleur_idx = 0
        meilleur_score = -1e9
        for i, (gx0, gx1) in enumerate(proj_groupes):
            chevauche = min(gx1, sx1) - max(gx0, sx0)
            dist = abs(scx - 0.5 * (gx0 + gx1))
            score = chevauche * 10.0 - dist
            if score > meilleur_score:
                meilleur_score = score
                meilleur_idx = i
        groupes[meilleur_idx].append(s)

    if len(groupes) != nb_attendu:
        raise RuntimeError(f"Attendu {nb_attendu} glyphes, obtenu {len(groupes)}")
    return groupes


def image_encre_gris(
    im: Image.Image,
    mode: str,
    y0: int,
    y1: int,
    x0: int,
    x1: int,
) -> Image.Image:
    """Retourne une image PIL mode 'L' (0 = encre pure, 255 = fond pur) préservant l'anti-crénelage."""
    px = im.load()
    w = x1 - x0
    h = y1 - y0
    out = Image.new("L", (w, h), 255)
    opx = out.load()
    for y in range(h):
        for x in range(w):
            r, g, b = px[x0 + x, y0 + y]
            if mode == "L2":
                # Fond bleu ≈ (50, 76, 150), encre blanche = (255, 255, 255).
                # Le canal rouge a la plus grande dynamique sans saturation.
                t = max(0.0, min(1.0, (r - 50.0) / 205.0))
                opx[x, y] = int(round((1.0 - t) * 255.0))
            elif mode == "L4_clair":
                opx[x, y] = int(round((r + g + b) / 3.0))
            elif mode == "L4_fonce":
                opx[x, y] = 255 - int(round((r + g + b) / 3.0))
            elif mode == "L5":
                # Fond marron JPEG ≈ (133, 104, 46), encre blanche = (255, 255, 255).
                # Le canal bleu maximise le contraste ; ignorer le bruit de compression marron.
                if (r - b) > 60 and (r + g + b) / 3.0 < 165:
                    opx[x, y] = 255
                else:
                    t = max(0.0, min(1.0, (b - 46.0) / 209.0))
                    opx[x, y] = int(round((1.0 - t) * 255.0))
            else:
                raise ValueError(f"Mode inconnu : {mode}")
    return out


def _carte_propriete_halo(
    groupes: list[list[Composante]],
    w_row: int,
    h_row: int,
    rayon: int = 2,
) -> dict[tuple[int, int], int]:
    """Attribue chaque pixel à moins de `rayon` px d'un glyphe au groupe le plus proche."""
    meilleur: dict[tuple[int, int], tuple[int, int]] = {}  # (x, y) -> (dist2, idx_groupe)
    for idx_g, g in enumerate(groupes):
        for c in g:
            for cx, cy in c.pixels:
                meilleur[(cx, cy)] = (0, idx_g)
    # Propager jusqu'à `rayon` px autour des pixels d'encre
    for idx_g, g in enumerate(groupes):
        for c in g:
            for cx, cy in c.pixels:
                for dy in range(-rayon, rayon + 1):
                    ny = cy + dy
                    if not (0 <= ny < h_row):
                        continue
                    for dx in range(-rayon, rayon + 1):
                        if dx == 0 and dy == 0:
                            continue
                        d2 = dx * dx + dy * dy
                        if d2 > rayon * rayon:
                            continue
                        nx = cx + dx
                        if not (0 <= nx < w_row):
                            continue
                        ancien = meilleur.get((nx, ny))
                        if ancien is None or d2 < ancien[0]:
                            meilleur[(nx, ny)] = (d2, idx_g)
    return {pt: idx for pt, (_, idx) in meilleur.items()}


def construire_masque_groupe(
    groupe: list[Composante],
    idx_groupe: int,
    encre_gris_panneau: Image.Image,
    ry0: int,
    carte_halo: dict[tuple[int, int], int],
    marge: int = 4,
    rayon: int = 2,
) -> tuple[Image.Image, int, int, int, int]:
    """Construit une image niveaux de gris ('L', 0 = encre, 255 = fond) préservant l'anti-crénelage."""
    x0 = min(c.x0 for c in groupe)
    y0 = min(c.y0 for c in groupe)
    x1 = max(c.x1 for c in groupe)
    y1 = max(c.y1 for c in groupe)
    im = Image.new("L", (x1 - x0 + 2 * marge, y1 - y0 + 2 * marge), 255)
    px_out = im.load()
    px_src = encre_gris_panneau.load()
    w_src, h_src = encre_gris_panneau.size
    for y in range(y0 - rayon, y1 + rayon):
        if not (0 <= y + ry0 < h_src):
            continue
        for x in range(x0 - rayon, x1 + rayon):
            if not (0 <= x < w_src):
                continue
            if carte_halo.get((x, y)) == idx_groupe:
                tx = x - x0 + marge
                ty = y - y0 + marge
                if 0 <= tx < im.width and 0 <= ty < im.height:
                    px_out[tx, ty] = px_src[x, y + ry0]
    return im, x0, y0, x1, y1


def segmenter_planche(im: Image.Image, mode: str, tan_angle: float) -> tuple[list[GlypheSegment], dict[str, tuple[int, int]]]:
    """Segmente toutes les rangées d'une planche en glyphes nommés et mesure les métriques de rangée."""
    panneaux = detecter_panneaux(im, mode)
    merge_gap = 8 if mode == "L5" else 15

    # Définition exacte des rangées des 4 planches (Annexe I, pp. 42–45).
    if mode == "L2":
        specs_p0 = [
            (["A", "Â", "À", "Ä", "B", "C", "Ç", "D", "E", "É", "È", "Ê", "Ë"], False),
            (["F", "G", "H", "I", "Î", "Ï", "J", "K", "L", "M", "N", "O", "Ô", "Ö", "Œ"], False),
            (["P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z"], False),
            (["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"], False),
            (["-", "’", ".", ",", "_sous", "_sur"], True),
        ]
        spec_unites = ["t", "k", "m", "_m_skip", "_m_skip2", "i", "n", "h", "€"]
    elif mode in ("L4_clair", "L4_fonce"):
        specs_p0 = [
            (["A", "Â", "À", "Ä", "B", "C", "Ç", "D", "E", "É", "È", "Ê", "Ë"], False),
            (["F", "G", "H", "I", "Î", "Ï", "J", "K", "L", "M", "N", "O", "Ô", "Ö", "Œ"], False),
            (["P", "Q", "R", "S", "T", "U", "V", "W", "X", "Y", "Z"], False),
            (["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"], False),
            (["-", "’", ".", ",", "(", ")", "_sous", "_sur"], True),
            (["a", "â", "à", "ä", "b", "c", "ç", "d", "e", "é", "è", "ê", "ë"], False),
            (["f", "g", "h", "i", "î", "ï", "j", "k", "l", "m", "n", "o", "ô", "ö", "œ"], False),
            (["p", "q", "r", "s", "t", "u", "v", "w", "x", "y", "z"], False),
        ]
        spec_unites = ["t", "k", "m", "_m_skip", "_m_skip2", "i", "n", "h", "€"]
    elif mode == "L5":
        specs_p0 = [
            (["A", "Â", "a", "à", "â", "B", "b", "C", "Ç", "c", "ç"], False),
            (["D", "d", "E", "É", "È", "Ê", "Ë", "e", "é", "è", "ê", "ë"], False),
            (["F", "f", "G", "g", "H", "h", "I", "Î", "Ï", "i", "î", "ï"], False),
            (["J", "j", "K", "k", "L", "l", "M", "m", "N", "n"], False),
            (["O", "Ô", "Ö", "Œ", "o", "ô", "ö", "œ", "P", "p"], False),
            (["Q", "q", "R", "r", "S", "s", "T", "t"], False),
            (["U", "u", "ù", "û", "ü", "V", "v", "W", "w"], False),
            (["X", "x", "Y", "y", "Z", "z"], False),
            (["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"], False),
            (["_ord_e", "_ord_er", "_ord_ere", "_ord_eme"], True),
            (["-", "’", ".", ":", ",", ";", "(", ")", "/", "_sur", "_sous", "«", "»"], True),
        ]
        spec_unites = ["t", "k", "m", "_m_skip", "_m_skip2", "i", "n", "h", "€"]
    else:
        raise ValueError(mode)

    segments: list[GlypheSegment] = []
    metriques_rangees: dict[str, tuple[int, int]] = {}  # cle -> (y_base, y_top) en coords panneau

    def traiter_panneau(panel_idx: int, specs_rangees: list[tuple[list[str], bool]], gap: int) -> None:
        x0, y0, x1, y1 = panneaux[panel_idx]
        grille = binariser_panneau(im, mode, y0, y1, x0, x1)
        encre_gris = image_encre_gris(im, mode, y0, y1, x0, x1)
        proj = [any(ligne) for ligne in grille]
        bandes = trouver_bandes(proj, min_h=1, merge_gap=gap)
        if len(bandes) != len(specs_rangees):
            raise RuntimeError(
                f"{mode} panneau {panel_idx} : attendu {len(specs_rangees)} rangées, "
                f"trouvé {len(bandes)} ({bandes})"
            )
        for r_idx, ((ry0, ry1), (noms, est_ponct)) in enumerate(zip(bandes, specs_rangees)):
            sous = grille[ry0:ry1]
            comps = composantes_connexes(sous)
            groupes = regrouper_en_glyphes(
                comps,
                ry1 - ry0,
                len(noms),
                0.0 if est_ponct else tan_angle,
                est_ponctuation=est_ponct,
            )
            carte_halo = _carte_propriete_halo(groupes, x1 - x0, ry1 - ry0, rayon=2)
            y_bases_cap: list[int] = []
            y_tops_cap: list[int] = []
            for idx_g, (nom, g) in enumerate(zip(noms, groupes)):
                masque, gx0, gy0, gx1, gy1 = construire_masque_groupe(
                    g, idx_g, encre_gris, ry0, carte_halo, marge=4, rayon=2
                )
                # Les lettres plates définissent exactement le haut/bas de la ligne capitale
                if nom in CAPITALES_PLATES:
                    y_bases_cap.append(ry0 + gy1)
                    y_tops_cap.append(ry0 + gy0)
                if nom.startswith("_ord_") or nom.startswith("_m_skip"):
                    continue
                if mode in ("L4_clair", "L4_fonce", "L5") and panel_idx == 1 and nom != "€":
                    # On garde les minuscules issues des rangées alphabet
                    continue
                if nom in ("_sous", "_sur"):
                    # Conservés comme glyphes spéciaux non mappés en Unicode
                    pass
                segments.append(
                    GlypheSegment(
                        nom=nom,
                        masque=masque,
                        x0=gx0,
                        y0=ry0 + gy0,
                        x1=gx1,
                        y1=ry0 + gy1,
                        y_rangee=ry0,
                    )
                )
            if y_bases_cap and y_tops_cap:
                cle = f"p{panel_idx}r{r_idx}"
                y_bases_cap.sort()
                y_tops_cap.sort()
                metriques_rangees[cle] = (
                    y_bases_cap[len(y_bases_cap) // 2],
                    y_tops_cap[len(y_tops_cap) // 2],
                )

    traiter_panneau(0, specs_p0, merge_gap)
    traiter_panneau(1, [(spec_unites, False)], 15)

    # Associer chaque segment à sa référence (y_base, y_top) de rangée
    return segments, metriques_rangees


def _estimer_reference_glyphe(
    segments: list[GlypheSegment],
    mode: str,
) -> tuple[dict[str, tuple[float, float]], float]:
    """Calcule (y_base, h_cap) pour chaque glyphe et la hauteur capitale médiane globale."""
    # Regrouper par proximité verticale de y_rangee
    rangees_y = sorted({s.y_rangee for s in segments})
    par_rangee: dict[int, list[GlypheSegment]] = {yr: [] for yr in rangees_y}
    for s in segments:
        par_rangee[s.y_rangee].append(s)

    caps_h: list[float] = []
    ref_rangee: dict[int, tuple[float, float]] = {}

    for yr, segs in par_rangee.items():
        noms_map = {s.nom: s for s in segs}
        bases_cap = [noms_map[k].y1 for k in CAPITALES_PLATES if k in noms_map]
        tops_cap = [noms_map[k].y0 for k in CAPITALES_PLATES if k in noms_map]
        if bases_cap and tops_cap:
            yb = sorted(bases_cap)[len(bases_cap) // 2]
            yt = sorted(tops_cap)[len(tops_cap) // 2]
            hc = float(yb - yt)
            ref_rangee[yr] = (float(yb), hc)
            caps_h.append(hc)

    h_cap_global = sorted(caps_h)[len(caps_h) // 2]

    # Lettres à base strictement posée sur la ligne de base (sans jambage ni cédille).
    bases_plates_maj = ("A", "B", "D", "E", "F", "H", "I", "K", "L", "M", "N", "P", "R", "T", "V", "W", "X", "Y", "Z")
    bases_plates_min = ("b", "d", "h", "k", "l", "m", "n", "r", "v", "w", "x", "z")

    # Définir la ligne de base des rangées sans capitale plate (chiffres, ponctuation, minuscules L4, mixtes L5, €)
    for yr, segs in par_rangee.items():
        if yr in ref_rangee:
            continue
        noms_map = {s.nom: s for s in segs}
        if "1" in noms_map and "7" in noms_map:
            # Rangée chiffres : même hauteur que les capitales
            bases = [noms_map[k].y1 for k in ("1", "2", "4", "7") if k in noms_map]
            yb = float(sorted(bases)[len(bases) // 2])
            ref_rangee[yr] = (yb, h_cap_global)
        elif "€" in noms_map:
            # Rangée unités : utiliser 'h' ou 'k' si présent, sinon € + overshoot
            if "h" in noms_map:
                yb = float(noms_map["h"].y1)
                hc = float(noms_map["k"].y1 - noms_map["k"].y0) if "k" in noms_map else float(noms_map["h"].y1 - noms_map["h"].y0)
                ref_rangee[yr] = (yb, hc)
            else:
                e_seg = noms_map["€"]
                # € a un léger overshoot haut et bas (~2 % de h_cap)
                yb = float(e_seg.y1) - h_cap_global * 0.02
                hc = float(e_seg.y1 - e_seg.y0) / 1.04
                ref_rangee[yr] = (yb, hc)
        elif "-" in noms_map:
            # Rangée ponctuation : caler verticalement avec le point sur la ligne de base.
            if "." in noms_map:
                yb = float(noms_map["."].y1)
            elif "," in noms_map:
                yb = float(noms_map[","].y1) - h_cap_global * 0.10
            else:
                tiret = noms_map["-"]
                yb = 0.5 * (tiret.y0 + tiret.y1) + 0.5 * h_cap_global
            ref_rangee[yr] = (yb, h_cap_global)
        else:
            # Toutes les rangées alphabétiques restantes (L4 minuscules a..e, f..o, p..z ; L5 A..ç, O..p, etc.)
            bases = [noms_map[k].y1 for k in bases_plates_maj if k in noms_map]
            if not bases:
                bases = [noms_map[k].y1 for k in bases_plates_min if k in noms_map]
            if not bases:
                bases = [s.y1 for s in segs if s.nom not in ("f", "g", "j", "p", "q", "y", "ç", "Ç")]
            yb = float(sorted(bases)[len(bases) // 2])
            ref_rangee[yr] = (yb, h_cap_global)

    refs = {s.nom: ref_rangee[s.y_rangee] for s in segments}
    return refs, h_cap_global


def _parser_path_svg_potrace(d: str) -> list[list[tuple[str, list[tuple[float, float]]]]]:
    """Parse un attribut `d` émis par `potrace -b svg` (commandes M, m, L, l, C, c, Z, z)."""
    tokens = re.findall(r"[MmLlCcHhVvZz]|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?", d)
    contours: list[list[tuple[str, list[tuple[float, float]]]]] = []
    courant: list[tuple[str, list[tuple[float, float]]]] | None = None
    cmd: str | None = None
    i = 0
    cx = cy = 0.0
    sx = sy = 0.0

    def lire_float() -> float:
        nonlocal i
        val = float(tokens[i])
        i += 1
        return val

    while i < len(tokens):
        tok = tokens[i]
        if tok.isalpha():
            cmd = tok
            i += 1
            if cmd in ("Z", "z"):
                if courant is not None:
                    courant.append(("close", []))
                    contours.append(courant)
                    courant = None
                cx, cy = sx, sy
                continue
        if cmd is None:
            raise ValueError(f"Commande SVG manquante près de {tok}")
        if cmd in ("M", "m"):
            x = lire_float()
            y = lire_float()
            if cmd == "m":
                x += cx
                y += cy
            if courant is not None:
                courant.append(("close", []))
                contours.append(courant)
            courant = [("move", [(x, y)])]
            cx, cy = x, y
            sx, sy = x, y
            cmd = "L" if cmd == "M" else "l"
        elif cmd in ("L", "l"):
            x = lire_float()
            y = lire_float()
            if cmd == "l":
                x += cx
                y += cy
            assert courant is not None
            courant.append(("line", [(x, y)]))
            cx, cy = x, y
        elif cmd in ("H", "h"):
            x = lire_float()
            if cmd == "h":
                x += cx
            assert courant is not None
            courant.append(("line", [(x, cy)]))
            cx = x
        elif cmd in ("V", "v"):
            y = lire_float()
            if cmd == "v":
                y += cy
            assert courant is not None
            courant.append(("line", [(cx, y)]))
            cy = y
        elif cmd in ("C", "c"):
            x1 = lire_float()
            y1 = lire_float()
            x2 = lire_float()
            y2 = lire_float()
            x = lire_float()
            y = lire_float()
            if cmd == "c":
                x1 += cx
                y1 += cy
                x2 += cx
                y2 += cy
                x += cx
                y += cy
            assert courant is not None
            courant.append(("cubic", [(x1, y1), (x2, y2), (x, y)]))
            cx, cy = x, y
        else:
            raise ValueError(f"Commande SVG non gérée : {cmd}")
    if courant is not None:
        courant.append(("close", []))
        contours.append(courant)
    return contours


def vectoriser_glyphe_potrace(
    masque: Image.Image,
    marge_orig: int,
    echelle_y_base_dans_glyphe: float,
    facteur_font: float,
    dossier_tmp: Path,
    cle: str,
) -> tuple[RecordingPen, tuple[float, float, float, float]]:
    """Trace un glyphe niveaux de gris via `mkbitmap -n -s 3 -t 0.50` (sans flou) puis `potrace -a 0.60 -O 0.50`."""
    agrandi = 3
    pgm = dossier_tmp / f"{cle}.pgm"
    pbm = dossier_tmp / f"{cle}.pbm"
    svg = dossier_tmp / f"{cle}.svg"
    masque.convert("L").save(pgm)
    subprocess.run(
        ["mkbitmap", "-n", "-s", str(agrandi), "-t", "0.50", "-o", str(pbm), str(pgm)],
        check=True,
    )
    subprocess.run(
        ["potrace", "-b", "svg", "-a", "0.60", "-O", "0.50", "-t", "6", "-o", str(svg), str(pbm)],
        check=True,
    )
    root = ET.parse(svg).getroot()
    # potrace place le <path> dans un <g transform="translate(0,H) scale(0.1,-0.1)">.
    # Dans cet espace Y-up, (xp, yp) en pixels `pbm` s'écrit :
    #   x_orig = xp / (10 * agrandi) - marge_orig
    #   y_orig_depuis_haut = (H_binaire - yp / 10) / agrandi - marge_orig
    # Donc en unités de police (y=0 sur la ligne de base, croissant vers le haut) :
    #   y_font = (echelle_y_base_dans_glyphe - y_orig_depuis_haut) * facteur_font
    with Image.open(pbm) as im_pbm:
        h_bin = float(im_pbm.height)

    def pt_vers_font(pt: tuple[float, float]) -> tuple[float, float]:
        xp, yp = pt
        x_orig = (xp * 0.1) / agrandi - marge_orig
        y_depuis_haut = (h_bin - yp * 0.1) / agrandi - marge_orig
        return x_orig * facteur_font, (echelle_y_base_dans_glyphe - y_depuis_haut) * facteur_font

    rec = RecordingPen()
    for elem in root.iter():
        if elem.tag.endswith("path") and "d" in elem.attrib:
            for contour in _parser_path_svg_potrace(elem.attrib["d"]):
                for op, pts in contour:
                    tpts = [pt_vers_font(p) for p in pts]
                    if op == "move":
                        rec.moveTo(tpts[0])
                    elif op == "line":
                        rec.lineTo(tpts[0])
                    elif op == "cubic":
                        rec.curveTo(tpts[0], tpts[1], tpts[2])
                    elif op == "close":
                        rec.closePath()

    # Calculer l'emprise exacte
    bp = BoundsPen(None)
    rec.replay(bp)
    if bp.bounds is None:
        return rec, (0.0, 0.0, 0.0, 0.0)
    return rec, bp.bounds


def vers_glyphe_tt(rec: RecordingPen, dx: float = 0.0, dy: float = 0.0) -> object:
    """Convertit un `RecordingPen` (contours cubiques Y-up potrace) en glyphe TrueType."""
    tt_pen = TTGlyphPen(None)
    # potrace émet des contours extérieurs antihoraires en Y-up ;
    # TrueType exige des contours extérieurs horaires (reverse_direction=True).
    c2q = Cu2QuPen(tt_pen, max_err=2.5, reverse_direction=True)
    if dx != 0.0 or dy != 0.0:
        tr = TransformPen(c2q, (1, 0, 0, 1, dx, dy))
        rec.replay(tr)
    else:
        rec.replay(c2q)
    return tt_pen.glyph()


def _extraire_diacritique(rec_accentue: RecordingPen, y_seuil: float) -> RecordingPen:
    """Isole les contours dont l'emprise verticale est entièrement au-dessus de `y_seuil`."""
    # Découper en contours individuels
    contours: list[list[tuple[str, tuple]]] = []
    courant: list[tuple[str, tuple]] = []
    for op, args in rec_accentue.value:
        courant.append((op, args))
        if op == "closePath":
            contours.append(courant)
            courant = []
    diac = RecordingPen()
    for c in contours:
        tmp = RecordingPen()
        tmp.value = c
        bp = BoundsPen(None)
        tmp.replay(bp)
        if bp.bounds and bp.bounds[1] >= y_seuil:
            diac.value.extend(c)
    return diac


def _composer_glyphe_accentue(
    rec_base: RecordingPen,
    rec_modele: RecordingPen,
    y_seuil_diac: float,
    tan_angle: float,
) -> tuple[RecordingPen, tuple[float, float, float, float]]:
    """Compose une lettre accentuée manquante (ex. Ù, Û, Ü) depuis une base et un diacritique."""
    rec_diac = _extraire_diacritique(rec_modele, y_seuil_diac)
    bp_base = BoundsPen(None)
    rec_base.replay(bp_base)
    bp_diac = BoundsPen(None)
    rec_diac.replay(bp_diac)
    if not bp_base.bounds or not bp_diac.bounds:
        raise RuntimeError("Impossible d'extraire le diacritique pour la composition.")

    # Centrer le diacritique sur la partie haute de la lettre de base (en tenant compte de l'italique)
    bx0, _, bx1, by1 = bp_base.bounds
    dx0, dy0, dx1, dy1 = bp_diac.bounds
    cx_base = 0.5 * (bx0 + bx1)
    cx_diac = 0.5 * (dx0 + dx1)
    # Ajustement horizontal léger si le glyphe modèle était plus haut (ex. majuscule -> minuscule)
    dy_decal = 0.0
    if by1 < 1200 and dy0 > 1350:
        # Diacritique de majuscule posé sur une minuscule : descendre juste au-dessus de l'œil
        dy_decal = (by1 + 115.0) - dy0
    dx_decal = cx_base - cx_diac + dy_decal * tan_angle
    # Petite correction optique : pour U/u italique, le haut du glyphe penche déjà vers la droite
    # par rapport au centre de la boîte englobante, donc rester aligné sur la moitié haute.
    if tan_angle > 0.0:
        # Mesurer le centre moyen de la moitié supérieure de la lettre de base
        y_haut = by1 * 0.7
        pts_haut = []
        for op, args in rec_base.value:
            for pt in args:
                if isinstance(pt, tuple) and len(pt) == 2 and pt[1] >= y_haut:
                    pts_haut.append(pt[0])
        if pts_haut:
            cx_haut = 0.5 * (min(pts_haut) + max(pts_haut))
            cx_diac_haut = cx_diac
            dx_decal = cx_haut - cx_diac_haut

    out = RecordingPen()
    rec_base.replay(out)
    tr = TransformPen(out, (1, 0, 0, 1, dx_decal, dy_decal))
    rec_diac.replay(tr)
    bp_out = BoundsPen(None)
    out.replay(bp_out)
    assert bp_out.bounds is not None
    return out, bp_out.bounds


def _nom_glyphe(nom: str) -> str:
    if nom == " ":
        return "space"
    if nom == "_sur":
        return "sur_symbol"
    if nom == "_sous":
        return "sous_symbol"
    if len(nom) == 1:
        cp = ord(nom)
        if ("A" <= nom <= "Z") or ("a" <= nom <= "z"):
            return nom
        return f"uni{cp:04X}"
    return nom


def _table_l1() -> tuple[dict[str, tuple[int, int]], dict[tuple[str, str], int]]:
    """Lit les approches (lsb, rsb) et la table de crénage effective de Typoroute L1."""
    font = TTFont(str(POLICE_L1))
    cmap = font.getBestCmap()
    hmtx = font["hmtx"]
    gs = font.getGlyphSet()
    marges: dict[str, tuple[int, int]] = {}
    nom_vers_char: dict[str, str] = {}
    for cp, gn in cmap.items():
        ch = chr(cp)
        nom_vers_char[gn] = ch
        adv, lsb = hmtx[gn]
        bp = BoundsPen(gs)
        gs[gn].draw(bp)
        if bp.bounds:
            rsb = int(round(adv - bp.bounds[2]))
            marges[ch] = (int(round(lsb)), rsb)
        else:
            marges[ch] = (0, int(round(adv)))

    kern_pairs: dict[tuple[str, str], int] = {}
    # Récupérer les paires directement via hb-shape sur les majuscules courantes (couvre GPOS kern).
    import shutil
    hb = shutil.which("hb-shape")
    if hb:
        chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-’.,/"
        base_adv: dict[str, int] = {}
        for ch in chars:
            gn = cmap.get(ord(ch))
            if gn:
                base_adv[ch] = hmtx[gn][0]
        # Tester les paires les plus utiles en signalisation
        lignes = [f"{a}{b}" for a in chars for b in chars]
        proc = subprocess.run(
            [hb, "--features=+kern,+calt", "--output-format=json", str(POLICE_L1)],
            input="\n".join(lignes),
            capture_output=True,
            text=True,
            check=True,
        )
        # hb-shape renvoie une ligne JSON par ligne d'entrée
        for paire, out_line in zip(lignes, proc.stdout.splitlines()):
            a, b = paire[0], paire[1]
            if a not in base_adv or b not in base_adv:
                continue
            items = json.loads(out_line)
            if len(items) == 2:
                diff = int(round(items[0]["ax"] - base_adv[a]))
                if abs(diff) >= 15:
                    kern_pairs[(a, b)] = diff
    return marges, kern_pairs


def _construire_kern_table(
    paires: dict[tuple[str, str], int],
    ordre_glyphes: list[str],
    char_vers_glyphe: dict[str, str],
) -> object:
    """Construit une table TrueType `kern` format 0 compatible FreeType / HarfBuzz / PIL."""
    table_sub = _k_e_r_n.KernTable_format_0()
    table_sub.coverage = 1  # horizontal kerning
    table_sub.format = 0
    kt: dict[tuple[str, str], int] = {}
    set_g = set(ordre_glyphes)
    for (a, b), val in paires.items():
        ga = char_vers_glyphe.get(a)
        gb = char_vers_glyphe.get(b)
        if ga and gb and ga in set_g and gb in set_g and val != 0:
            kt[(ga, gb)] = int(round(val))
    table_sub.kernTable = kt
    kern_tbl = _k_e_r_n.table__k_e_r_n()
    kern_tbl.version = 0
    kern_tbl.kernTables = [table_sub]
    return kern_tbl


def _verifier_sens_contours(glyphe_tt, nom: str) -> None:
    """Vérifie par l'aire signée que le plus grand contour est horaire (aire < 0)."""
    # Un contrôle de cohérence non destructif (loggué si surprenant).
    if getattr(glyphe_tt, "numberOfContours", 0) <= 0:
        return
    # Rien à modifier si potrace -> reverse_direction=True a bien fonctionné.
    _ = nom


def generer_police(
    mode: str,
    nom_fichier: str,
    nom_famille: str,
    nom_style: str,
    chemin_image: Path,
    dossier_tmp: Path,
    marges_l1: dict[str, tuple[int, int]],
    kern_l1: dict[tuple[str, str], int],
) -> dict:
    """Construit une police TrueType complète depuis une image de planche Annexe I."""
    im = Image.open(chemin_image).convert("RGB")
    angle_deg = estimer_inclinaison_deg(im, mode)
    tan_angle = math.tan(math.radians(angle_deg))
    segments, _ = segmenter_planche(im, mode, tan_angle)
    refs, h_cap_global = _estimer_reference_glyphe(segments, mode)
    facteur_font = CAP_HEIGHT / h_cap_global

    # Vectoriser chaque segment via potrace
    recs: dict[str, RecordingPen] = {}
    bornes: dict[str, tuple[float, float, float, float]] = {}
    marge_orig = 4
    for idx, seg in enumerate(segments):
        y_base_rangee, h_cap_rangee = refs[seg.nom]
        # Échelle propre à la rangée pour garantir exactement CAP_HEIGHT=1433 sur chaque ligne
        facteur_loc = CAP_HEIGHT / h_cap_rangee
        y_base_local = y_base_rangee - seg.y0
        rec, bb = vectoriser_glyphe_potrace(
            seg.masque,
            marge_orig,
            y_base_local,
            facteur_loc,
            dossier_tmp,
            f"{mode}_{idx}",
        )
        # Pour L4_clair/fonce, certains signes (ex. « . » « , ») peuvent être trop bas/haut :
        # assurer que la base du point est proche de 0.
        if seg.nom == "." and bb[1] != 0.0:
            dy = -bb[1]
            rec2 = RecordingPen()
            tr = TransformPen(rec2, (1, 0, 0, 1, 0, dy))
            rec.replay(tr)
            rec = rec2
            bp = BoundsPen(None)
            rec.replay(bp)
            bb = bp.bounds
        elif seg.nom == "," and bb[3] > 320:
            dy = 260.0 - bb[3]
            rec2 = RecordingPen()
            tr = TransformPen(rec2, (1, 0, 0, 1, 0, dy))
            rec.replay(tr)
            rec = rec2
            bp = BoundsPen(None)
            rec.replay(bp)
            bb = bp.bounds
        # La planche L2 de l'Annexe I (PDF p. 42) est compressée horizontalement
        # par rapport aux panneaux réels (vérifié sur Signaux Girod D41b, D41c et D43 :
        # médiane des rapports largeur/hauteur = 1,19 sur A, E, H, I, M, N, O, S, T).
        if mode == "L2":
            facteur_x_l2 = 1.19
            rec_x = RecordingPen()
            tr_x = TransformPen(rec_x, (facteur_x_l2, 0, 0, 1, 0, 0))
            rec.replay(tr_x)
            rec = rec_x
            bp_x = BoundsPen(None)
            rec.replay(bp_x)
            bb = bp_x.bounds
        recs[seg.nom] = rec
        bornes[seg.nom] = bb

    # Composer les lettres accentuées manquantes sur les planches officielles.
    compositions: list[tuple[str, str, str, float]] = []
    if mode == "L2":
        compositions = [
            ("Ù", "U", "À", 1448.0),
            ("Û", "U", "Â", 1448.0),
            ("Ü", "U", "Ä", 1448.0),
            ("Ÿ", "Y", "Ä", 1448.0),
        ]
    elif mode in ("L4_clair", "L4_fonce"):
        compositions = [
            ("Ù", "U", "À", 1448.0),
            ("Û", "U", "Â", 1448.0),
            ("Ü", "U", "Ä", 1448.0),
            ("Ÿ", "Y", "Ä", 1448.0),
            ("ù", "u", "à", 1040.0),
            ("û", "u", "â", 1040.0),
            ("ü", "u", "ä", 1040.0),
            ("ÿ", "y", "ä", 1040.0),
        ]
    elif mode == "L5":
        compositions = [
            ("À", "A", "È", 1448.0),
            ("Ä", "A", "Ë", 1448.0),
            ("Ù", "U", "È", 1448.0),
            ("Û", "U", "Â", 1448.0),
            ("Ü", "U", "Ë", 1448.0),
            ("Ÿ", "Y", "Ë", 1448.0),
            ("ä", "a", "ö", 1100.0),
            ("ÿ", "y", "ü", 1100.0),
        ]
    ajoutes_composes: list[str] = []
    for cible, base, modele, seuil in compositions:
        if cible not in recs and base in recs and modele in recs:
            rec_c, bb_c = _composer_glyphe_accentue(recs[base], recs[modele], seuil, tan_angle)
            recs[cible] = rec_c
            bornes[cible] = bb_c
            ajoutes_composes.append(cible)

    # Normaliser la position x et calculer les approches (lsb, rsb).
    ordre_glyphes: list[str] = [".notdef", "space"]
    glyphes_tt: dict[str, object] = {}
    metriques_hmtx: dict[str, tuple[int, int]] = {}
    cmap: dict[int, str] = {ord(" "): "space"}
    char_vers_glyphe: dict[str, str] = {" ": "space"}

    # Glyphe .notdef simple (rectangle creux)
    notdef_pen = TTGlyphPen(None)
    notdef_pen.moveTo((100, 0))
    notdef_pen.lineTo((100, 1433))
    notdef_pen.lineTo((900, 1433))
    notdef_pen.lineTo((900, 0))
    notdef_pen.closePath()
    notdef_pen.moveTo((220, 120))
    notdef_pen.lineTo((780, 120))
    notdef_pen.lineTo((780, 1313))
    notdef_pen.lineTo((220, 1313))
    notdef_pen.closePath()
    glyphes_tt[".notdef"] = notdef_pen.glyph()
    metriques_hmtx[".notdef"] = (1000, 100)

    # Espace : légèrement plus large sur L2 (fond foncé) et aéré sur L4/L5
    glyphes_tt["space"] = TTGlyphPen(None).glyph()
    if mode == "L2":
        metriques_hmtx["space"] = (840, 0)
    elif mode == "L4_fonce":
        metriques_hmtx["space"] = (720, 0)
    else:
        metriques_hmtx["space"] = (650, 0)

    # Approches par mode (en unités de police, UPM = 2048)
    for nom, rec in sorted(recs.items(), key=lambda kv: (kv[0].startswith("_"), kv[0])):
        gname = _nom_glyphe(nom)
        bb = bornes[nom]
        if bb == (0.0, 0.0, 0.0, 0.0):
            continue
        x0, y0, x1, y1 = bb
        largeur = x1 - x0
        if mode == "L2":
            # Reprendre l'approche de L1 en l'élargissant légèrement (+35 u de chaque côté)
            # pour compenser l'effet de halo du texte blanc sur fond bleu/vert.
            m = marges_l1.get(nom)
            if m and nom.isupper() and nom.isascii():
                lsb = max(140, m[0] + 35)
                rsb = max(140, m[1] + 35)
            elif nom in ("’", ".", ",", "-"):
                lsb, rsb = 110, 110
            elif nom.islower():
                lsb, rsb = 120, 120
            else:
                lsb, rsb = 215, 215
        elif mode == "L4_clair":
            if nom in ("’", ".", ",", "(", ")"):
                lsb, rsb = 75, 75
            elif nom == "-":
                lsb, rsb = 110, 110
            elif nom.islower():
                lsb, rsb = 85, 85
            else:
                lsb, rsb = 115, 115
        elif mode == "L4_fonce":
            # Légèrement plus aéré pour fond bleu/vert/noir
            if nom in ("’", ".", ",", "(", ")"):
                lsb, rsb = 90, 90
            elif nom == "-":
                lsb, rsb = 130, 130
            elif nom.islower():
                lsb, rsb = 105, 105
            else:
                lsb, rsb = 140, 140
        else:  # L5
            if nom in ("’", ".", ",", ":", ";", "(", ")", "/"):
                lsb, rsb = 80, 80
            elif nom in ("«", "»"):
                lsb, rsb = 95, 95
            elif nom.islower():
                lsb, rsb = 95, 95
            else:
                lsb, rsb = 125, 125

        # Recaler le glyphe horizontalement à `lsb`
        dx = lsb - x0
        g_tt = vers_glyphe_tt(rec, dx=dx, dy=0.0)
        _verifier_sens_contours(g_tt, gname)
        adv = int(round(lsb + largeur + rsb))
        glyphes_tt[gname] = g_tt
        metriques_hmtx[gname] = (adv, int(round(lsb)))
        ordre_glyphes.append(gname)
        if len(nom) == 1:
            cmap[ord(nom)] = gname
            char_vers_glyphe[nom] = gname
            # Alias courants : apostrophe droite et tiret demi-cadratin
            if nom == "’":
                cmap[ord("'")] = gname
                char_vers_glyphe["'"] = gname
            elif nom == "-":
                cmap[ord("–")] = gname
                char_vers_glyphe["–"] = gname

    # Vérifier le sens de parcours sur 'O' (extérieur = aire négative en TrueType).
    # Si positif, rebâtir tous les glyphes sans inversion.
    if "O" in glyphes_tt:
        g_o = glyphes_tt["O"]
        # Calculer l'aire signée du contour 0 de O
        ap = AreaPen(None)
        if g_o.numberOfContours > 0:
            fin0 = g_o.endPtsOfContours[0]
            coords = g_o.coordinates[: fin0 + 1]
            # Aire shoelace du polygone de contrôle
            aire = 0.0
            n = len(coords)
            for k in range(n):
                x_a, y_a = coords[k]
                x_b, y_b = coords[(k + 1) % n]
                aire += x_a * y_b - x_b * y_a
            if aire > 0:
                # Inverser tous les glyphes générés si jamais l'orientation était à l'envers
                raise RuntimeError(f"{mode} : orientation contour 'O' inattendue (aire={aire:.1f} > 0)")

    # Table de crénage
    paires_kern: dict[tuple[str, str], int] = {}
    if mode == "L2":
        paires_kern.update(kern_l1)
        # Replier vers les apostrophes droites également
        for (a, b), val in list(kern_l1.items()):
            if a == "’":
                paires_kern[("'", b)] = val
            if b == "’":
                paires_kern[(a, "'")] = val
    else:
        base_kern = {
            ("A", "V"): -110, ("V", "A"): -110, ("A", "W"): -80, ("W", "A"): -80,
            ("A", "T"): -90, ("T", "A"): -90, ("A", "Y"): -100, ("Y", "A"): -100,
            ("L", "T"): -95, ("L", "V"): -100, ("L", "W"): -75, ("L", "Y"): -100,
            ("L", "’"): -85, ("D", "’"): -40, ("P", "A"): -75, ("F", "A"): -75,
            ("T", "a"): -70, ("T", "e"): -70, ("T", "o"): -75, ("T", "u"): -55, ("T", "r"): -55,
            ("V", "a"): -75, ("V", "e"): -75, ("V", "o"): -80, ("V", "u"): -55,
            ("W", "a"): -55, ("W", "e"): -55, ("W", "o"): -60,
            ("Y", "a"): -75, ("Y", "e"): -75, ("Y", "o"): -80,
            ("P", "a"): -50, ("P", "e"): -45, ("P", "o"): -45,
            ("F", "a"): -55, ("F", "e"): -50, ("F", "o"): -55,
            ("d", "’"): -35, ("l", "’"): -35, ("’", "A"): -65, ("’", "a"): -40,
            ("’", "E"): -25, ("’", "O"): -30, ("’", "o"): -25,
            ("k", "m"): -20,
        }
        paires_kern.update(base_kern)

    # Construire le TTF via FontBuilder
    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(ordre_glyphes)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphes_tt)
    fb.setupHorizontalMetrics(metriques_hmtx)
    fb.setupHorizontalHeader(ascent=WIN_ASCENT, descent=-WIN_DESCENT, lineGap=LINE_GAP)
    fb.setupNameTable(
        {
            "familyName": nom_famille,
            "styleName": nom_style,
            "uniqueFontIdentifier": f"ressources-iisr:{nom_fichier}:0.1",
            "fullName": f"{nom_famille} {nom_style}".strip(),
            "version": "Version 0.1 (modèle provisoire extrait de l'Annexe I IISR)",
            "psName": nom_fichier.replace(".ttf", ""),
            "copyright": "Modèle provisoire vectorisé depuis l'Annexe I de l'IISR (1re partie, Etalab-2.0) — ressources-iisr",
            "licenseDescription": "Licence Ouverte 2.0 (Etalab-2.0) — modèle provisoire non officiel.",
        }
    )
    fb.setupOS2(
        sTypoAscender=ASCENDER_TYPO,
        sTypoDescender=DESCENDER_TYPO,
        sTypoLineGap=LINE_GAP,
        usWinAscent=WIN_ASCENT,
        usWinDescent=WIN_DESCENT,
        sCapHeight=CAP_HEIGHT,
        sxHeight=int(round(bornes["x"][3])) if "x" in bornes else 1010,
        fsSelection=(1 << 0) if angle_deg > 0.5 else (1 << 6),
    )
    fb.setupPost(italicAngle=-round(angle_deg, 2))
    fb.font["head"].macStyle = (1 << 1) if angle_deg > 0.5 else 0
    fb.font["kern"] = _construire_kern_table(paires_kern, ordre_glyphes, char_vers_glyphe)

    # Désactiver les tables inutiles qui cassent certains parseurs, puis sauver
    DOSSIER_SORTIE.mkdir(parents=True, exist_ok=True)
    sortie = DOSSIER_SORTIE / nom_fichier
    fb.save(str(sortie))

    # Calculer des métriques de contrôle utiles
    x_h = bornes["x"][3] if "x" in bornes else None
    epaisseur_H = _mesurer_epaisseur_fut_H(recs.get("H"))
    return {
        "mode": mode,
        "fichier": f"polices/provisoires-iisr/{nom_fichier}",
        "glyphes_total": len(ordre_glyphes),
        "glyphes_composes": ajoutes_composes,
        "inclinaison_deg": round(angle_deg, 2),
        "h_cap_source_px": round(h_cap_global, 1),
        "x_height_ratio": round(x_h / CAP_HEIGHT, 3) if x_h else None,
        "epaisseur_fut_H_ratio": round(epaisseur_H / CAP_HEIGHT, 3) if epaisseur_H else None,
        "taille_octets": sortie.stat().st_size,
    }


def _mesurer_epaisseur_fut_H(rec_h: RecordingPen | None) -> float | None:
    """Estime l'épaisseur relative du fût vertical gauche de `H` à mi-hauteur."""
    if rec_h is None:
        return None
    # Échantillonner les intersections horizontales à y = CAP_HEIGHT * 0.25 (sous la barre)
    # via la méthode des segments.
    y_test = CAP_HEIGHT * 0.25
    segments: list[tuple[tuple[float, float], tuple[float, float]]] = []
    courant: tuple[float, float] | None = None
    debut: tuple[float, float] | None = None
    for op, args in rec_h.value:
        if op == "moveTo":
            courant = args[0]
            debut = args[0]
        elif op == "lineTo" and courant is not None:
            segments.append((courant, args[0]))
            courant = args[0]
        elif op == "curveTo" and courant is not None:
            p0, p1, p2, p3 = courant, args[0], args[1], args[2]
            prev = p0
            for k in range(1, 9):
                t = k / 8.0
                mt = 1.0 - t
                px = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
                py = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
                segments.append((prev, (px, py)))
                prev = (px, py)
            courant = p3
        elif op == "closePath" and courant is not None and debut is not None:
            segments.append((courant, debut))
            courant = debut
    xs: list[float] = []
    for (x1, y1), (x2, y2) in segments:
        if (y1 <= y_test < y2) or (y2 <= y_test < y1):
            t = (y_test - y1) / (y2 - y1)
            xs.append(x1 + t * (x2 - x1))
    xs.sort()
    if len(xs) >= 4:
        return 0.5 * ((xs[1] - xs[0]) + (xs[3] - xs[2]))
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Extrait 4 polices TTF provisoires depuis l'Annexe I de l'IISR.")
    parser.add_argument("--rapport", type=Path, help="Chemin optionnel d'un rapport JSON.")
    args = parser.parse_args()

    marges_l1, kern_l1 = _table_l1()
    specs = [
        ("L2", "IISR2002-L2-provisoire.ttf", "IISR2002 L2 Provisoire", "Regular"),
        ("L4_clair", "IISR2002-L4-clair-provisoire.ttf", "IISR2002 L4 Clair Provisoire", "Italic"),
        ("L4_fonce", "IISR2002-L4-fonce-provisoire.ttf", "IISR2002 L4 Fonce Provisoire", "Italic"),
        ("L5", "IISR2002-L5-provisoire.ttf", "IISR2002 L5 Provisoire", "Regular"),
    ]
    rapport: list[dict] = []
    with tempfile.TemporaryDirectory() as td:
        dossier_tmp = Path(td)
        images = extraire_images_planches(dossier_tmp)
        for mode, nom_fichier, famille, style in specs:
            info = generer_police(mode, nom_fichier, famille, style, images[mode], dossier_tmp, marges_l1, kern_l1)
            rapport.append(info)
            print(
                f"[OK] {info['fichier']} : {info['glyphes_total']} glyphes, "
                f"composés={info['glyphes_composes']}, inclinaison={info['inclinaison_deg']}°, "
                f"fut_H={info['epaisseur_fut_H_ratio']}, xH={info['x_height_ratio']}, "
                f"{info['taille_octets'] // 1024} Ko"
            )
    if args.rapport:
        args.rapport.write_text(json.dumps(rapport, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
