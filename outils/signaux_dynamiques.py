# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Signaux dynamiques (type X) des panneaux à messages variables, en décor lumineux inversé.

Règles : arrêté du 24/11/1967, art. 10-2, et IISR 9e partie, art. 145. Le fond est noir ; ce qui est noir sur un
panneau classique, ou blanc sur un panneau bleu, devient blanc-jaune ; le rouge reste rouge. Les dessins partent des
panneaux du Cerema, puis sont échantillonnés sur la matrice de 64 × 64 points des figures de l'IISR.
Unités : 20 par mm réel.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
import math
import re

from fontTools.pens.recordingPen import RecordingPen
from fontTools.svgLib.path import parse_path

from ideogrammes_complementaires import lire_traces, path_plein
from signaux_complementaires import Dessin, _contours, bornes, caler, cercle, transformer

NOIR = "#000000"
BLANC_JAUNE = "#fff4b8"
ROUGE = "#ff0000"
JAUNE_ORANGE = "#ffa400"
VERT = "#00a83c"

POINTS = 64  # points par côté du carré
FINESSE = 4  # échantillons par point et par axe
SEUIL = 0.42  # part éclairée à partir de laquelle un point s'allume
DIAMETRE = 0.84  # diamètre d'un point, en pas de la matrice

Couche = tuple[str, str]  # couleur, tracé ; les couches se recouvrent dans l'ordre
Point = tuple[float, float]
Boite = tuple[float, float, float, float]


def _segments(d: str) -> list[tuple[Point, Point]]:
    """Côtés des contours fermés d'un tracé, courbes découpées en cordes."""
    releve = RecordingPen()
    parse_path(d, releve)
    segments: list[tuple[Point, Point]] = []
    debut = courant = (0.0, 0.0)
    for nom, pts in releve.value:
        if nom == "moveTo":
            if courant != debut:
                segments.append((courant, debut))
            debut = courant = pts[0]
        elif nom == "lineTo":
            segments.append((courant, pts[0]))
            courant = pts[0]
        elif nom in ("curveTo", "qCurveTo"):
            p = [courant, *pts]
            if nom == "qCurveTo":
                assert len(p) == 3, "Suite de quadratiques non prévue."
                p = [p[0], *(tuple(a[i] + 2 / 3 * (p[1][i] - a[i]) for i in (0, 1)) for a in (p[0], p[2])), p[2]]
            for i in range(1, 13):
                t = i / 12
                u = 1 - t
                poids = (u**3, 3 * u * u * t, 3 * u * t * t, t**3)
                suivant = tuple(sum(w * q[k] for w, q in zip(poids, p)) for k in (0, 1))
                segments.append((courant, suivant))
                courant = suivant
        elif courant != debut:
            segments.append((courant, debut))
            courant = debut
    if courant != debut:
        segments.append((courant, debut))
    return segments


def _matrice(couches: list[Couche], larg: float, haut: float, colonnes: int, lignes: int) -> dict[str, list[Point]]:
    """Points allumés, par couleur, du dessin de `larg` × `haut` unités."""
    n = FINESSE
    pas = larg / (colonnes * n)
    image = [[NOIR] * (colonnes * n) for _ in range(lignes * n)]
    for couleur, d in couches:
        segments = _segments(d)
        for j, rangee in enumerate(image):
            y = (j + 0.5) * haut / (lignes * n)
            croisements = sorted(
                a[0] + (y - a[1]) * (b[0] - a[0]) / (b[1] - a[1]) for a, b in segments if (a[1] <= y) != (b[1] <= y)
            )
            for x0, x1 in zip(croisements[::2], croisements[1::2]):
                i0, i1 = max(0, round(x0 / pas)), min(colonnes * n, round(x1 / pas))
                rangee[i0:i1] = [couleur] * max(0, i1 - i0)
    allumes: dict[str, list[Point]] = {}
    for j in range(lignes):
        for i in range(colonnes):
            bloc = [c for rangee in image[j * n:(j + 1) * n] for c in rangee[i * n:(i + 1) * n] if c != NOIR]
            if len(bloc) >= SEUIL * n * n:
                couleur = max(sorted(set(bloc)), key=bloc.count)
                allumes.setdefault(couleur, []).append(((i + 0.5) * larg / colonnes, (j + 0.5) * haut / lignes))
    return allumes


def points_lumineux(couches: list[Couche], larg: float, haut: float, colonnes: int = POINTS, lignes: int = POINTS) -> list[str]:
    """Décor discontinu : fond noir et points allumés, un tracé par couleur (traits courts à bouts ronds)."""
    corps = [path_plein(NOIR, f"M 0,0 H {larg:g} V {haut:g} H 0 Z")]
    for couleur, points in _matrice(couches, larg, haut, colonnes, lignes).items():
        d = "".join(f"M{x:.0f},{y:.0f}h1" for x, y in points)
        corps.append(
            f'  <path fill="none" stroke="{couleur}" stroke-width="{DIAMETRE * larg / colonnes:.0f}" '
            f'stroke-linecap="round" d="{d}" />'
        )
    return corps


