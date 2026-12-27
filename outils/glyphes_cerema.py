# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Glyphes des polices provisoires L2, L4 et L5, repris des SVG officiels du Cerema.

Trois origines :
    - `GLYPHES_CEREMA` : tracés lus dans les fichiers de `signaux/` ;
    - `GLYPHES_CONSTRUITS` : caractères absents (ou seulement en gras) dans ces
      fichiers, dont tous les chiffres de la L5, dessinés ici à partir de la planche de l'Annexe I de l'IISR et de
      parties de lettres Cerema ;
    - les lettres accentuées : lettre de base + accent (`ACCENTS_CEREMA`, cédille
      et tréma construits).

`glyphes("L2")`, `glyphes("L4")` et `glyphes("L5")` rendent {nom: RecordingPen} en unités de police
(capitale = 1433, ligne de base y = 0, axe Y vers le haut, contours extérieurs
antihoraires, contreformes horaires, aucun contour superposé).

La L4 est la même sur fond clair et sur fond foncé. Son inclinaison
(`INCLINAISON_L4`) est celle mesurée sur les fûts des tracés Cerema.
"""

from __future__ import annotations

import math
from functools import lru_cache
from pathlib import Path
import xml.etree.ElementTree as ET

from fontTools.pens.recordingPen import RecordingPen
from fontTools.svgLib.path import parse_path

SIGNAUX = Path(__file__).resolve().parent.parent / "signaux"
CAPITALE = 1433
INCLINAISON_L4 = 10.5
PENTE_L4 = math.tan(math.radians(INCLINAISON_L4))
# Hauteur d'x nominale (pose des accents) et épaisseur de fût des bas de casse.
HAUTEUR_X = 1030
FUT_BAS_DE_CASSE = 227

# Une entrée : (fichier sous signaux/, ((id du <path>, rang du sous-tracé), …),
# ordonnée de la ligne de base, hauteur de capitale), les deux dernières en unités
# du fichier, mesurées sur les lettres de la même ligne de texte. Le premier
# sous-tracé donne l'abscisse d'origine.
GLYPHES_CEREMA = {
    "L2": {
        "A": ("direction/d/D31B_ex2.svg", (("path22", 56), ("path22", 58),), 16565.0, 1239.0),
        "B": ("direction/d/D61B.svg", (("path21", 0), ("path21", 2), ("path21", 4),), 11858.0, 1334.0),
        "C": ("direction/d/D31F.svg", (("path46", 0),), 17524.0, 1341.0),
        "D": ("direction/da/DA31F.svg", (("path46", 0), ("path47", 0),), 14728.0, 1344.0),
        "E": ("direction/d/D31B_ex2.svg", (("path22", 10),), 12673.0, 1242.0),
        "F": ("localisation/e/E41-42-43-44-45.svg", (("path68", 0),), 22633.0, 1605.0),
        "G": ("direction/da/DA31B.svg", (("path30", 0),), 12434.0, 1330.0),
        "H": ("direction/da/DA41D.svg", (("path21", 0),), 3809.0, 1335.0),
        "I": ("direction/d/D31B_ex2.svg", (("path22", 30),), 14616.0, 1239.0),
        "L": ("direction/d/D31B_ex2.svg", (("path22", 64),), 16565.0, 1239.0),
        "M": ("prescription/obligation/B29_ex1.svg", (("path16", 18),), 11163.0, 1599.0),
        "N": ("direction/d/D31B_ex2.svg", (("path22", 12),), 12673.0, 1242.0),
        "O": ("direction/da/DA31F.svg", (("path37", 0), ("path38", 0),), 12714.0, 1342.0),
        "P": ("intersections-priorite/AB4.svg", (("path17", 0), ("path17", 2),), 16036.0, 4029.5),
        "Q": ("direction/d/D31B_ex2.svg", (("path22", 18), ("path22", 20),), 14616.0, 1239.0),
        "S": ("direction/da/DA31F.svg", (("path31", 0),), 9411.0, 1344.0),
        "T": ("direction/d/D31B_ex2.svg", (("path22", 28),), 14616.0, 1239.0),
        "U": ("direction/da/DA31F.svg", (("path26", 0),), 9411.0, 1344.0),
        "V": ("direction/d/D31B_ex2.svg", (("path22", 46),), 16565.0, 1239.0),
        "W": ("direction/d/D42B_ex2.svg", (("path25", 12),), 13217.0, 495.0),
        "X": ("indication/C5.svg", (("path16", 10),), 15955.0, 3795.0),
        "Y": ("direction/d/D31B_ex2.svg", (("path22", 38),), 14616.0, 1239.0),
        "Z": ("prescription/obligation/B29_ex1.svg", (("path16", 22),), 11163.0, 1599.0),
        "1": ("localisation/e/E41-42-43-44-45.svg", (("path39", 2),), 6416.0, 1593.5),
        "3": ("direction/d/D61A.svg", (("path21", 28),), 11822.0, 800.0),
        "4": ("direction/d/D31E.svg", (("path27", 0), ("path29", 0),), 8775.0, 1068.0),
        "5": ("panonceaux/m10/M10A.svg", (("path18", 0),), 16087.5, 2478.0),
        "6": ("indication/C4a_60.svg", (("path16", 4), ("path16", 6),), 17106.1, 6202.2),
        "7": ("panonceaux/m10/M10A.svg", (("path17", 0),), 16087.5, 2478.0),
        "8": ("localisation/e/E41-42-43-44-45.svg", (("path45", 2), ("path45", 4), ("path45", 6),), 6416.0, 1593.5),
        "9": ("localisation/e/E41-42-43-44-45.svg", (("path45", 8), ("path45", 10),), 6416.0, 1593.5),
        "-": ("direction/d/D31D.svg", (("path23", 0),), 13151.0, 1340.0),
        ".": ("prescription/interdiction/B6a2.svg", (("path20", 0),), 11771.0, 1619.0),
        "’": ("prescription/fin-obligation/B49_ex1.svg", (("path16", 16),), 13178.0, 1247.0),
    },
    "L4": {
        "A": ("information/H32.svg", (("path20", 18), ("path20", 20),), 17845.0, 993.0),
        "B": ("direction/dv/Dv21b.svg", (("path17", 20), ("path17", 22), ("path17", 24),), 14157.0, 1981.0),
        "C": ("localisation/e/E33b.svg", (("path16", 52),), 7103.0, 607.0),
        "D": ("localisation/e/E33a_ex2.svg", (("path18", 88), ("path18", 90),), 12013.0, 808.0),
        "E": ("direction/d/D72.svg", (("path30", 0),), 8950.0, 1098.0),
        "F": ("direction/d/D46a.svg", (("path21", 4),), 12720.0, 1595.0),
        "G": ("localisation/e/E33a_ex2.svg", (("path18", 82),), 12013.0, 808.0),
        "H": ("information/H32.svg", (("path20", 6),), 17845.0, 993.0),
        "I": ("direction/dc/Dc43_ex2.svg", (("path64", 10),), 12836.0, 472.5),
        "L": ("direction/d/D46a.svg", (("path21", 0),), 12720.0, 1595.0),
        "M": ("direction/d/D72.svg", (("path33", 0),), 8950.0, 1098.0),
        "N": ("localisation/e/E33a_ex1.svg", (("path96", 28),), 9304.0, 814.0),
        "O": ("localisation/e/E33a_ex1.svg", (("path96", 56), ("path96", 58),), 10389.0, 813.0),
        "P": ("direction/dv/Dv21b.svg", (("path17", 0), ("path17", 2),), 14157.0, 1981.0),
        "R": ("direction/d/D51dr.svg", (("path61", 28), ("path61", 30),), 17560.5, 1562.0),
        "T": ("direction/d/D72.svg", (("path37", 0),), 8950.0, 1098.0),
        "U": ("localisation/e/E33b.svg", (("path16", 40),), 7103.0, 607.0),
        "Œ": ("information/H32.svg", (("path20", 0), ("path20", 2),), 19165.0, 993.0),
        "0": ("localisation/e/e31a-ex6.svg", (("path15", 60), ("path15", 62),), 16563.0, 1201.5),
        "1": ("localisation/e/e31a-ex6.svg", (("path15", 68),), 16563.0, 1201.5),
        "2": ("temporaire/kd/KS1.svg", (("path16", 0),), 9020.5, 3202.5),
        "3": ("direction/da/DA41B.svg", (("path39", 0),), 15457.1, 833.0),
        "4": ("localisation/e/e31a-ex6.svg", (("path15", 64), ("path15", 66),), 16563.0, 1201.5),
        "6": ("direction/da/DA41A.svg", (("path66", 0), ("path68", 0),), 15455.1, 833.0),
        "8": ("direction/d/D46b.svg", (("path21", 14), ("path21", 10), ("path21", 12),), 14917.0, 1282.0),
        "9": ("information/H32.svg", (("path20", 48), ("path20", 46),), 18605.1, 1008.0),
        "a": ("direction/dv/Dv21b.svg", (("path17", 4), ("path17", 6),), 14157.0, 1981.0),
        "c": ("direction/dv/Dv12.svg", (("path21", 18),), 13347.0, 1976.0),
        "d": ("direction/dv/Dv21b.svg", (("path17", 12), ("path17", 14),), 14157.0, 1981.0),
        "e": ("direction/dv/Dv12.svg", (("path21", 4), ("path21", 6),), 13347.0, 1976.0),
        "g": ("direction/d/D47b.svg", (("path20", 42), ("path20", 40),), 11910.9, 1631.4),
        "h": ("direction/d/D46b.svg", (("path19", 10),), 11763.0, 1284.0),
        "i": ("direction/da/DA32B.svg", (("path36", 0),), 11413.0, 1334.0),
        "k": ("indication/C62.svg", (("path16", 18),), 19967.0, 1585.0),
        "l": ("direction/dc/Dc43_ex2.svg", (("path64", 10),), 12836.0, 472.5),
        "m": ("localisation/e/e31a-ex6.svg", (("path15", 70),), 16563.0, 1201.5),
        "n": ("direction/dv/Dv21b.svg", (("path17", 32),), 14157.0, 2012.0),
        "o": ("direction/d/D51dr.svg", (("path61", 32), ("path61", 34),), 17560.5, 1562.0),
        "p": ("direction/d/D47c.svg", (("path16", 0), ("path16", 2),), 12737.1, 1543.3),
        "q": ("direction/dv/Dv12.svg", (("path21", 20), ("path21", 22),), 13347.0, 1976.0),
        "r": ("direction/dv/Dv12.svg", (("path21", 16),), 13347.0, 1976.0),
        "s": ("direction/d/D51dr.svg", (("path61", 36),), 17560.5, 1562.0),
        "t": ("direction/d/D46a.svg", (("path21", 12),), 12720.0, 1595.0),
        "u": ("direction/dv/Dv12.svg", (("path21", 14),), 13347.0, 1976.0),
        "v": ("temporaire/kd/KS1.svg", (("path18", 0),), 9020.5, 3202.5),
        "x": ("direction/da/DA32A.svg", (("path63", 0),), 10615.0, 1066.0),
        "y": ("direction/d/D46a.svg", (("path21", 8),), 12720.0, 1595.0),
        "z": ("direction/da/DA32B.svg", (("path31", 0),), 11413.0, 1334.0),
        "-": ("localisation/e/E33a_ex2.svg", (("path18", 72),), 12013.0, 808.0),
    },
    # « e », « o » et « s » : ces fichiers les posent sur la ligne ; leur débord inférieur
    # (23 à 27 unités) est celui des autres SVG (E36a, E36b, H22) et de la planche.
    "L5": {
        "A": ("localisation/e/E36b-exemple.svg", (("path17", 6), ("path17", 8),), 13963.0, 1008.0),
        "B": ("information/H21.svg", (("path27", 22), ("path27", 24), ("path27", 26),), 11443.0, 1001.0),
        "D": ("localisation/e/E36a-exemple.svg", (("path16", 24), ("path16", 22),), 14257.0, 1009.0),
        "F": ("localisation/e/E32.svg", (("path32", 96),), 5360.0, 866.0),
        "L": ("information/H11.svg", (("path18", 26),), 12563.0, 1598.0),
        "M": ("information/H11.svg", (("path17", 16),), 10233.0, 1595.0),
        "N": ("information/H12_ex.svg", (("path16", 0),), 19516.0, 1573.0),
        "P": ("localisation/e/E36a-exemple.svg", (("path16", 6), ("path16", 8),), 14257.0, 1009.0),
        "R": ("localisation/e/E32.svg", (("path74", 28), ("path74", 30),), 22832.0, 870.0),
        "S": ("localisation/e/E32.svg", (("path32", 74),), 3942.0, 874.0),
        "a": ("information/H13.svg", (("path158", 20), ("path158", 18),), 20917.0, 1865.0),
        "b": ("localisation/e/E32.svg", (("path39", 0), ("path39", 2),), 8268.0, 872.0),
        "c": ("information/H13.svg", (("path159", 20),), 18307.0, 1865.0),
        "d": ("information/H13.svg", (("path158", 8), ("path158", 6),), 20917.0, 1865.0),
        "e": ("information/H13.svg", (("path158", 32), ("path158", 30),), 20882.0, 1865.0),
        "g": ("localisation/e/E36b-exemple.svg", (("path17", 20), ("path17", 22),), 13963.0, 1008.0),
        "h": ("information/H13.svg", (("path159", 18),), 18307.0, 1865.0),
        "i": ("information/H13.svg", (("path158", 12), ("path158", 10),), 20917.0, 1865.0),
        "l": ("information/H24.svg", (("path21", 0),), 6279.0, 976.0),
        "m": ("localisation/e/E36a-exemple.svg", (("path16", 32),), 14257.0, 1009.0),
        "n": ("information/H11.svg", (("path17", 10),), 10233.0, 1595.0),
        "o": ("information/H11.svg", (("path18", 8), ("path18", 6),), 12540.5, 1598.0),
        "p": ("localisation/e/E36a-exemple.svg", (("path17", 10), ("path17", 12),), 12570.0, 1008.0),
        "q": ("localisation/e/E32.svg", (("path73", 26), ("path73", 24),), 20001.0, 872.0),
        "r": ("information/H11.svg", (("path18", 18),), 12563.0, 1598.0),
        "s": ("information/H13.svg", (("path158", 28),), 20883.0, 1865.0),
        "t": ("information/H13.svg", (("path158", 14),), 20917.0, 1865.0),
        "u": ("information/H13.svg", (("path159", 0),), 18307.0, 1865.0),
        "v": ("information/H11.svg", (("path18", 20),), 12563.0, 1598.0),
        "y": ("localisation/e/E36a-exemple.svg", (("path16", 12),), 14257.0, 1009.0),
        "z": ("localisation/e/E32.svg", (("path73", 8),), 20001.0, 872.0),
        "-": ("localisation/e/E32.svg", (("path74", 2),), 22832.0, 870.0),
        "’": ("localisation/e/E36b-exemple.svg", (("path17", 4),), 13963.0, 1008.0),
    },
}

# Accents et point du « i » (la forme seule est reprise ; la pose est calculée).
ACCENTS_CEREMA = {
    "L2": {
        "aigu": ("direction/d/D41B.svg", (("path24", 0),), 12818.0, 1330.0),
        "circonflexe": ("direction/da/DA41C.svg", (("path30", 12),), 7608.0, 669.0),
        "grave": ("indication/C51a.svg", (("path26", 0),), 14699.0, 1426.0),
    },
    "L4": {
        "aigu": ("direction/d/D44.svg", (("path110", 26),), 10580.0, 525.0),
        "circonflexe": ("information/H32.svg", (("path20", 12),), 17845.0, 993.0),
        "grave": ("information/H32.svg", (("path16", 18),), 21994.0, 994.0),
        "point": ("direction/d/D32A.svg", (("path23", 0),), 9467.0, 1069.0),
    },
    "L5": {
        "aigu": ("localisation/e/E36a-exemple.svg", (("path17", 4),), 12570.0, 1008.0),
        "circonflexe": ("information/H13.svg", (("path159", 12),), 18307.0, 1865.0),
        "grave": ("localisation/e/E32.svg", (("path68", 4),), 25786.0, 872.0),
    },
}


# ---------------------------------------------------------------------------
# Géométrie : un contour est une liste de segments ; un segment est un tuple de
# 2 points (droite) ou de 4 points (cubique).
# ---------------------------------------------------------------------------

def _sur_corde(c, a, b) -> bool:
    """Le point de contrôle `c` est-il (à 0,6 unité près) sur le segment [a, b] ?"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = ((c[0] - a[0]) * dx + (c[1] - a[1]) * dy) / (dx * dx + dy * dy or 1.0)
    t = max(0.0, min(1.0, t))
    return math.dist(c, (a[0] + t * dx, a[1] + t * dy)) < 0.6


