# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Glyphes des polices provisoires L2 et L4, repris des SVG officiels du Cerema.

Trois origines :
    - `GLYPHES_CEREMA` : tracés lus dans les fichiers de `signaux/` ;
    - `GLYPHES_CONSTRUITS` : caractères absents (ou seulement en gras) dans ces
      fichiers, dessinés ici à partir de la planche de l'Annexe I de l'IISR et de
      parties de lettres Cerema ;
    - les lettres accentuées : lettre de base + accent (`ACCENTS_CEREMA`, cédille
      et tréma construits).

`glyphes("L2")` et `glyphes("L4")` rendent {nom: RecordingPen} en unités de police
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
        "R": ("direction/da/DA31F.svg", (("path35", 0), ("path36", 0),), 12714.0, 1342.0),
        "S": ("direction/da/DA31F.svg", (("path31", 0),), 9411.0, 1344.0),
        "T": ("direction/d/D31B_ex2.svg", (("path22", 28),), 14616.0, 1239.0),
        "U": ("direction/da/DA31F.svg", (("path26", 0),), 9411.0, 1344.0),
        "V": ("direction/d/D31B_ex2.svg", (("path22", 46),), 16565.0, 1239.0),
        "W": ("direction/d/D42B_ex2.svg", (("path25", 12),), 13217.0, 495.0),
        "X": ("indication/C5.svg", (("path16", 10),), 15955.0, 3795.0),
        "Y": ("direction/d/D31B_ex2.svg", (("path22", 38),), 14616.0, 1239.0),
        "Z": ("prescription/obligation/B29_ex1.svg", (("path16", 22),), 11163.0, 1599.0),
        "1": ("localisation/e/E41-42-43-44-45.svg", (("path39", 2),), 6416.0, 1593.5),
        "2": ("direction/d/D63D.svg", (("path24", 0),), 9395.0, 1068.0),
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
        "S": ("localisation/e/E33a_ex1.svg", (("path96", 62),), 10389.0, 813.0),
        "T": ("direction/d/D72.svg", (("path37", 0),), 8950.0, 1098.0),
        "U": ("localisation/e/E33b.svg", (("path16", 40),), 7103.0, 607.0),
        "V": ("temporaire/kd/KD79a.svg", (("path20", 8),), 14669.0, 942.0),
        "Œ": ("information/H32.svg", (("path20", 0), ("path20", 2),), 19165.0, 993.0),
        "0": ("localisation/e/e31a-ex6.svg", (("path15", 60), ("path15", 62),), 16563.0, 1201.5),
        "1": ("localisation/e/e31a-ex6.svg", (("path15", 68),), 16563.0, 1201.5),
        "2": ("temporaire/kd/KS1.svg", (("path16", 0),), 9020.5, 3202.5),
        "3": ("direction/da/DA41B.svg", (("path39", 0),), 15457.1, 833.0),
        "4": ("localisation/e/e31a-ex6.svg", (("path15", 64), ("path15", 66),), 16563.0, 1201.5),
        "5": ("direction/d/D47a.svg", (("path20", 8),), 15435.0, 1589.0),
        "6": ("direction/da/DA41A.svg", (("path66", 0), ("path68", 0),), 15455.1, 833.0),
        "7": ("direction/d/D43a_dc.svg", (("path19", 0),), 4070.0, 861.0),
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

def _cerema(police: str, car: str) -> list:
    return _orienter(_lire(GLYPHES_CEREMA[police][car]))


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


def _petit_s(dx, dy, ex, ey):
    """« s » Cerema (fût proportionné à la petite taille) dans la boîte (ex, ey) en (dx, dy)."""
    s = _droit("s")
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
    return [arc] if police == "L4" else _deplacer([arc], ex=1035 / 1130)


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
    c = [_transformer(c, lambda p: (-p[0], 1041 - p[1])) for c in _droit("q")]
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


def _cedille(cx, echelle=1.0):
    """Cédille relevée sur le Ç de D31E.svg ; (cx, 0) = axe de la lettre."""
    points = ((-175, 60), (-282, -152), (48, -152), (121, 40))
    return _poly(*[(cx + x * echelle, y * echelle) for x, y in points])