# --- Des panneaux classiques aux couches du décor inversé ---

_REMPLISSAGE = re.compile(r'fill="(#[0-9a-fA-F]{6})"')
_BLANCS = ("#fefefe", "#ffffff", "#c0c0c0", "#ffff00", "#ffec00")  # fonds clairs, jaunes compris (temporaire)
_NOIRS = ("#000000", "#1b1918")
_ROUGES = ("#ff0000", "#e30016")

FOND_CLAIR = {"#0000ff": NOIR, **dict.fromkeys(_BLANCS, NOIR), **dict.fromkeys(_NOIRS, BLANC_JAUNE), **dict.fromkeys(_ROUGES, ROUGE)}
FOND_FONCE = {
    "#0000ff": NOIR,
    "#faab44": JAUNE_ORANGE,
    **dict.fromkeys(_NOIRS, NOIR),
    **dict.fromkeys(_BLANCS, BLANC_JAUNE),
    **dict.fromkeys(_ROUGES, ROUGE),
}

COTE_DANGER = 20000.0  # triangle de 1 000 mm
COTE_DISQUE = 17000.0  # disque de 850 mm
COTE_CARRE = 14000.0  # carré de 700 mm
LARG_PANONCEAU = 14000.0  # 700 mm


def _couches(fichier: str, inversion: dict[str, str]) -> list[Couche]:
    """Surfaces d'un SVG du Cerema, couleurs changées ; les contours en trait fin sont laissés."""
    sortie = []
    for balise, d in lire_traces(fichier).values():
        trouve = _REMPLISSAGE.search(balise)
        if trouve:
            sortie.append((inversion[trouve[1].lower()], d))
    return sortie


def _cadrer(
    couches: list[Couche], boite: Boite, larg: float, haut: float, echelle: float = 1.0, bas: bool = False
) -> list[Couche]:
    """Place dans `larg` × `haut` unités, au centre ou en bas, le dessin dont `boite` est le cadre."""
    x0, y0, x1, y1 = boite
    k = echelle * min(larg / (x1 - x0), haut / (y1 - y0))
    dx, dy = (larg - k * (x1 - x0)) / 2 - k * x0, (haut - k * (y1 - y0)) / (1 if bas else 2) - k * y0
    return [(c, transformer(d, k, k, dx, dy)) for c, d in couches]


# Formes placées sur la grille : une unité par point, origine en haut à gauche.


def _polygone(couleur: str, *points: Point) -> Couche:
    return couleur, "M " + " L ".join(f"{x:g},{y:g}" for x, y in points) + " Z"


def _rect(couleur: str, x0: float, y0: float, x1: float, y1: float) -> Couche:
    return _polygone(couleur, (x0, y0), (x1, y0), (x1, y1), (x0, y1))


def _barre(couleur: str, a: Point, b: Point, epaisseur: float) -> Couche:
    """Segment épais, coupé verticalement à ses deux bouts."""
    e = epaisseur * math.hypot(b[0] - a[0], b[1] - a[1]) / abs(b[0] - a[0]) / 2
    return _polygone(couleur, (a[0], a[1] - e), (b[0], b[1] - e), (b[0], b[1] + e), (a[0], a[1] + e))


def _grille(couches: list[Couche], cote: float, points: int = POINTS) -> list[Couche]:
    k = cote / points
    return [(c, transformer(d, k, k, 0, 0)) for c, d in couches]


def _fini(couches: list[Couche], larg: float, haut: float, colonnes: int = POINTS, lignes: int = POINTS) -> Dessin:
    return points_lumineux(couches, larg, haut, colonnes, lignes), larg / 20.0, haut / 20.0


def _bande(exterieur: str, interieur: str) -> list[Couche]:
    """Bande rouge ramenée à trois points : le triangle intérieur est agrandi autour de son centre."""
    x0, _, x1, _ = bornes(exterieur)
    a, b, c, d = bornes(interieur)
    inscrit = (d - b) / 3
    k = 1 + (bornes(exterieur)[3] - d - 3 * (x1 - x0) / POINTS) / inscrit
    return [(ROUGE, exterieur), (NOIR, transformer(interieur, k, k, (1 - k) * (a + c) / 2, (1 - k) * (d - inscrit)))]