def _contours(rec: RecordingPen, ech: float = 1.0) -> list[list[tuple]]:
    contours, courant, debut, point = [], [], None, None
    for op, args in rec.value + [("closePath", ())]:
        if op == "moveTo":
            debut = point = args[0]
        elif op == "lineTo":
            if math.dist(point, args[0]) > 1e-6:
                courant.append((point, args[0]))
            point = args[0]
        elif op == "curveTo":
            if len(args) != 3:
                raise ValueError("Courbe cubique attendue.")
            # Les SVG codent aussi les droites par des cubiques dégénérées.
            droite = all(
                _sur_corde(*[(x * ech, y * ech) for x, y in (c, point, args[2])]) for c in args[:2]
            )
            if not droite:
                courant.append((point, *args))
            elif math.dist(point, args[2]) > 1e-6:
                courant.append((point, args[2]))
            point = args[2]
        elif op in ("closePath", "endPath"):
            if courant:
                if math.dist(point, debut) > 1e-6:
                    courant.append((point, debut))
                contours.append(courant)
            courant, point = [], debut
        else:
            raise ValueError(f"Segment non géré : {op}")
    return contours


@lru_cache(maxsize=None)
def _sous_traces(fichier: str) -> dict[str, list]:
    """Sous-tracés de chaque <path> d'un SVG de signaux/, par identifiant."""
    resultat = {}
    for element in ET.parse(SIGNAUX / fichier).getroot().iter():
        if element.tag.endswith("}path") and element.get("id"):
            resultat[element.get("id")] = element.get("d")
    return resultat