GLYPHES_CONSTRUITS = {
    "L2": {
        "0": _l2_0, "J": _l2_j, "K": _l2_k_cap, ",": _l2_virgule,
        "Œ": _l2_oe, "€": lambda: _euro("L2"),
        "_sur": lambda: _barre_s("L2", False), "_sous": lambda: _barre_s("L2", True),
        # Bas de casse : tracés Cerema de la L4, redressés ; « k » et « t » d'après la planche.
        "h": lambda: _droit("h"), "n": lambda: _droit("n"), "m": lambda: _droit("m"),
        "k": _l2_k, "t": _l2_t,
        "i": lambda: _droit("i") + [_rect(0, 1058, 228, 1288)],
    },
    "L4": {
        "K": _l4_k_cap, "Q": _l4_q, "W": _l4_w_cap, "X": _l4_x, "Y": _l4_y_cap, "Z": _l4_z,
        "J": _l4_j_cap, "b": _l4_b, "f": _l4_f,
        "w": _l4_w, "i": _l4_i, "j": _l4_j, ".": _l4_point, ",": _l4_virgule,
        "’": _l4_apostrophe, "(": _l4_parenthese_ouvrante, ")": _l4_parenthese_fermante,
        "€": lambda: _euro("L4"), "œ": _l4_oe,
        "_sur": lambda: _barre_s("L4", False), "_sous": lambda: _barre_s("L4", True),
    },
}


# ---------------------------------------------------------------------------
# Lettres accentuées
# ---------------------------------------------------------------------------

def _droite(police, car):
    """Glyphe de base, redressé pour la L4, à son abscisse d'origine."""
    if car in GLYPHES_CONSTRUITS[police]:
        return _orienter(GLYPHES_CONSTRUITS[police][car]())
    return _droit(car) if police == "L4" else _cerema(police, car)


def _accent(police, nom, bas_de_casse):
    """Accent redressé, centré en x = 0, posé à sa hauteur."""
    haut_lettre = HAUTEUR_X if bas_de_casse else CAPITALE
    if nom == "trema":
        if police == "L2":
            point, ecart, bas = [_disque(122, 122, 122)], 69, 1499  # points ronds (planche)
        else:
            point, ecart = _point_i(), 95 if bas_de_casse else 110
            bas = 1205 if bas_de_casse else 1593
        x0, _, x1, _ = _bornes(point)
        return (_deplacer(point, -x1 - ecart / 2, bas) + _deplacer(point, ecart / 2, bas))
    forme = _orienter(_lire(ACCENTS_CEREMA[police][nom]))
    if police == "L4":
        forme = _pencher(forme, -PENTE_L4)
    x0, y0, x1, _ = _bornes(forme)
    jeu = 92 if bas_de_casse else 68
    return _deplacer(forme, -(x0 + x1) / 2, haut_lettre + jeu - y0)


def _accentuee(police, base, nom):
    bas_de_casse = base.islower()
    lettre = _droite(police, base)
    if base == "i":  # le point laisse la place à l'accent
        lettre = [c for c in lettre if _bornes([c])[1] < 500]
    x0, _, x1, _ = _bornes(lettre)
    cx = (x0 + x1) / 2
    if nom == "cedille":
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
    """Tous les glyphes de la police « L2 » ou « L4 », par caractère (ou `_sur`, `_sous`)."""
    pente = PENTE_L4 if police == "L4" else 0.0
    resultat = {}
    for car in GLYPHES_CEREMA[police]:
        resultat[car] = _cerema(police, car)
    for car, construire in GLYPHES_CONSTRUITS[police].items():
        resultat[car] = _pencher(_orienter(construire()), pente)
    accents = dict(ACCENTUEES)
    if police == "L4":
        accents.update(ACCENTUEES_BAS_DE_CASSE)
    for car, (base, nom) in accents.items():
        resultat[car] = _pencher(_orienter(_accentuee(police, base, nom)), pente)
    return {car: _enregistrer(c) for car, c in resultat.items()}