def danger(
    fichier: str | None, changements: dict[str, str] | None = None, motif: list[Couche] | None = None, dessus: list[Couche] | None = None
) -> Dessin:
    """Triangle à bande rouge de trois points, plus fine que sur le panneau classique, comme les figures.

    `motif` remplace celui du panneau ; `dessus` : formes de la grille ajoutées par-dessus.
    """
    couches = _couches(fichier or "danger/A14.svg", {**FOND_CLAIR, **(changements or {})})
    cadre = bornes(couches[1][1])
    corps = [*_bande(couches[1][1], couches[2][1]), *([] if motif else couches[3:])]
    corps = _cadrer(corps, cadre, COTE_DANGER, COTE_DANGER, bas=True)
    return _fini([*corps, *(motif or []), *_grille(dessus or [], COTE_DANGER)], COTE_DANGER, COTE_DANGER)


def _anneau(couleur: str, points: float) -> list[Couche]:
    r = COTE_DISQUE / 2
    return [(couleur, cercle(r, r, r)), (NOIR, cercle(r, r, r - points * COTE_DISQUE / POINTS))]


def disque(fichier: str) -> Dessin:
    """Interdiction : listel rouge de quatre points, motif du panneau classique."""
    couches = _couches(fichier, FOND_CLAIR)
    motif = _cadrer(couches[3:], bornes(couches[1][1]), COTE_DISQUE, COTE_DISQUE)
    return _fini([*_anneau(ROUGE, 4.0), *motif], COTE_DISQUE, COTE_DISQUE)


def b0_lumineux() -> Dessin:
    """Disque blanc-jaune non inversé et listel rouge de quatre points, séparés par un point éteint (annexe, p. 80)."""
    r = COTE_DISQUE / 2
    return _fini([*_anneau(ROUGE, 4.0), (BLANC_JAUNE, cercle(r, r, r * 27 / 32))], COTE_DISQUE, COTE_DISQUE)


def b1_lumineux() -> Dessin:
    """Disque rouge et barre blanc-jaune de 48 x 10 points, bordée de deux points éteints (annexe, p. 80)."""
    r = COTE_DISQUE / 2
    barre = _grille([_rect(NOIR, 6, 25, 58, 39), _rect(BLANC_JAUNE, 8, 27, 56, 37)], COTE_DISQUE)
    return _fini([(ROUGE, cercle(r, r, r)), *barre], COTE_DISQUE, COTE_DISQUE)


def xb11() -> Dessin:
    """Largeur limitée : les deux flèches sont poussées contre le listel, l'unité passe sous le nombre (figure)."""
    traces = lire_traces("prescription/interdiction/B11.svg")
    d = traces["path17"][1]
    cadre = bornes(traces["path15"][1])
    k, p = COTE_DISQUE / (cadre[2] - cadre[0]), COTE_DISQUE / POINTS
    gauche, droite = _contours(d, lambda b: b[2] < 6600), _contours(d, lambda b: b[0] > 14400)
    nombre = _contours(d, lambda b: b[0] > 5400 and b[2] < 11700)
    metre = _contours(d, lambda b: b[0] > 11700 and b[2] < 14800)
    couches = _anneau(ROUGE, 4.0)
    for trace, cote in ((gauche, 6.0), (droite, 58.0)):
        a, b, c, e = bornes(trace)
        dx = cote * p - k * a if cote < 32 else cote * p - k * c
        couches.append((BLANC_JAUNE, transformer(trace, k, k, dx, 32 * p - k * (b + e) / 2)))
    for trace, haut in ((nombre, 15.0), (metre, 37.0)):
        a, b, c, _ = bornes(trace)
        couches.append((BLANC_JAUNE, transformer(trace, k, k, 32 * p - k * (a + c) / 2, haut * p - k * b)))
    return _fini(couches, COTE_DISQUE, COTE_DISQUE)


def obligation(fichier: str) -> Dessin:
    """Obligation et sa fin : listel et motif blanc-jaune, barre rouge."""
    couches = _couches(fichier, FOND_FONCE)
    motif = _cadrer(couches[2:], bornes(couches[1][1]), COTE_DISQUE, COTE_DISQUE)
    return _fini([*_anneau(BLANC_JAUNE, 2.0), *motif], COTE_DISQUE, COTE_DISQUE)


def fin(fichier: str) -> Dessin:
    """Fin d'interdiction : listel, barre et motif blanc-jaune, dans la géométrie du panneau classique."""
    couches = _couches(fichier, FOND_CLAIR)
    return _fini(_cadrer(couches, bornes(couches[0][1]), COTE_DISQUE, COTE_DISQUE), COTE_DISQUE, COTE_DISQUE)