@lru_cache(maxsize=None)
def _sous_traces_path(fichier: str, ident: str) -> list:
    rec = RecordingPen()
    parse_path(_sous_traces(fichier)[ident], rec)
    morceaux, courant = [], []
    for op, args in rec.value:
        if op == "moveTo" and courant:
            morceaux.append(courant)
            courant = []
        courant.append((op, args))
        if op in ("closePath", "endPath"):
            morceaux.append(courant)
            courant = []
    if courant:
        morceaux.append(courant)
    return morceaux


def _transformer(contour, f):
    return [tuple(f(p) for p in seg) for seg in contour]


def _deplacer(contours, dx=0.0, dy=0.0, ex=1.0, ey=1.0):
    return [_transformer(c, lambda p: (p[0] * ex + dx, p[1] * ey + dy)) for c in contours]


def _pencher(contours, pente):
    return [_transformer(c, lambda p: (p[0] + pente * p[1], p[1])) for c in contours]


def _elargir(contours, seuil, dx):
    """Décale tout ce qui est à droite de `seuil` : la chasse change, pas les fûts."""
    return [_transformer(c, lambda p: (p[0] + dx if p[0] > seuil else p[0], p[1])) for c in contours]


def _epurer(contour, seuil=7.0):
    """Supprime les segments minuscules (ils croisent leurs voisins après arrondi)."""
    resultat = [s for s in contour if max(math.dist(s[0], p) for p in s[1:]) >= seuil]
    return [(resultat[i - 1][-1], *s[1:]) for i, s in enumerate(resultat)]


def _lire(entree) -> list:
    fichier, morceaux, base, capitale = entree
    s = CAPITALE / capitale
    bruts = []
    for ident, rang in morceaux:
        rec = RecordingPen()
        rec.value = _sous_traces_path(fichier, ident)[rang]
        bruts.extend(_contours(rec, s))
    x0 = _bornes(bruts[:1])[0]
    return [
        _epurer(_transformer(c, lambda p: ((p[0] - x0) * s, (base - p[1]) * s))) for c in bruts
    ]


def _cubique(seg, t):
    if len(seg) == 2:
        return tuple(seg[0][k] + (seg[1][k] - seg[0][k]) * t for k in (0, 1))
    u = 1 - t
    return tuple(
        u**3 * seg[0][k] + 3 * u * u * t * seg[1][k] + 3 * u * t * t * seg[2][k] + t**3 * seg[3][k]
        for k in (0, 1)
    )


def _polygone(contour, pas=48):
    points = []
    for seg in contour:
        n = 1 if len(seg) == 2 else pas
        points.extend(_cubique(seg, i / n) for i in range(n))
    return points


def _aire(contour) -> float:
    p = _polygone(contour, 16)
    return 0.5 * sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(p, p[1:] + p[:1]))