def voie_bus(barree: bool) -> Dessin:
    """XB27a et XB45 : disque plein blanc-jaune de 55 points, autobus et barre noirs."""
    traces = lire_traces("prescription/fin-obligation/B45a.svg")
    bus = lire_traces("prescription/obligation/B27a.svg")["path16"][1]
    _, haut, _, bas = bornes(bus)
    x0, _, x1, _ = cadre = bornes(traces["path15"][1])
    couches = [(BLANC_JAUNE, traces["path15"][1])]
    if barree:
        couches += [(NOIR, traces["path16"][1]), _rect(BLANC_JAUNE, x0 + 300, haut - 500, x1 - 300, bas + 500)]
    couches = _cadrer([*couches, (NOIR, bus)], cadre, COTE_DISQUE, COTE_DISQUE, 55 / POINTS)
    return _fini(couches, COTE_DISQUE, COTE_DISQUE)


def _listel(marge: int, epaisseur: int = 2, couleur: str = BLANC_JAUNE) -> list[Couche]:
    a, b = marge, marge + epaisseur
    return [_rect(couleur, a, a, POINTS - a, POINTS - a), _rect(NOIR, b, b, POINTS - b, POINTS - b)]


def carre(
    fichier: str, premier: int = 2, marge: int = 3, echelle: float = 0.8, inversion: dict[str, str] | None = None, socle: bool = False,
    listel: str = BLANC_JAUNE,
) -> Dessin:
    """Carré à listel de deux points placé à `marge` points du bord ; motif à partir de la surface de rang `premier`.

    `socle` : le motif blanc est percé dans le fond bleu, il faut donc un dessous clair.
    """
    couches = _couches(fichier, inversion or FOND_FONCE)
    x0, y0, x1, y1 = cadre = bornes(couches[1][1])
    motif = couches[premier:]
    if socle:
        motif = [_rect(BLANC_JAUNE, x0 + 100, y0 + 100, x1 - 100, y1 - 100), *couches[1:]]
    motif = _cadrer(motif, cadre, COTE_CARRE, COTE_CARRE, echelle)
    return _fini([*_grille(_listel(marge, couleur=listel), COTE_CARRE), *motif], COTE_CARRE, COTE_CARRE)


def xc64c2() -> Dessin:
    """Billet et pièces : le Cerema les trace en traits, refaits ici en surfaces."""
    traces = lire_traces("indication/C64c2.svg")
    cadre = bornes(traces["path15"][1])
    billet = ((6199, 12370), (10312, 8257), (12647, 10590), (8600, 14638))
    cx, cy = sum(p[0] for p in billet) / 4, sum(p[1] for p in billet) / 4
    motif = [_polygone(c, *((cx + (x - cx) * k, cy + (y - cy) * k) for x, y in billet)) for c, k in ((BLANC_JAUNE, 1.07), (NOIR, 0.93))]
    motif.append((BLANC_JAUNE, traces["path17"][1]))
    for n in ("path18", "path21"):
        a, b, c, d = bornes(traces[n][1])
        motif += [(couleur, cercle((a + c) / 2, (b + d) / 2, (c - a) / 2 + e)) for couleur, e in ((BLANC_JAUNE, 110), (NOIR, -110))]
        if n == "path18":
            motif.append((BLANC_JAUNE, traces["path20"][1]))
    motif = _cadrer(motif, cadre, COTE_CARRE, COTE_CARRE, 0.86)
    return _fini([*_grille(_listel(3), COTE_CARRE), *motif], COTE_CARRE, COTE_CARRE)


def _sur_grille(couches: list[Couche]) -> Dessin:
    return _fini(_grille(couches, COTE_CARRE), COTE_CARRE, COTE_CARRE)


# --- Diagrammes ---


def _montante(x: float, pointe: float, base: float, bas: float, tige: float, tete: float) -> list[Couche]:
    """Flèche verticale ; elle descend si `bas` est au-dessus de `pointe`."""
    return [
        _polygone(BLANC_JAUNE, (x - tete, base), (x, pointe), (x + tete, base)),
        _rect(BLANC_JAUNE, x - tige, min(base, bas), x + tige, max(base, bas)),
    ]


def xc24a() -> Dessin:
    """Voie de droite réservée aux autobus ; sans listel, comme la figure."""
    bus = lire_traces("prescription/obligation/B27a.svg")["path16"][1]
    couches = [f for x in (13.5, 31.5, 49.5) for f in _montante(x, 4, 10, 57, 1.5, 5.5)]
    return _sur_grille([*couches, _rect(NOIR, 38, 26, 61, 38), (BLANC_JAUNE, caler(bus, 38.5, 28, 60.5, 36))])


_CADRE = [_rect(BLANC_JAUNE, 0, 0, 64, 64), _rect(NOIR, 1, 1, 63, 63)]


def xkd8() -> Dessin:
    couches = list(_CADRE)
    for x, y, x2, y2 in ((14, 20, 42, 48), (25, 15, 53, 43)):
        couches += _montante(x, 3.5, 10, y, 1, 4)
        couches += [
            _polygone(BLANC_JAUNE, (x - 1, y), (x + 1, y - 0.8), (x2 + 1, y2 - 0.8), (x2 - 1, y2 + 0.8)),
            _rect(BLANC_JAUNE, x2 - 1, y2 - 0.8, x2 + 1, 60),
        ]
    couches += [
        _polygone(BLANC_JAUNE, (32, 3), (35, 3), (35, 10), (33.5, 12), (32, 10)),
        _polygone(BLANC_JAUNE, (32, 60), (35, 60), (35, 53), (33.5, 51), (32, 53)),
    ]
    return _sur_grille(couches)


def xkd9(interdite: bool) -> Dessin:
    """Deux voies descendantes sur trois, ou trois voies montantes dont celle de gauche interdite (B0)."""
    couches = list(_CADRE)
    for x in (14, 32, 50):
        couches += _montante(x, 4, 13, 60, 2, 6) if interdite or x == 50 else _montante(x, 60, 51, 15, 2, 6)
    if interdite:
        couches += [(NOIR, cercle(14, 34, 9)), (ROUGE, cercle(14, 34, 8)), (BLANC_JAUNE, cercle(14, 34, 6.5))]
    return _sur_grille(couches)


def xkd10a() -> Dessin:
    couches = [*_CADRE, *_montante(32, 4, 13, 60, 2, 6), *_montante(50, 4, 13, 60, 2, 6)]
    return _sur_grille([*couches, _rect(BLANC_JAUNE, 12, 40, 16, 60), _barre(BLANC_JAUNE, (12, 41.5), (31, 24.5), 2.8)])


def xkd10b() -> Dessin:
    couches = [*_CADRE, *_montante(50, 4, 13, 60, 2, 6), _rect(BLANC_JAUNE, 12, 41, 16, 60)]
    return _sur_grille([*couches, _rect(BLANC_JAUNE, 30, 33, 34, 60), _barre(BLANC_JAUNE, (12, 41.5), (49, 25), 3)])


def _bretelle(dx: float, dy: float) -> list[Couche]:
    """Sortie oblique vers la droite, terminée par une flèche ; part de la tige à (27, 51,5) avant décalage."""
    return [
        _barre(BLANC_JAUNE, (26 + dx, 52 + dy), (51 + dx, 39.5 + dy), 3),
        _polygone(BLANC_JAUNE, (46 + dx, 37 + dy), (56.5 + dx, 37 + dy), (52 + dx, 46 + dy)),
    ]


def _cercle_rouge(x: float, y: float) -> list[Couche]:
    return [(ROUGE, cercle(x, y, 16)), (NOIR, cercle(x, y, 14))]


def _triangle_rouge(x: float, y: float) -> list[Couche]:
    """Triangle vide d'un point d'épaisseur, de sommet (x, y)."""
    exterieur = ((x, y), (x + 16.5, y + 29), (x - 16.5, y + 29))
    interieur = ((x, y + 2.6), (x + 14.6, y + 28), (x - 14.6, y + 28))
    return [_polygone(ROUGE, *exterieur), _polygone(NOIR, *interieur)]


def x1x2(sur_axe: bool, triangle: bool, sorties: int) -> Dessin:
    """X1 (une sortie) et X2 (deux) : prescription ou danger, à compléter, sur l'axe ou dans la première bretelle."""
    decalages = (0.0,) if sorties == 1 else (-7.0, 7.5)
    if sur_axe:
        couches = _triangle_rouge(24.5, 1) if triangle else _cercle_rouge(24.5, 16)
        couches.append(_rect(BLANC_JAUNE, 22, 31.5 if triangle else 33.5, 27, 64))
        for dy in decalages:
            couches += _bretelle(0, dy)
        return _sur_grille(couches)
    couches = _montante(13.5, 0, 10, 64, 2.5, 7)
    haut = 0.0 if sorties == 1 else -10.5
    couches.append(_barre(BLANC_JAUNE, (15, 47 + haut), (28.5 if triangle else 30, (39.8 if triangle else 39) + haut), 3))
    couches += _triangle_rouge(46.5, 12.5 + haut) if triangle else _cercle_rouge(46.5, 30 + haut)
    if sorties == 2:
        couches += _bretelle(-11, 7)
    return _sur_grille(couches)


# --- Textes et panonceaux ---