def _dedans(point, polygone) -> bool:
    x, y = point
    n = False
    for (x1, y1), (x2, y2) in zip(polygone, polygone[1:] + polygone[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            n = not n
    return n


def _bornes(contours):
    points = [p for c in contours for p in _polygone(c)]
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def _inverser(contour):
    return [tuple(reversed(seg)) for seg in reversed(contour)]


def _orienter(contours):
    """Extérieurs antihoraires, contreformes horaires, selon l'emboîtement."""
    polys = [_polygone(c, 16) for c in contours]
    resultat = []
    for i, c in enumerate(contours):
        sondes = polys[i][:: max(1, len(polys[i]) // 7)]
        profondeur = sum(
            1 for j, p in enumerate(polys)
            if j != i and sum(_dedans(s, p) for s in sondes) > len(sondes) / 2
        )
        sens = 1 if profondeur % 2 == 0 else -1
        resultat.append(c if _aire(c) * sens > 0 else _inverser(c))
    return resultat


def _couper(seg, t):
    """Coupe un segment en `t` (de Casteljau)."""
    def m(a, b):
        return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    if len(seg) == 2:
        p = m(*seg)
        return (seg[0], p), (p, seg[1])
    a, b, c = m(seg[0], seg[1]), m(seg[1], seg[2]), m(seg[2], seg[3])
    d, e = m(a, b), m(b, c)
    p = m(d, e)
    return (seg[0], a, d, p), (p, e, c, seg[3])


def _booleen(a, b, difference=False):
    """Union (ou différence a − b) de deux contours simples aux bords non confondus."""
    a = a if _aire(a) > 0 else _inverser(a)
    b = b if _aire(b) > 0 else _inverser(b)
    coupes = [[[] for _ in a], [[] for _ in b]]

    def brises(contour):
        for i, seg in enumerate(contour):
            n = 1 if len(seg) == 2 else 96
            for k in range(n):
                yield i, k / n, (k + 1) / n, _cubique(seg, k / n), _cubique(seg, (k + 1) / n)

    morceaux_b = list(brises(b))
    for i, t0, t1, p, q in brises(a):
        for j, u0, u1, r, s in morceaux_b:
            d = (q[0] - p[0]) * (s[1] - r[1]) - (q[1] - p[1]) * (s[0] - r[0])
            if abs(d) < 1e-12:
                continue
            t = ((r[0] - p[0]) * (s[1] - r[1]) - (r[1] - p[1]) * (s[0] - r[0])) / d
            u = ((r[0] - p[0]) * (q[1] - p[1]) - (r[1] - p[1]) * (q[0] - p[0])) / d
            if 0 <= t < 1 and 0 <= u < 1:
                point = (p[0] + t * (q[0] - p[0]), p[1] + t * (q[1] - p[1]))
                coupes[0][i].append((t0 + t * (t1 - t0), point))
                coupes[1][j].append((u0 + u * (u1 - u0), point))

    def decouper(contour, liste):
        for seg, points in zip(contour, liste):
            fait = 0.0
            for t, point in sorted(points):
                if t - fait < 1e-6:
                    continue
                avant, seg = _couper(seg, (t - fait) / (1 - fait))
                fait = t
                yield (*avant[:-1], point)
                seg = (point, *seg[1:])
            yield seg

    pa, pb = _polygone(a), _polygone(b)
    aretes = [s for s in decouper(a, coupes[0]) if not _dedans(_cubique(s, 0.5), pb)]
    for s in decouper(b, coupes[1]):
        if _dedans(_cubique(s, 0.5), pa) == difference:
            aretes.append(tuple(reversed(s)) if difference else s)
    aretes = [s for s in aretes if len(s) == 4 or math.dist(s[0], s[1]) > 0.05]

    resultat = []
    while aretes:
        boucle = [aretes.pop(0)]
        while math.dist(boucle[-1][-1], boucle[0][0]) > 0.5:
            i = min(range(len(aretes)), key=lambda k: math.dist(aretes[k][0], boucle[-1][-1]))
            suivant = aretes.pop(i)
            if math.dist(suivant[0], boucle[-1][-1]) > 2.0:
                raise ValueError("Contour ouvert dans une opération booléenne.")
            boucle.append((boucle[-1][-1], *suivant[1:]))
        boucle[-1] = (*boucle[-1][:-1], boucle[0][0])
        if abs(_aire(boucle)) > 50:
            resultat.append(boucle)
    return resultat


def _unir(a, b):
    boucles = _booleen(a, b)
    return sorted(boucles, key=lambda c: -abs(_aire(c)))


def _retrancher(a, b):
    return sorted(_booleen(a, b, difference=True), key=lambda c: -abs(_aire(c)))


def _poly(*points):
    return [(p, q) for p, q in zip(points, points[1:] + points[:1])]


def _rect(x0, y0, x1, y1):
    return _poly((x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _disque(cx, cy, r):
    k = 0.5523 * r
    return _trace((cx + r, cy), ((cx + r, cy + k), (cx + k, cy + r), (cx, cy + r)),
                  ((cx - k, cy + r), (cx - r, cy + k), (cx - r, cy)),
                  ((cx - r, cy - k), (cx - k, cy - r), (cx, cy - r)),
                  ((cx + k, cy - r), (cx + r, cy - k), (cx + r, cy)))


def _trace(debut, *suite):
    """Contour décrit par des points (droites) et des triplets (cubiques)."""
    contour, p = [], debut
    for e in suite:
        if isinstance(e[0], tuple):
            contour.append((p, *e))
            p = e[2]
        else:
            contour.append((p, e))
            p = e
    if math.dist(p, debut) > 1e-6:
        contour.append((p, debut))
    return contour


# ---------------------------------------------------------------------------
# Lecture des tracés Cerema
# ---------------------------------------------------------------------------

def _aplanir(contours):
    """Met à l'horizontale les bords plats qui penchent un peu (jusqu'à 9 %) dans les SVG."""
    hauteurs = {}
    for contour in contours:
        for seg in contour:
            (x0, y0), (x1, y1) = seg[0], seg[-1]
            if len(seg) == 2 and abs(x1 - x0) > 90 and abs(y1 - y0) < 0.09 * abs(x1 - x0):
                y = (y0 + y1) / 2
                y = next((ref for ref in (0, CAPITALE) if abs(y - ref) < 16), y)
                hauteurs[seg[0]] = hauteurs[seg[-1]] = y

    def recaler(seg):
        d0, d1 = (hauteurs.get(p, p[1]) - p[1] for p in (seg[0], seg[-1]))
        ecarts = (d0, d1) if len(seg) == 2 else (d0, d0, d1, d1)
        return tuple((x, y + d) for (x, y), d in zip(seg, ecarts))
    return [[recaler(seg) for seg in contour] for contour in contours]


# Débord unique des lettres et chiffres ronds sous la ligne de base. Dans les SVG, il
# varie de +3 à -30 d'un caractère à l'autre, ce qui fait onduler le bas des mots.
DEBORD = 12
RONDS_ENTIERS = set("CGOScost€eJ0368")  # sans pied plat : étirables par le bas


def _caler_bas(car, contours):
    """Ramène le bas des ronds à -DEBORD ; les pieds plats restent sur la ligne."""
    _, bas, _, haut = _bornes(contours)
    if bas < -60 or car not in RONDS_ENTIERS | set("abdu59UQŒœæ"):
        return contours
    if car in RONDS_ENTIERS:
        ey = (haut + DEBORD) / (haut - bas)
        return _deplacer(contours, dy=haut * (1 - ey), ey=ey)
    for _ in range(6):  # l'extremum d'une courbe ne suit pas exactement ses points de contrôle
        bas = _bornes(contours)[1]
        if bas > -2 or abs(bas + DEBORD) < 0.5:
            break
        k = DEBORD / -bas
        contours = [_transformer(c, lambda p: (p[0], p[1] * k if p[1] < 0 else p[1])) for c in contours]
    return contours


# Hauteurs communes des chiffres de la L4, dont les tracés viennent de fichiers différents.
# Hauteurs communes : sommets plats sur la hauteur d'x, la hampe ou la capitale ; sommets ronds
# DEBORD_HAUT au-dessus. Les SVG viennent de fichiers différents et variaient de 5 à 7 %.
DEBORD_HAUT = 17
SOMMET_X = {"L2": 1020, "L4": 1020, "L5": 1050}
SOMMET_HAMPE = {"L2": CAPITALE, "L4": CAPITALE, "L5": 1574}
RONDS_HAUTS = set("CGOQSŒ023689€")
RONDS_X = set("aceosæœ")


def _sommets_x(contours):
    """Sommet des bords plats et sommet de toutes les parties proches de la hauteur d'x."""
    plats, tous = [], []
    for contour in contours:
        points = []
        for seg in contour:
            if len(seg) == 4:
                points += [_cubique(seg, i / 24) for i in range(24)]
            else:
                points.append(seg[0])
                (x0, y0), (x1, y1) = seg
                if abs(y1 - y0) < 1 and abs(x1 - x0) > 90 and 940 < y0 < 1120:
                    plats.append(y0)
        for i, (_, y) in enumerate(points):
            if 940 < y < 1120 and points[i - 1][1] <= y >= points[(i + 1) % len(points)][1]:
                tous.append(y)
    return max(plats, default=None), max(tous, default=None)


def _caler_haut(police, car, contours, pente=0.0):
    """Amène les sommets aux hauteurs communes, par étirement vertical depuis la ligne de base."""
    if len(car) > 1:
        return contours
    haut = _bornes(contours)[3]
    x_plat, hampe = SOMMET_X[police], SOMMET_HAMPE[police]
    plat, sommet = _sommets_x(contours)
    if car in RONDS_HAUTS:
        reperes = [(haut, CAPITALE + DEBORD_HAUT)]
    elif car in RONDS_X:
        reperes = [(haut, x_plat + DEBORD_HAUT)]
    elif car in "gmnpqr":
        reperes = [(plat, x_plat), (haut, x_plat + DEBORD_HAUT)]
    elif car in "uvwxyz":
        reperes = [(haut, x_plat)]
    elif car in "bdh":
        reperes = [(sommet, x_plat + DEBORD_HAUT), (haut, hampe)]
    elif car == "l":
        reperes = [(haut, hampe)]
    elif car in "fijkt" and plat is not None:
        reperes = [(plat, x_plat), (haut, {"k": hampe, "f": hampe + DEBORD_HAUT}.get(car, haut))]
    else:
        return contours
    reperes = [(0.0, 0.0), *reperes]

    def caler(p):
        x, y = p
        if y <= 0:
            return p
        for (a0, b0), (a1, b1) in zip(reperes, reperes[1:]):
            if y <= a1 or a1 == reperes[-1][0]:
                y1 = b0 + (y - a0) * (b1 - b0) / (a1 - a0)
                return x + pente * (y1 - y), y1
        return p
    return [_transformer(c, caler) for c in contours]


HAUTEURS_CHIFFRES_L4 = {
    "0": (-20, 1453), "1": (0, 1433), "2": (0, 1453), "3": (-20, 1453), "4": (0, 1433),
    "6": (-20, 1453), "8": (-20, 1453), "9": (-20, 1453),
}


def _cerema(police: str, car: str) -> list:
    contours = _orienter(_lire(GLYPHES_CEREMA[police][car]))
    contours = _aplanir(contours)
    if police == "L4" and car in HAUTEURS_CHIFFRES_L4:
        bas, haut = HAUTEURS_CHIFFRES_L4[car]
        _, y0, _, y1 = _bornes(contours)
        ey = (haut - bas) / (y1 - y0)
        contours = _deplacer(contours, dy=bas - y0 * ey, ey=ey)
    return _caler_bas(car, contours)


def _droit(car: str) -> list:
    """Tracé Cerema de la L4, redressé et calé en x = 0."""
    c = _pencher(_cerema("L4", car), -PENTE_L4)
    return _deplacer(c, dx=-_bornes(c)[0])


# ---------------------------------------------------------------------------
# GLYPHES_CONSTRUITS : dessin droit (la L4 est penchée ensuite), cotes relevées
# sur la planche de l'Annexe I. La planche est comprimée horizontalement : les
# chasses L4 sont celles de la planche × 1,2 (rapport mesuré sur les tracés
# Cerema), à épaisseur de fût inchangée.
# ---------------------------------------------------------------------------

def _l2_0():
    return _elargir(_cerema("L2", "O"), 466, -40)


def _l2_j():
    u = _elargir(_cerema("L2", "U"), 425, -50)
    haut_gauche = lambda p: (p[0], 510) if p[0] < 300 and p[1] > 1300 else p
    return [_transformer(c, haut_gauche) for c in u]


def _l2_k_cap():
    return [_poly((0, 0), (0, 1433), (228, 1433), (228, 985), (555, 1433), (840, 1433),
                  (485, 915), (860, 0), (610, 0), (335, 695), (228, 545), (228, 0))]


def _l2_k():
    return [_poly((0, 0), (0, 1433), (240, 1433), (240, 665), (540, 1005), (825, 1005),
                  (545, 610), (920, 0), (660, 0), (385, 440), (240, 280), (240, 0))]


def _l2_t():
    return [_trace(
        (128, 1190), (357, 1235), (357, 1000), (540, 1000), (540, 785), (357, 785), (357, 330),
        ((357, 235), (395, 205), (460, 205)), (565, 212), (625, 25),
        ((565, 3), (500, -10), (415, -10)), ((230, -10), (128, 110), (128, 320)),
        (128, 785), (0, 785), (0, 1000), (128, 1000),
    )]


def _l2_virgule():
    return [_poly((0, -244), (10, 227), (232, 227), (232, 140), (165, -244))]


def _barre_oblique(x0, x1, y0, y1, largeur):
    return _poly((x0, y0), (x0 + largeur, y0), (x1, y1), (x1 - largeur, y1))


def _petit_s(dx, dy, ex, ey, police="L4"):
    """« s » Cerema (fût proportionné à la petite taille) dans la boîte (ex, ey) en (dx, dy)."""
    s = _droit("s") if police == "L4" else _cerema(police, "s")
    x0, y0, x1, y1 = _bornes(s)
    return _deplacer(_deplacer(s, -x0, -y0), dx, dy, ex / (x1 - x0), ey / (y1 - y0))


def _barre_s(police, sous):
    if police == "L2":
        g = _petit_s(0, 700, 465, 716) + [_barre_oblique(0, 1135, -10, 1416, 150)]
        bas = (665, -12, 465, 705)
    else:
        g = _petit_s(0, 700, 500, 732) + [_barre_oblique(130, 1420, 50, 1482, 160)]
        bas = (1045, 45, 500, 735)
    return g + (_petit_s(*bas) if sous else [])


def _euro(police):
    # Arc propre à l'euro (ouverture plus étroite que celle du « C »), et deux barres.
    arc = _trace(
        (1130, 1375), ((1000, 1435), (880, 1450), (760, 1450)),
        ((420, 1450), (170, 1110), (170, 720)), ((170, 300), (420, -25), (760, -25)),
        ((880, -25), (990, -5), (1070, 45)), (1085, 300),
        ((975, 230), (875, 205), (780, 205)), ((550, 205), (410, 420), (410, 720)),
        ((410, 1010), (560, 1215), (765, 1215)), ((875, 1215), (960, 1185), (1025, 1125)),
        (1060, 1130),
    )
    for bas, haut, fin in ((780, 925, 1000), (490, 635, 945)):
        arc, = _unir(arc, _rect(0, bas, fin, haut))
    return _deplacer([arc], ex={"L2": 1035, "L4": 1130, "L5": 1070}[police] / 1130)


def _l2_oe():
    """O entier dont le flanc droit se confond avec le fût du E, comme sur la planche."""
    exterieur, interieur = _orienter(_cerema("L2", "O"))
    x0, _, x1, _ = _bornes([exterieur])
    s = 675  # abscisse du fût du E
    exterieur, interieur = _deplacer([exterieur, interieur], -x0 * (s + 228) / (x1 - x0), ex=(s + 228) / (x1 - x0))
    r = 1410
    e = _poly((s, 0), (r, 0), (r, 232), (s + 228, 232), (s + 228, 617), (s + 548, 617),
              (s + 548, 845), (s + 228, 845), (s + 228, 1202), (r - 30, 1202), (r - 30, 1433), (s, 1433))
    boucles = _unir(exterieur, e)
    return boucles[:1] + [interieur] + boucles[1:]


def _l4_k_cap():
    return [_poly((0, 0), (0, 1433), (243, 1433), (243, 940), (545, 1433), (830, 1433),
                  (455, 815), (870, 0), (595, 0), (300, 585), (243, 495), (243, 0))]


def _l4_w_cap():
    return [_poly((0, 1433), (250, 1433), (465, 345), (700, 1433), (975, 1433), (1200, 360),
                  (1420, 1433), (1670, 1433), (1365, 0), (1085, 0), (840, 1100), (600, 0), (310, 0))]


def _l4_x():
    return [_poly((0, 0), (430, 760), (85, 1433), (375, 1433), (575, 1000), (815, 1433),
                  (1104, 1433), (710, 760), (1104, 0), (830, 0), (560, 505), (285, 0))]


def _l4_y_cap():
    return [_poly((380, 0), (380, 500), (0, 1433), (262, 1433), (505, 830), (735, 1433),
                  (1000, 1433), (623, 500), (623, 0))]


def _l4_z():
    return [_poly((0, 0), (0, 240), (650, 1193), (25, 1193), (25, 1433), (945, 1433), (945, 1215),
                  (295, 240), (955, 240), (955, 0))]


def _l4_w():
    return [_poly((0, 1030), (220, 1030), (400, 290), (575, 1030), (830, 1030), (985, 290),
                  (1160, 1030), (1385, 1030), (1085, 0), (860, 0), (695, 700), (505, 0), (285, 0))]


def _l4_b():
    """Le « q » Cerema retourné d'un demi-tour (les seuls « b » réguliers sont des polygones)."""
    c = [_transformer(c, lambda p: (-p[0], 1031 - p[1])) for c in _droit("q")]
    c = [_transformer(k, lambda p: (p[0], CAPITALE if p[1] > 1400 else p[1])) for k in c]
    return _deplacer(c, dx=-_bornes(c)[0])


def _l4_f():
    # Seul « f » régulier : un polygone ; mêmes cotes, crosse en courbes.
    return [_trace(
        (140, 0), (366, 0), (363, 824), (521, 826), (521, 998), (365, 1002), (363, 1145),
        ((363, 1235), (425, 1276), (505, 1276)), (542, 1275), (540, 1450),
        ((505, 1453), (470, 1453), (436, 1453)), ((250, 1453), (135, 1325), (135, 1159)),
        (135, 1002), (0, 998), (0, 824), (132, 824),
    )]


def _l4_j_cap():
    # Seul « J » : un polygone ; mêmes cotes, crosse en courbes.
    return [_trace(
        (0, 440), ((0, 165), (165, -19), (425, -19)), ((665, -19), (800, 150), (800, 405)),
        (800, 1433), (554, 1433), (553, 440), ((553, 295), (495, 207), (398, 207)),
        ((300, 207), (237, 290), (237, 440)),
    )]


def _l4_q():
    exterieur, interieur = _droit("O")
    largeur = _bornes([exterieur])[2]
    pied = _rect(largeur * 0.6, 0, largeur + 95, 225)
    contour, = _unir(exterieur, pied)
    return [contour] + _retrancher(interieur, pied)


def _point_i():
    """Point du « i » Cerema, redressé, en (0, 0)."""
    p = _pencher(_orienter(_lire(ACCENTS_CEREMA["L4"]["point"])), -PENTE_L4)
    x0, y0 = _bornes(p)[:2]
    return _deplacer(p, -x0, -y0)


def _l4_i():
    fut = _droit("i")
    l = _bornes(fut)[2]
    point = _point_i()
    p0, _, p1, p3 = _bornes(point)
    return fut + _deplacer(point, (l - p1) / 2, 1433 - p3)


def _l4_j():
    g, d, a = 185, 185 + FUT_BAS_DE_CASSE, HAUTEUR_X
    corps = _trace(
        (g, a), (g, -150),
        ((g, -215), (g - 45, -235), (g - 110, -235)),
        (0, -235), (0, -440),
        ((45, -455), (100, -462), (170, -462)),
        ((335, -462), (d, -360), (d, -190)),
        (d, a),
    )
    point = _point_i()
    p3 = _bornes(point)[3]
    return [corps] + _deplacer(point, g - 2, 1433 - p3)


def _l4_point():
    return [_rect(0, 0, 240, 232)]


def _l4_virgule():
    return [_poly((0, 235), (205, 235), (210, 60), (190, -190), (75, -190), (10, 20))]


def _l4_apostrophe():
    return [_poly((0, 1090), (14, 1200), (54, 1350), (170, 1433), (280, 1433), (270, 1350), (135, 1095))]


def _l4_parenthese_ouvrante():
    return [_trace(
        (225, 1573),
        ((60, 1200), (0, 950), (0, 700)),
        ((0, 420), (80, 100), (180, -169)),
        (280, -169),
        ((235, 100), (157, 430), (157, 700)),
        ((157, 950), (210, 1200), (310, 1573)),
    )]


def _l4_parenthese_fermante():
    c = _l4_parenthese_ouvrante()[0]
    return [_inverser(_transformer(c, lambda p: (310 - p[0], p[1])))]


def _l4_oe():
    o_ext, o_int = _droit("o")
    e_ext, e_int = _droit("e")
    dx = _bornes([o_ext])[2] - FUT_BAS_DE_CASSE - 4
    e_ext, e_int = _deplacer([e_ext, e_int], dx)
    boucles = _unir(o_ext, e_ext)
    return boucles[:1] + [o_int, e_int] + boucles[1:]


# --- L5 : cotes de la planche, non comprimée ; fûts (235) et barres (≈ 207) des
# capitales Cerema, fûts (225) des bas de casse. Les ronds débordent de 20.

def _ovale(x0, y0, x1, y1, k=0.56):
    cx, cy, kx, ky = (x0 + x1) / 2, (y0 + y1) / 2, k * (x1 - x0) / 2, k * (y1 - y0) / 2
    return _trace((x1, cy), ((x1, cy + ky), (cx + kx, y1), (cx, y1)),
                  ((cx - kx, y1), (x0, cy + ky), (x0, cy)),
                  ((x0, cy - ky), (cx - kx, y0), (cx, y0)),
                  ((cx + kx, y0), (x1, cy - ky), (x1, cy)))


def _miroir(contours, largeur):
    return [_transformer(c, lambda p: (largeur - p[0], p[1])) for c in contours]


def _l5_c_cap():
    return [_trace(
        (1035, 1390), ((940, 1420), (840, 1433), (730, 1433)), ((290, 1433), (0, 1130), (0, 715)),
        ((0, 300), (290, 0), (740, 0)), ((850, 0), (955, 12), (1050, 42)), (1035, 265),
        ((950, 228), (860, 208), (750, 208)), ((430, 208), (245, 410), (245, 715)),
        ((245, 1020), (430, 1225), (750, 1225)), ((850, 1225), (940, 1210), (1022, 1178)),
    )]


def _l5_e_cap(x=0, droite=816):
    """« F » Cerema (mêmes barres) et barre basse du « L »."""
    f = x + 235
    return [_poly((x, 0), (droite, 0), (droite, 207), (f, 207), (f, 622), (droite, 622), (droite, 836),
                  (f, 836), (f, 1234), (droite, 1234), (droite, 1433), (x, 1433))]


def _l5_g_cap():
    return [_trace(
        (1192, 1390), ((1080, 1432), (960, 1453), (820, 1453)), ((340, 1453), (0, 1130), (0, 705)),
        ((0, 270), (340, -20), (850, -20)), ((990, -20), (1110, 0), (1223, 35)),
        (1223, 810), (725, 810), (725, 605), (990, 605), (990, 220),
        ((940, 205), (895, 198), (845, 198)), ((480, 198), (262, 405), (262, 705)),
        ((262, 1030), (490, 1243), (830, 1243)), ((960, 1243), (1075, 1222), (1172, 1185)),
    )]


def _l5_h_cap():
    return [_poly((0, 0), (235, 0), (235, 625), (924, 625), (924, 0), (1159, 0), (1159, 1433),
                  (924, 1433), (924, 836), (235, 836), (235, 1433), (0, 1433))]


def _l5_j_cap():
    return [_trace(
        (592, 1433), (592, 350), ((592, 110), (470, -10), (265, -10)), ((170, -10), (80, -6), (0, 6)),
        (0, 220), ((80, 206), (150, 200), (215, 200)), ((315, 200), (357, 255), (357, 370)), (357, 1433),
    )]


def _l5_k_cap():
    return [_poly((0, 0), (0, 1433), (235, 1433), (235, 850), (790, 1433), (1085, 1433),
                  (500, 752), (1123, 0), (845, 0), (235, 670), (235, 0))]


def _l5_o_cap():
    return [_ovale(0, -20, 1343, 1453), _ovale(262, 190, 1081, 1243)]


def _l5_q_cap():
    exterieur, interieur = _l5_o_cap()
    contour, = _unir(exterieur, _poly((680, 60), (1025, -405), (1285, -405), (975, 60)))
    return [contour, interieur]


def _l5_t_cap():
    return [_poly((469, 0), (704, 0), (704, 1229), (1173, 1229), (1173, 1433), (0, 1433),
                  (0, 1229), (469, 1229))]


def _l5_u_cap():
    return [_trace(
        (0, 1433), (0, 500), ((0, 165), (195, -20), (547, -20)), ((900, -20), (1095, 165), (1095, 500)),
        (1095, 1433), (860, 1433), (860, 505), ((860, 300), (755, 195), (547, 195)),
        ((340, 195), (235, 300), (235, 505)), (235, 1433),
    )]


def _l5_v_cap():
    return [_poly((0, 1433), (255, 1433), (690, 330), (1120, 1433), (1375, 1433), (790, 0), (585, 0))]


def _l5_w_cap():
    return [_poly((0, 1433), (250, 1433), (630, 360), (975, 1433), (1217, 1433), (1562, 360),
                  (1942, 1433), (2192, 1433), (1690, 0), (1455, 0), (1096, 1075), (737, 0), (502, 0))]


def _l5_x_cap():
    return [_poly((0, 0), (525, 730), (60, 1433), (345, 1433), (693, 925), (1070, 1433),
                  (1355, 1433), (853, 730), (1397, 0), (1115, 0), (693, 575), (275, 0))]


def _l5_y_cap():
    return [_poly((540, 0), (775, 0), (775, 595), (1317, 1433), (1055, 1433), (657, 820),
                  (265, 1433), (0, 1433), (540, 605))]


def _l5_z_cap():
    return [_poly((0, 0), (1104, 0), (1104, 207), (305, 207), (1094, 1215), (1094, 1433),
                  (0, 1433), (0, 1226), (755, 1226), (0, 215))]


def _l5_oe_cap():
    boucles = _unir(_ovale(0, -20, 1290, 1453), _l5_e_cap(1078, 1888)[0])
    return boucles[:1] + [_ovale(262, 190, 1068, 1243)] + boucles[1:]


def _l5_f():
    return [_trace(
        (240, 0), (465, 0), (465, 879), (755, 879), (755, 1050), (465, 1050), (465, 1190),
        ((465, 1325), (520, 1385), (640, 1385)), ((680, 1385), (715, 1381), (750, 1373)), (769, 1558),
        ((715, 1571), (655, 1577), (600, 1577)), ((375, 1577), (240, 1445), (240, 1220)),
        (240, 1050), (0, 1050), (0, 879), (240, 879),
    )]


def _l5_j():
    return [_trace(
        (218, 1047), (218, -165), ((218, -225), (190, -255), (130, -255)), ((80, -255), (40, -253), (0, -248)),
        (0, -428), ((55, -435), (115, -438), (170, -438)), ((350, -438), (441, -335), (441, -160)),
        (441, 1047),
    ), _rect(218, 1320, 441, 1551)]


def _l5_k():
    return [_poly((0, 0), (0, 1574), (225, 1574), (225, 660), (590, 1047), (872, 1047),
                  (470, 575), (922, 0), (645, 0), (225, 530), (225, 0))]


def _l5_w():
    return [_poly((0, 1047), (230, 1047), (500, 320), (758, 1047), (999, 1047), (1257, 320),
                  (1527, 1047), (1757, 1047), (1360, 0), (1150, 0), (878, 695), (607, 0), (397, 0))]


def _l5_x():
    return [_poly((0, 0), (365, 530), (40, 1047), (300, 1047), (520, 705), (740, 1047), (995, 1047),
                  (670, 535), (1044, 0), (785, 0), (518, 370), (250, 0))]


def _l5_oe():
    """« o » légèrement resserré et « e » Cerema, fût commun, chasse de la planche."""
    o_ext, o_int = _deplacer(_cerema("L5", "o"), ex=0.965)
    e_ext, e_int = _deplacer(_cerema("L5", "e"), 818)
    boucles = _unir(o_ext, e_ext)
    return boucles[:1] + [o_int, e_int] + boucles[1:]


def _l5_0():
    return [_ovale(0, -20, 1075, 1453), _ovale(245, 185, 830, 1248)]


def _l5_1():
    return [_poly((254, 0), (489, 0), (489, 1433), (258, 1433), (0, 1205), (125, 1040), (254, 1145))]


def _l5_2():
    return [_trace(
        (0, 0), (925, 0), (925, 207), (328, 207), (775, 670), ((865, 765), (910, 900), (910, 1060)),
        ((910, 1310), (740, 1453), (470, 1453)), ((310, 1453), (170, 1425), (40, 1380)), (70, 1160),
        ((200, 1217), (320, 1243), (435, 1243)), ((585, 1243), (662, 1175), (662, 1045)),
        ((662, 915), (615, 815), (510, 715)), (0, 225),
    )]


def _l5_3():
    return [_trace(
        (30, 1415), ((120, 1440), (220, 1453), (310, 1453)), ((650, 1453), (872, 1305), (872, 1075)),
        ((872, 905), (795, 785), (655, 730)), ((800, 685), (884, 560), (884, 405)),
        ((884, 135), (670, -20), (365, -20)), ((230, -20), (110, -5), (0, 35)), (18, 240),
        ((120, 200), (230, 180), (340, 180)), ((535, 180), (640, 265), (640, 400)),
        ((640, 545), (490, 622), (200, 625)), (200, 825), ((490, 830), (632, 905), (632, 1050)),
        ((632, 1172), (530, 1248), (370, 1248)), ((260, 1248), (160, 1235), (58, 1205)),
    )]


def _l5_4():
    return [
        _poly((660, 0), (895, 0), (895, 302), (1076, 302), (1076, 509), (895, 509), (895, 1433),
              (570, 1433), (0, 520), (0, 302), (660, 302)),
        _poly((262, 509), (660, 509), (660, 1160)),
    ]


def _l5_5():
    return [_trace(
        (18, 1433), (816, 1433), (816, 1226), (240, 1226), (240, 915), (400, 915),
        ((680, 915), (843, 745), (843, 470)), ((843, 155), (640, -20), (310, -20)),
        ((190, -20), (90, -8), (0, 25)), (0, 235), ((90, 202), (180, 185), (275, 185)),
        ((485, 185), (598, 285), (598, 455)), ((598, 620), (500, 705), (320, 705)), (18, 705),
    )]


def _l5_6():
    return [_trace(
        (920, 1415), ((820, 1443), (730, 1453), (640, 1453)), ((230, 1453), (0, 1130), (0, 620)),
        ((0, 215), (175, -20), (490, -20)), ((790, -20), (978, 175), (978, 455)),
        ((978, 740), (805, 920), (555, 920)), ((420, 920), (310, 880), (236, 800)),
        ((255, 1080), (400, 1250), (650, 1250)), ((735, 1250), (820, 1237), (905, 1208)),
    ), _ovale(238, 185, 735, 732)]


def _l5_7():
    return [_poly((170, 0), (418, 0), (917, 1240), (917, 1433), (0, 1433), (0, 1226), (650, 1226))]


def _l5_8():
    return [
        _trace(
            (506, 1453), ((235, 1453), (32, 1305), (32, 1085)), ((32, 930), (110, 815), (245, 755)),
            ((90, 690), (0, 565), (0, 395)), ((0, 130), (210, -20), (506, -20)),
            ((803, -20), (1013, 130), (1013, 395)), ((1013, 565), (923, 690), (768, 755)),
            ((903, 815), (981, 930), (981, 1085)), ((981, 1305), (778, 1453), (506, 1453)),
        ),
        _trace(
            (506, 1262), ((355, 1262), (262, 1185), (262, 1070)), ((262, 960), (360, 885), (506, 838)),
            ((653, 885), (751, 960), (751, 1070)), ((751, 1185), (658, 1262), (506, 1262)),
        ),
        _trace(
            (506, 655), ((350, 615), (245, 525), (245, 405)), ((245, 260), (350, 175), (506, 175)),
            ((663, 175), (768, 260), (768, 405)), ((768, 525), (663, 615), (506, 655)),
        ),
    ]


def _l5_9():
    return [_transformer(c, lambda p: (978 - p[0], 1433 - p[1])) for c in _l5_6()]


def _l5_virgule(dx=0):
    """Apostrophe Cerema descendue sous la ligne de base."""
    return _deplacer(_cerema("L5", "’"), dx, -1367)


def _l5_parenthese_ouvrante():
    return [_trace(
        (516, 1483), (335, 1483), ((110, 1160), (0, 870), (0, 592)), ((0, 314), (110, 24), (335, -299)),
        (516, -299), ((330, 24), (243, 314), (243, 592)), ((243, 870), (330, 1160), (516, 1483)),
    )]


def _l5_guillemet_ouvrant():
    return [_poly((x, 502), (x + 358, 45), (x + 524, 45), (x + 240, 502), (x + 524, 960), (x + 358, 960))
            for x in (0, 434)]


def _l5_barre_s(sous):
    g = _petit_s(0, 697, 465, 697, "L5") + [_barre_oblique(250, 871, 0, 1394, 158)]
    return g + (_petit_s(680, -5, 474, 690, "L5") if sous else [])


def _l2_2():
    """« 2 » de D63D.svg, courbes raccordées sans facette à la diagonale."""
    return [_trace(
        (5, 1006), (236, 1006), ((236, 1133), (327, 1219), (449, 1219)), ((573, 1219), (662, 1130), (662, 1008)),
        ((662, 950), (640, 905), (595, 858)), (0, 231), (0, 0), (902, 0), (902, 231), (314, 231), (775, 712),
        ((855, 795), (895, 890), (895, 1008)), ((895, 1253), (695, 1450), (449, 1450)),
        ((204, 1450), (5, 1253), (5, 1006)),
    )]


def _l2_r():
    """« R » de DA31F.svg, jambe raccordée sans facette."""
    return [
        _trace((0, 0), (230, 0), (230, 431), (402, 431), (616, 0), (875, 0), (628, 507),
               ((772, 598), (861, 758), (861, 930)), ((861, 1211), (637, 1433), (358, 1433)), (0, 1433)),
        _trace((230, 657), (230, 1203), (357, 1203), ((509, 1203), (632, 1081), (632, 929)),
               ((632, 780), (509, 657), (357, 657))),
    ]


def _l4_s_cap():
    """« S » de E33a_ex1.svg, flancs ramenés à l'épaisseur des autres capitales."""
    return [_trace(
        (0, 462), ((0, 160), (190, -21), (500, -21)), ((780, -21), (958, 130), (958, 365)),
        ((958, 510), (880, 610), (725, 705)), (430, 888), ((345, 940), (302, 1000), (302, 1070)),
        ((302, 1170), (385, 1232), (505, 1232)), ((645, 1232), (728, 1150), (728, 1005)), (958, 1005),
        ((958, 1290), (780, 1452), (505, 1452)), ((240, 1452), (76, 1290), (76, 1060)),
        ((76, 920), (150, 820), (300, 725)), (595, 540), ((690, 480), (730, 430), (730, 365)),
        ((730, 265), (640, 200), (495, 200)), ((330, 200), (230, 290), (230, 462)),
    )]


def _l4_v_cap():
    """« V » de KD79a.svg, branches ramenées à l'épaisseur de celles du « A »."""
    return [_poly((415, 0), (725, 0), (1155, 1433), (895, 1433), (572, 262), (252, 1433), (0, 1433))]


def _l4_5():
    """« 5 » de D47a.svg, barre horizontale et panse en courbes."""
    return [_trace(
        (41, 1433), (912, 1433), (908, 1209), (272, 1209), (258, 900), ((330, 952), (420, 980), (515, 980)),
        ((790, 980), (961, 790), (961, 490)), ((961, 180), (770, -20), (480, -20)),
        ((190, -20), (0, 150), (0, 410)), (250, 410), ((250, 275), (345, 197), (480, 197)),
        ((630, 197), (722, 310), (722, 490)), ((722, 665), (630, 775), (480, 775)),
        ((370, 775), (290, 725), (252, 632)), (16, 632),
    )]


def _l4_7():
    """« 7 » de D43a_dc.svg, angle supérieur droit régularisé."""
    return [_poly((222, 0), (500, 0), (891, 1240), (891, 1433), (0, 1433), (0, 1209), (650, 1209))]


def _ae_cap(sommet, pied, x, fut, bras, barre, e):
    """« Æ » (absent des SVG et des planches) : jambe du « A », fût et barres du « E ».

    `barre` : bas et haut de la traverse du A ; `e` : hauteurs des trois barres du E.
    """
    pente = sommet / CAPITALE
    y0, y1 = barre
    bas, m0, m1, haut = e
    f, d = x + fut, x + bras
    return [
        _poly((0, 0), (pied, 0), (pied + pente * y0, y0), (x, y0), (x, 0), (d, 0), (d, bas), (f, bas), (f, m0),
              (d - 40, m0), (d - 40, m1), (f, m1), (f, haut), (d, haut), (d, CAPITALE), (sommet, CAPITALE)),
        _poly((pied + pente * y1, y1), (x, y1), (x, (x - pied) / pente)),
    ]


def _ae(a, e, dx):
    """« æ » (absent des SVG et des planches) : « a » et « e » Cerema, fût commun."""
    a_ext, a_int = a
    e_ext, e_int = _deplacer(e, dx)
    boucles = _unir(a_ext, e_ext)
    return boucles[:1] + [a_int, e_int] + boucles[1:]


def _ordinal(texte):
    """Lettres d'ordinal de la L5 (« 1er », « 1ère », « 2ème »), réduites à 62 %.

    Calage du « 1ère » de H32.svg : une seule ligne de base, le haut de l'accent
    au niveau du haut des capitales.
    """
    x, contours = 0.0, []
    for car in texte:
        lettre = _accentuee("L5", "e", "grave") if car == "è" else _droite("L5", car)
        lettre = _deplacer(lettre, dy=470, ex=0.62, ey=0.62)
        x0, _, x1, _ = _bornes(lettre)
        contours += _deplacer(lettre, x - x0)
        x += x1 - x0 + 65
    return contours


def _cedille(cx, echelle=1.0):
    """Cédille relevée sur le Ç de D31E.svg ; (cx, 0) = axe de la lettre."""
    points = ((-175, 60), (-282, -152), (48, -152), (121, 40))
    return _poly(*[(cx + x * echelle, y * echelle) for x, y in points])


def _l5_cedille(cx, bas_de_casse):
    """Cédille de la L5 : parallélogramme détaché de la lettre (planche)."""
    if bas_de_casse:
        points = ((-50, -306), (125, -306), (225, -45), (60, -45))
    else:
        points = ((-130, -348), (125, -348), (250, -45), (45, -45))
    return _poly(*[(cx + x, y) for x, y in points])


GLYPHES_CONSTRUITS = {
    "L2": {
        "2": _l2_2, "R": _l2_r,
        "Æ": lambda: _ae_cap(470, 238, 640, 228, 735, (252, 480), (232, 617, 845, 1202)),
        "0": _l2_0, "J": _l2_j, "K": _l2_k_cap, ",": _l2_virgule,
        "Œ": _l2_oe, "€": lambda: _euro("L2"),
        "_sur": lambda: _barre_s("L2", False), "_sous": lambda: _barre_s("L2", True),
        # Bas de casse : tracés Cerema de la L4, redressés ; « k » et « t » d'après la planche.
        "h": lambda: _droit("h"), "n": lambda: _droit("n"), "m": lambda: _droit("m"),
        "k": _l2_k, "t": _l2_t,
        "i": lambda: _droit("i") + [_rect(0, 1058, 228, 1288)],
    },
    "L4": {
        "S": _l4_s_cap, "V": _l4_v_cap, "5": _l4_5, "7": _l4_7,
        "Æ": lambda: _ae_cap(470, 250, 640, 245, 750, (310, 538), (224, 638, 863, 1210)),
        "æ": lambda: _ae(_droit("a"), _droit("e"), 535),
        "K": _l4_k_cap, "Q": _l4_q, "W": _l4_w_cap, "X": _l4_x, "Y": _l4_y_cap, "Z": _l4_z,
        "J": _l4_j_cap, "b": _l4_b, "f": _l4_f,
        "w": _l4_w, "i": _l4_i, "j": _l4_j, ".": _l4_point, ",": _l4_virgule,
        "’": _l4_apostrophe, "(": _l4_parenthese_ouvrante, ")": _l4_parenthese_fermante,
        "€": lambda: _euro("L4"), "œ": _l4_oe,
        "_sur": lambda: _barre_s("L4", False), "_sous": lambda: _barre_s("L4", True),
    },
    "L5": {
        "C": _l5_c_cap, "E": _l5_e_cap, "G": _l5_g_cap, "H": _l5_h_cap, "I": lambda: [_rect(0, 0, 235, 1433)],
        "J": _l5_j_cap, "K": _l5_k_cap, "O": _l5_o_cap, "Q": _l5_q_cap, "T": _l5_t_cap, "U": _l5_u_cap,
        "V": _l5_v_cap, "W": _l5_w_cap, "X": _l5_x_cap, "Y": _l5_y_cap, "Z": _l5_z_cap, "Œ": _l5_oe_cap,
        "Æ": lambda: _ae_cap(602, 257, 757, 235, 816, (355, 549), (207, 622, 836, 1234)),
        "æ": lambda: _ae(_cerema("L5", "a"), _cerema("L5", "e"), 702),
        **{f"{nom}.ordn": (lambda t=texte: _ordinal(t))
           for nom, texte in (("e", "e"), ("r", "r"), ("m", "m"), ("è", "è"), ("ere", "ère"), ("eme", "ème"))},
        "f": _l5_f, "j": _l5_j, "k": _l5_k, "w": _l5_w, "x": _l5_x, "œ": _l5_oe,
        "0": _l5_0, "1": _l5_1, "2": _l5_2, "3": _l5_3, "4": _l5_4,
        "5": _l5_5, "6": _l5_6, "7": _l5_7, "8": _l5_8, "9": _l5_9,
        ".": lambda: [_rect(0, 0, 225, 231)], ",": _l5_virgule,
        ":": lambda: [_rect(0, 0, 225, 231), _rect(0, 770, 225, 1001)],
        ";": lambda: _l5_virgule() + [_rect(132, 770, 357, 1001)],
        "(": _l5_parenthese_ouvrante, ")": lambda: _miroir(_l5_parenthese_ouvrante(), 516),
        "/": lambda: [_barre_oblique(0, 799, -269, 1513, 200)],
        "«": _l5_guillemet_ouvrant, "»": lambda: _miroir(_l5_guillemet_ouvrant(), 958),
        "€": lambda: _euro("L5"),
        "_sur": lambda: _l5_barre_s(False), "_sous": lambda: _l5_barre_s(True),
    },
}


# ---------------------------------------------------------------------------
# Lettres accentuées
# ---------------------------------------------------------------------------

def _droite(police, car):
    """Glyphe de base, redressé pour la L4, à son abscisse d'origine."""
    if car in GLYPHES_CONSTRUITS[police]:
        contours = _caler_bas(car, _orienter(GLYPHES_CONSTRUITS[police][car]()))
    else:
        contours = _droit(car) if police == "L4" else _cerema(police, car)
    return _caler_haut(police, car, contours)


def _accent(police, nom, bas_de_casse):
    """Accent redressé, centré en x = 0, posé à sa hauteur."""
    haut_lettre = HAUTEUR_X if bas_de_casse else CAPITALE
    if nom == "trema":
        if police == "L2":
            point, ecart, bas = [_disque(122, 122, 122)], 69, 1499  # points ronds (planche)
        else:
            point, ecart = _point_i(), 95 if bas_de_casse else 110
            bas = 1205 if bas_de_casse else 1593
        if police == "L5":  # carrés de la planche, à la hauteur du point du « i » Cerema
            hauteur, ecart, bas = (231, 80, 1320) if bas_de_casse else (210, 130, 1540)
            point = [_rect(0, 0, 225, hauteur)]
        x0, _, x1, _ = _bornes(point)
        return (_deplacer(point, -x1 - ecart / 2, bas) + _deplacer(point, ecart / 2, bas))
    forme = _orienter(_lire(ACCENTS_CEREMA[police][nom]))
    if police == "L4":
        forme = _pencher(forme, -PENTE_L4)
    x0, y0, x1, _ = _bornes(forme)
    jeu = 92 if bas_de_casse else 68
    if police == "L5":  # hauteur des SVG (« é », « ê ») ; capitales : planche
        haut_lettre, jeu = (1050, 130) if bas_de_casse else (CAPITALE, 65)
        if not bas_de_casse:  # accents aplatis sur les capitales (planche)
            forme = _deplacer(forme, ex=0.95, ey=0.72)
            x0, y0, x1, _ = _bornes(forme)
    return _deplacer(forme, -(x0 + x1) / 2, haut_lettre + jeu - y0)


def _accentuee(police, base, nom):
    bas_de_casse = base.islower()
    lettre = _droite(police, base)
    if base == "i":  # le point laisse la place à l'accent
        lettre = [c for c in lettre if _bornes([c])[1] < 500]
    x0, _, x1, _ = _bornes(lettre)
    cx = (x0 + x1) / 2
    if nom == "cedille" and police == "L5":
        resultat = lettre + [_l5_cedille(cx, bas_de_casse)]
    elif nom == "cedille":
        cedille = _cedille(cx, 0.85 if bas_de_casse else 1.0)
        contour, = _unir(lettre[0], cedille)
        resultat = [contour] + lettre[1:]
    else:
        resultat = lettre + _deplacer(_accent(police, nom, bas_de_casse), cx)
    return resultat


ACCENTUEES = {
    "À": ("A", "grave"), "Â": ("A", "circonflexe"), "Ä": ("A", "trema"), "Ç": ("C", "cedille"),
    "È": ("E", "grave"), "É": ("E", "aigu"), "Ê": ("E", "circonflexe"), "Ë": ("E", "trema"),
    "Î": ("I", "circonflexe"), "Ï": ("I", "trema"), "Ô": ("O", "circonflexe"),
    "Ö": ("O", "trema"), "Ù": ("U", "grave"), "Û": ("U", "circonflexe"), "Ü": ("U", "trema"),
    "Ÿ": ("Y", "trema"),
}
ACCENTUEES_BAS_DE_CASSE = {
    "à": ("a", "grave"), "â": ("a", "circonflexe"), "ä": ("a", "trema"), "ç": ("c", "cedille"),
    "è": ("e", "grave"), "é": ("e", "aigu"), "ê": ("e", "circonflexe"), "ë": ("e", "trema"),
    "î": ("i", "circonflexe"), "ï": ("i", "trema"), "ô": ("o", "circonflexe"),
    "ö": ("o", "trema"), "ù": ("u", "grave"), "û": ("u", "circonflexe"), "ü": ("u", "trema"),
    "ÿ": ("y", "trema"),
}


def _enregistrer(contours) -> RecordingPen:
    rec = RecordingPen()
    for contour in contours:
        rec.moveTo(contour[0][0])
        for i, seg in enumerate(contour):
            if len(seg) == 4:
                rec.curveTo(*seg[1:])
            elif i < len(contour) - 1:
                rec.lineTo(seg[1])
        rec.closePath()
    return rec


def glyphes(police: str) -> dict[str, RecordingPen]:
    """Tous les glyphes de la police « L2 », « L4 » ou « L5 », par caractère (ou `_sur`, `_sous`, `e.ordn`…)."""
    pente = PENTE_L4 if police == "L4" else 0.0
    resultat = {}
    for car in GLYPHES_CEREMA[police]:
        resultat[car] = _caler_haut(police, car, _cerema(police, car), pente)
    for car, construire in GLYPHES_CONSTRUITS[police].items():
        contours = _caler_bas(car, _orienter(construire()))
        resultat[car] = _pencher(_caler_haut(police, car, contours), pente)
    accents = dict(ACCENTUEES)
    if police != "L2":
        accents.update(ACCENTUEES_BAS_DE_CASSE)
    for car, (base, nom) in accents.items():
        resultat[car] = _pencher(_orienter(_accentuee(police, base, nom)), pente)
    return {car: _enregistrer(c) for car, c in resultat.items()}