# Caractères de 5 × 7 points des afficheurs, d'après les figures. Une ligne par rangée, du haut vers le bas.
_CARACTERES = {
    "0": "01110 10001 10001 10001 10001 10001 01110",
    "1": "00100 01100 00100 00100 00100 00100 01110",
    "2": "01110 10001 00001 00110 01000 10000 11111",
    "5": "11111 10000 11110 00001 00001 10001 01110",
    "6": "01110 10000 10000 11110 10001 10001 01110",
    "7": "11111 00001 00010 00100 01000 01000 01000",
    "8": "01110 10001 10001 01110 10001 10001 01110",
    "9": "01110 10001 10001 01111 00001 00001 01110",
    "A": "01110 10001 10001 11111 10001 10001 10001",
    "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01110 10001 10000 10000 10000 10001 01110",
    "E": "11111 10000 10000 11110 10000 10000 11111",
    "F": "11111 10000 10000 11110 10000 10000 10000",
    "H": "10001 10001 10001 11111 10001 10001 10001",
    "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001",
    "N": "10001 11001 10101 10011 10001 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110",
    "P": "11110 10001 10001 11110 10000 10000 10000",
    "R": "11110 10001 10001 11110 10100 10010 10001",
    "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110",
    "k": "10000 10000 10010 10100 11000 10100 10010",
    "m": "00000 00000 11010 10101 10101 10101 10101",
    "t": "01000 01000 11100 01000 01000 01001 00110",
    "=": "00000 00000 11111 00000 11111 00000 00000",
    "↑": "00100 01110 10101 00100 00100 00100 00100",
    " ": "00000 00000 00000 00000 00000 00000 00000",
}


def _semis(rangees: list[str], x: float, y: float, couleur: str = BLANC_JAUNE) -> list[Couche]:
    """Points allumés (« 1 ») d'un motif posé en (x, y) sur la grille."""
    d = "".join(
        f"M {x + i:g},{y + j:g} h 1 v 1 h -1 Z " for j, r in enumerate(rangees) for i, c in enumerate(r) if c == "1"
    )
    return [(couleur, d)]


def mot(texte: str, x: float, y: float) -> list[Couche]:
    """Texte en 5 × 7, un point entre les lettres ; `x` : première colonne."""
    lettres = [_CARACTERES[c].split() for c in texte]
    return _semis(["0".join(lettre[j] for lettre in lettres) for j in range(7)], x, y)


def _largeur(texte: str) -> int:
    return 6 * len(texte) - 1


def afficheur(*mots: tuple[str, int | None], colonnes: int = 53, lignes: int = 11, larg: float = COTE_DANGER) -> Dessin:
    """Ligne de texte ; chaque mot est donné avec sa première colonne, ou centré (`None`)."""
    couches = []
    for texte, x in mots:
        couches += mot(texte, (colonnes - _largeur(texte)) // 2 if x is None else x, (lignes - 7) // 2)
    return _fini(_grille(couches, larg, colonnes), larg, larg * lignes / colonnes, colonnes, lignes)


def xm3(motif: str, x: int, y: int) -> Dessin:
    """Flèche dessinée point par point sur 29 × 15 points."""
    couches = _grille(_semis(motif.split(), x, y), COTE_DANGER, 29)
    return _fini(couches, COTE_DANGER, COTE_DANGER * 15 / 29, 29, 15)


FLECHE_OBLIQUE = "0000000011 0000000110 0100001100 1100011000 1100110000 1101100000 1111100000 1111111100 1111111000"
FLECHE_BAS = (
    "000000111000000 000000111000000 110000111000011 011100111001110 001111111111100 "
    "000111111111000 000011111110000 000001111100000 000000111000000 000000010000000"
)


def panonceau(fichier: str, lignes: int = 29) -> Dessin:
    """Panonceau de catégorie : motif du Cerema agrandi à quatre points des bords."""
    couches = _couches(fichier, FOND_CLAIR)[1:]
    boites = [bornes(d) for _, d in couches]
    boite = (*(min(b[i] for b in boites) for i in (0, 1)), *(max(b[i] for b in boites) for i in (2, 3)))
    haut = LARG_PANONCEAU * lignes / POINTS
    marge = 8 * LARG_PANONCEAU / POINTS
    k = min((LARG_PANONCEAU - marge) / (boite[2] - boite[0]), (haut - marge) / (boite[3] - boite[1]))
    dx, dy = (LARG_PANONCEAU - k * (boite[0] + boite[2])) / 2, (haut - k * (boite[1] + boite[3])) / 2
    return _fini([(c, transformer(d, k, k, dx, dy)) for c, d in couches], LARG_PANONCEAU, haut, POINTS, lignes)


def xc50() -> Dessin:
    """Afficheur de trois lignes de dix-huit caractères, seule celle du milieu étant allumée."""
    colonnes, lignes, larg = 113, 35, 113 * 900.0  # pas de 45 mm, soit des lettres de 315 mm
    couches = _grille(mot("BOUCHON = 15 km", 12, 14), larg, colonnes)
    return _fini(couches, larg, larg * lignes / colonnes, colonnes, lignes)


# --- Motifs propres à la série ---


def xa24() -> Dessin:
    """Manche à air rouge à bandes blanc-jaune : l'intérieur du contour est rempli sous le rouge."""
    traces = lire_traces("danger/A24.svg")
    cadre = bornes(traces["path15"][1])
    couches = [
        *_bande(traces["path15"][1], traces["path17"][1]),
        (BLANC_JAUNE, traces["path20"][1]),
        (ROUGE, traces["path19"][1]),
    ]
    return _fini(_cadrer(couches, cadre, COTE_DANGER, COTE_DANGER, bas=True), COTE_DANGER, COTE_DANGER)


def xa25() -> Dessin:
    """Flocon à six branches, chacune portant deux barbes."""
    k, cx, cy = COTE_DANGER / POINTS, 32.0, 43.0
    traits = []
    for i in range(6):
        a = math.radians(60 * i + 90)
        u, v = (math.cos(a), -math.sin(a)), (math.sin(a), math.cos(a))

        def p(long: float, cote: float, u: Point = u, v: Point = v) -> Point:
            return cx + long * u[0] + cote * v[0], cy + long * u[1] + cote * v[1]

        traits.append(_polygone(BLANC_JAUNE, p(0, -0.6), p(10.5, -0.6), p(10.5, 0.6), p(0, 0.6)))
        traits += [_polygone(BLANC_JAUNE, p(5, 0), p(6.6, 0), p(9.6, s * 3.6), p(8.4, s * 4.4)) for s in (-1, 1)]
    return danger(None, motif=[(c, transformer(d, k, k, 0, 0)) for c, d in traits])


def xa26() -> Dessin:
    """Piéton du panonceau M4p, agrandi."""
    k = COTE_DANGER / POINTS
    pieton = [d for c, d in _couches("panonceaux/m4/M4p.svg", FOND_CLAIR)[1:] if c == BLANC_JAUNE]
    d = " ".join(transformer(x, 1, 1, 0, 0) for x in pieton)
    x0, y0, x1, y1 = bornes(d)
    e = 38 * k / (y1 - y0)
    return danger(None, motif=[(BLANC_JAUNE, transformer(x, e, e, 32 * k - e * (x0 + x1) / 2, 57 * k - e * y1)) for x in pieton])


_BROUILLARD = [
    _polygone(NOIR, (36, 39), (45, 39), (54, 55), (36, 55)),
    *(
        _rect(BLANC_JAUNE, x0, y, x1, y + 1)
        for y, x0, x1 in (
            (28, 31, 39), (31, 27, 41), (34, 26, 43), (37, 30, 44), (40, 36, 45),
            (43, 36, 47), (46, 36, 49), (49, 36, 50), (52, 36, 52), (55, 37, 54),
        )
    ),
]


ORIGINE = "arrêté DEVS1032606A du 6 décembre 2011"
ARRETE_2024 = "arrêté IOMS2401910A du 15 mars 2024"
ARRETE_2020 = "arrêté INTS2005815A du 6 mai 2020"

_CONVERTI = "Décor lumineux inversé obtenu à partir du tracé du Cerema, sur une matrice de 64 points de large."
_REDESSINE = "Motif redessiné sur une matrice de 64 × 64 points ; dimensions indicatives."
_TEXTE = "Caractères de 5 × 7 points ; dimensions indicatives."
_D, _I, _F, _K = "danger/", "prescription/interdiction/", "prescription/fin-interdiction/", "temporaire/ak/"

DYNAMIQUES: dict[str, tuple[str, Callable[[], Dessin], str, str]] = {
    code: ("dynamiques", dessin, arrete, note)
    for code, dessin, arrete, note in (
        *(
            (f"X{nom}", partial(danger, f"{_D}{nom}.svg"), ORIGINE, _CONVERTI)
            for nom in "A1a A1b A1c A1d A3 A3a A3b A4 A6 A7 A13a A13b A14 A15b A16 A18 A20".split()
        ),
        ("XA2", partial(danger, f"{_D}A2a.svg"), ORIGINE, _CONVERTI),
        ("XA17", partial(danger, f"{_D}A17.svg", {"#000000": NOIR, "#35b135": VERT, "#ffff00": JAUNE_ORANGE}), ORIGINE, _CONVERTI),
        ("XA24", xa24, ORIGINE, _CONVERTI),
        ("XA25", xa25, ORIGINE, _REDESSINE),
        ("XA26", xa26, ORIGINE, f"Piéton du M4p. {_CONVERTI}"),
        *((f"X{nom}", partial(danger, f"{_K}{nom}.svg"), ORIGINE, _CONVERTI) for nom in ("AK5", "AK22", "AK31")),
        ("XAK30", partial(danger, f"{_K}AK30.svg", dict.fromkeys(_ROUGES, NOIR)), ORIGINE, _CONVERTI),
        ("XAK32", partial(danger, f"{_K}AK32.svg", dessus=_BROUILLARD), ORIGINE, f"Traits de brouillard redessinés. {_CONVERTI}"),
        *(
            (f"X{nom.replace('-', '_')}", partial(disque, f"{_I}{nom}.svg"), ORIGINE, _CONVERTI)
            for nom in "B3 B3a B8 B9b B9f B9h B9i B12 B13 B14_50 B17-150m".split()
        ),
        ("B0_lumineux", b0_lumineux, ORIGINE, f"Fond non inversé, comme la figure. {_REDESSINE}"),
        ("B1_lumineux", b1_lumineux, ORIGINE, f"Fond non inversé, comme la figure. {_REDESSINE}"),
        ("XB11", xb11, ORIGINE, f"Unité placée sous le nombre, comme la figure. {_CONVERTI}"),
        ("XB26", partial(obligation, "prescription/obligation/B26.svg"), ORIGINE, _CONVERTI),
        ("XB27a", partial(voie_bus, False), ARRETE_2024, _CONVERTI),
        *((f"X{nom}", partial(fin, f"{_F}{nom}.svg"), ORIGINE, _CONVERTI) for nom in ("B31", "B33_70", "B34", "B34a")),
        ("XB44", partial(obligation, "prescription/fin-obligation/B44.svg"), ORIGINE, _CONVERTI),
        ("XB45", partial(voie_bus, True), ARRETE_2024, _CONVERTI),
        *((f"X{nom}", partial(carre, f"indication/{nom}.svg", marge=7), ORIGINE, _CONVERTI) for nom in ("C4a_70", "C4b_70")),
        ("XC24a", xc24a, ARRETE_2024, _REDESSINE),
        ("XC50", xc50, ORIGINE, f"Exemple de message. {_TEXTE}"),
        *((f"X{nom}", partial(carre, f"indication/{nom}.svg"), ORIGINE, _CONVERTI) for nom in ("C64a", "C64b")),
        ("XC64c1", partial(carre, "indication/C64c1.svg", echelle=0.84, socle=True), ORIGINE, _CONVERTI),
        ("XC64c2", xc64c2, ORIGINE, _CONVERTI),
        ("XC64d", partial(carre, "indication/C64d_ex2.svg", listel=JAUNE_ORANGE), ORIGINE, f"Listel jaune-orange, d'après l'arrêté. {_CONVERTI}"),
        *(
            (f"X{nom}", partial(carre, f"services/{nom}.svg", 3, 7, inversion=FOND_CLAIR), ORIGINE, _CONVERTI)
            for nom in ("CE15a", "CE22")
        ),
        ("XKD8", xkd8, ORIGINE, _REDESSINE),
        ("XKD9_ex1", partial(xkd9, False), ORIGINE, _REDESSINE),
        ("XKD9_ex2", partial(xkd9, True), ORIGINE, _REDESSINE),
        ("XKD10a", xkd10a, ORIGINE, _REDESSINE),
        ("XKD10b", xkd10b, ORIGINE, _REDESSINE),
        ("XM1", partial(afficheur, ("15", 15), ("km", 28)), ORIGINE, _TEXTE),
        ("XM2", partial(afficheur, ("↑", 3), ("15", 15), ("km", 28), ("↑", 45)), ORIGINE, _TEXTE),
        ("XM3a", partial(xm3, FLECHE_OBLIQUE, 10, 3), ORIGINE, "Flèche reprise point par point ; dimensions indicatives."),
        ("XM3d", partial(xm3, FLECHE_BAS, 7, 2), ORIGINE, "Flèche reprise point par point ; dimensions indicatives."),
        *(
            (f"XM4{x}", partial(panonceau, f"panonceaux/m4/M4{x}.svg", lignes), ORIGINE, f"{_CONVERTI} Dimensions indicatives.")
            for x, lignes in (("a", 29), ("b", 29), ("c", 29), ("d1", 29), ("g", 43), ("p", 49), ("r", 49), ("w", 29), ("x", 29))
        ),
        ("XM4f", partial(afficheur, ("15", 15), ("t", 28)), ORIGINE, _TEXTE),
        ("XM9z_RAPPEL", partial(afficheur, ("RAPPEL", None)), ORIGINE, _TEXTE),
        ("XM9z_FERMEE", partial(afficheur, ("FERMEE", None)), ORIGINE, f"Affiché avec le XA7. {_TEXTE}"),
        *(
            (f"X{sorties}{lettre}_ex{ex}", partial(x1x2, lettre == "a", ex == 2, sorties), ORIGINE, _REDESSINE)
            for sorties in (1, 2)
            for lettre in "ab"
            for ex in (1, 2)
        ),
    )
}
