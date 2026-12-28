# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Signaux créés par l'arrêté du 6 novembre 2026 (JO du 24/11/2026) : voies réservées et circulation inter-files.

C118, C119, C24a au losange, M4aa, SR54, SR55 et leurs versions dynamiques. Dessins dans les pixels des figures du
Journal officiel agrandies (`Figure`). Unités : 20 par mm réel.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import partial

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen

from direction_iisr.texte import charger_police
from direction_iisr.trace import chemin_rect_arrondi
from ideogrammes_complementaires import VOITURE_2_PLUS, lire_traces, path_plein
from signaux_complementaires import BLANC, NOIR, ROUGE, Dessin, _contours, _panonceau, bornes, cercle, transformer
from signaux_dynamiques import (
    BLANC_JAUNE,
    COTE_DANGER,
    ROUGE as ROUGE_LUMINEUX,
    _CADRE,
    Couche,
    _fini,
    _grille,
    _montante,
    _polygone,
    _rect,
    _segments,
    _semis,
    _sur_grille,
)
from signaux_securite import BLEU, Figure, Point, _rogner, _voiture_face

JAUNE = "#ffff00"
GRIS = "#757575"
VERT = "#35b135"
ARRETE = "arrêté INTS2627334A du 6 novembre 2026"


def _losange(cx: float, cy: float, larg: float, haut: float) -> list[Point]:
    """Sommets d'un losange donné par ses demi-diagonales."""
    return [(cx, cy - haut), (cx + larg, cy), (cx, cy + haut), (cx - larg, cy)]


# --- Panneaux C et panonceau M4aa ---


def _carre_bleu(motif: Callable[[Figure], list[str]], x0: float, y0: float, cote_px: float, barre: bool = False) -> Dessin:
    """Cadre du C4b (700 mm) ; le champ bleu commence en (x0, y0) sur la figure et mesure `cote_px`."""
    traces = lire_traces("indication/C4b_70.svg")
    xa, ya, xb, _ = bornes(traces["path13"][1])
    xc, yc, xd, _ = bornes(traces["path15"][1])
    f = Figure(0, 0, 1, 1, 0.05, 0.05)
    f.kx = f.ky = (xd - xc) / cote_px
    f.x0, f.y0 = x0 - (xc - xa) / f.kx, y0 - (yc - ya) / f.ky
    f.larg_mm = f.haut_mm = (xb - xa) / 20.0

    def trace(n: int, couleur: str) -> str:
        return path_plein(couleur, transformer(traces[f"path{n}"][1], 1, 1, -xa, -ya))

    return f.fini([trace(13, BLANC), trace(15, BLEU), *motif(f), *([trace(17, ROUGE)] if barre else [])])


def _motif_c118(f: Figure) -> list[str]:
    return [f.polygone(BLANC, *_losange(952.5, 303.5, 132, 231)), f.polygone(BLEU, *_losange(952.5, 303.5, 95.5, 166))]


def _motif_c24a(f: Figure) -> list[str]:
    corps = []
    for x, base, bas in ((165.5, 188, 259), (319, 158, 538), (473, 158, 538)):
        corps += [f.polygone(BLANC, (x - 40, base), (x, 87), (x + 40, base)), f.rectangle(BLANC, x - 17, base - 1, x + 17, bas)]
    return [
        *corps,
        f.rectangle(BLANC, 148.5, 403, 182.5, 538),
        f.polygone(BLANC, *_losange(165.5, 330, 31, 54)),
        f.polygone(BLEU, *_losange(165.5, 330, 23.5, 41)),
    ]


def m4aa() -> Dessin:
    """Voiture au trait dans un cercle vert ; le cercle occupe 0,9 de la hauteur du panonceau."""
    larg, haut = 700.0, 265.0
    k = 0.9 * haut * 20.0 / 284

    def p(x: float, y: float) -> str:
        return f"{larg * 10 + (x - 2098) * k:.0f},{haut * 10 + (y - 180) * k:.0f}"

    d = (
        f"M {p(2037, 214)} C {p(2030, 200)} {p(2028, 165)} {p(2039, 149)} C {p(2055, 124)} {p(2092, 122)} {p(2118, 131)} "
        f"C {p(2140, 140)} {p(2170, 164)} {p(2188, 176)} C {p(2202, 188)} {p(2196, 217)} {p(2166, 217)} L {p(2160, 217)} "
        f"M {p(2076, 217)} L {p(2133, 217)}"
    )
    corps = [f'  <path fill="none" stroke="{VERT}" stroke-width="{9 * k:.0f}" d="{d}" />']
    for cx, cy, r, trait in ((2098, 180, 133, 18), (2062, 217, 12, 7), (2147, 217, 12, 7)):
        x, y = (float(v) for v in p(cx, cy).split(","))
        corps.append(f'  <path fill="none" stroke="{VERT}" stroke-width="{trait * k:.0f}" d="{cercle(x, y, r * k)}" />')
    return [*_panonceau(larg, haut), *corps], larg, haut


# --- Panneaux SR ---


def _minuscules(f: Figure, texte: str, x0: float, x1: float, base: float) -> str:
    """Unité en L1 minuscule, que `vectoriser_ligne` mettrait en capitales à cause de la barre."""
    police = charger_police("L1")[0]
    glyphes, noms = police.getGlyphSet(), police.getBestCmap()

    serre = 0.2 * police["OS/2"].sCapHeight  # la barre est plus serrée sur la figure

    def tracer(k: float) -> str:
        stylo, x = SVGPathPen(None, ntos=lambda v: f"{v:.1f}"), 0.0
        for c in texte:
            if c == "/":
                x -= serre * k
            glyphes[noms[ord(c)]].draw(TransformPen(stylo, (k, 0, 0, -k, x, 0)))
            x += (glyphes[noms[ord(c)]].width - (serre if c == "/" else 0)) * k
        return stylo.getCommands()

    a, _, b, _ = bornes(tracer(1.0))
    k = (f.x(x1) - f.x(x0)) / (b - a)
    return f'  <path fill="{NOIR}" stroke="none" transform="translate({f.x(x0) - a * k:.1f},{f.y(base):.1f})" d="{tracer(k)}" />'


def _voiture(f: Figure, x0: float, x1: float, bas: float, limite: float) -> list[str]:
    """Voiture vue de l'arrière et ses deux feux, coupée à l'abscisse `limite`."""
    larg = x1 - x0
    if x1 <= limite:
        corps = [f.motif(NOIR, _voiture_face(), x0, x1, bas)]
    else:
        xa, _, xb, yb = bornes(_voiture_face())
        k = (f.x(x1) - f.x(x0)) / (xb - xa)
        d = transformer(_voiture_face(), k, k, f.x(x0) - k * xa, f.y(bas) - k * yb)
        contours: list[list[Point]] = []
        for a, b in _segments(d):
            if not contours or contours[-1][-1] != a:
                contours.append([a])
            contours[-1].append(b)
        rognes = [_rogner(c, 0, 0, f.x(limite), 1e9) for c in contours]
        corps = [path_plein(NOIR, " ".join("M " + " L ".join(f"{x:.0f},{y:.0f}" for x, y in c) + " Z" for c in rognes if c))]
    feux = [x0 + r * larg for r in (0.13, 0.86)]
    # Le disque noir bouche le phare évidé du motif de face.
    disques = ((NOIR, 0.075), ("#ed1c24", 0.058))
    return [*corps, *(f.disque(c, x, bas - 0.394 * larg, r * larg) for x in feux if x < limite for c, r in disques)]


def _motard(f: Figure, cx: float, haut: float, e: float) -> list[str]:
    """Motard vu de dos ; cotes relevées sur le plus grand, `e` : échelle."""

    def d(texte: str) -> str:
        sortie = []
        for mot in texte.split():
            if "," in mot:
                x, y = (float(v) for v in mot.split(","))
                mot = f"{f.x(cx + (x - 650) * e):.0f},{f.y(haut + (y - 820) * e):.0f}"
            sortie.append(mot)
        return " ".join(sortie)

    corps = (
        "M 541,902 Q 541,886 560,885 L 606,884 Q 628,893 650,893 Q 672,893 694,884 L 743,886 Q 762,890 762,905 Q 762,922 745,921 "
        "L 705,922 L 702,980 Q 725,1010 722,1035 Q 718,1070 695,1086 L 717,1091 L 715,1106 L 688,1106 Q 680,1090 678,1036 "
        "L 621,1036 Q 619,1090 611,1106 L 585,1104 L 583,1090 L 604,1086 Q 578,1055 575,1030 Q 577,1005 598,980 L 595,922 "
        "L 557,922 Q 541,918 541,902 Z"
    )
    pneu = "M 627,1062 Q 627,1041 650,1041 Q 672,1041 672,1062 L 672,1150 Q 670,1178 650,1178 Q 629,1178 627,1150 Z"
    return [
        path_plein(NOIR, d(corps)),
        f.disque(NOIR, cx, haut + 37 * e, 37 * e),
        path_plein(BLANC, d("M 610,985 L 620,974 L 680,974 L 688,985 L 678,1006 L 622,1006 Z")),
        f.disque("#ed1c24", cx, haut + 169 * e, 18 * e),
        path_plein(NOIR, d(pneu)),
    ]


def sr54() -> Dessin:
    """Circulation inter-files : panneau de 1 200 × 1 800 mm (taille moyenne) et son panonceau."""
    f = Figure(78, 37, 1144, 2000, 1200, 2100)
    corps = [f.rectangle(JAUNE, 78, 37, 1222, 1750, 30), f.rectangle(BLANC, 96, 62, 1202, 1300), f.rectangle(GRIS, 96, 1243, 1202, 1728, 22)]
    corps.append(f.rectangle(GRIS, 96, 1243, 1202, 1290))
    for ligne in (
        ((392, 62), (413, 62), (96, 508), (96, 452)), ((456, 72), (467, 78), (96, 838), (112, 708)),
        ((943, 80), (955, 78), (1202, 311), (1202, 328)), ((617, 150), (625, 150), (629, 224), (618, 224)),
        ((826, 150), (835, 150), (873, 224), (864, 224)), ((914, 304), (924, 304), (971, 390), (959, 390)),
        ((993, 453), (1011, 453), (1073, 569), (1050, 569)), ((1111, 675), (1138, 675), (1202, 793), (1202, 860)),
        ((612, 452), (634, 452), (634, 545), (612, 545)),
    ):  # fmt: skip
        corps.append(f.polygone(NOIR, *ligne))
    for x0, x1, bas in (
        (635, 717, 131), (838, 922, 147), (672, 790, 247), (913, 1031, 264), (413, 550, 310), (668, 823, 403), (996, 1152, 418),
        (364, 567, 568), (702, 900, 598), (1100, 1312, 622), (232, 522, 871), (745, 1032, 861), (120, 463, 1215), (845, 1182, 1200),
    ):  # fmt: skip
        corps += _voiture(f, x0, x1, bas, 1202)
    for cx, haut, e in ((618, 246, 0.34), (632, 533, 0.62), (650, 820, 1.0)):
        corps += _motard(f, cx, haut, e)

    b14 = lire_traces("prescription/interdiction/B14_50.svg")
    surfaces = [(balise, d) for balise, d in b14.values() if 'fill="none"' not in balise]
    xa, ya, xb, _ = bornes(surfaces[0][1])
    k = 314 * f.kx / (xb - xa)
    for (_, d), couleur in zip(surfaces, (BLANC, ROUGE, BLANC, NOIR, NOIR)):
        corps.append(path_plein(couleur, transformer(d, k, k, f.x(510) - k * xa, f.y(1273) - k * ya)))
    corps.append(f.rectangle(BLANC, 536, 1597, 795, 1706, 24))
    moto = " ".join(d for b, d in lire_traces("panonceaux/m4/M4c.svg").values() if "#1b1918" in b or "#000000" in b if 'fill="none"' not in b)
    corps += [f.motif(NOIR, moto, 605, 725, 1667), f.texte("EN INTER-FILES", 572, 764, 1697, NOIR, "L1", 0.05)]

    x, y, w, h = f.x(78), f.y(1753), f.x(1222) - f.x(78), f.y(2037) - f.y(1753)
    corps.append(f'  <path fill="{BLANC}" stroke="{NOIR}" stroke-width="35" d="{chemin_rect_arrondi(x + 18, y + 18, w - 36, h - 36, 1900)}" />')
    corps += [
        f.texte("VÉHICULES À L'ARRÊT", 208, 1040, 1870, NOIR, "L1", 0.13),
        f.rectangle(NOIR, 1075, 1826, 1089, 1840),
        f.rectangle(NOIR, 1075, 1856, 1089, 1870),
        f.texte("MOTO", 345, 568, 1978, NOIR, "L1", 0.13),
        f.texte("30", 605, 703, 1978, NOIR, "L1", 0.13),
        _minuscules(f, "km/h", 740, 950, 1978),
    ]
    return f.fini(corps)


def _voiture_2_plus(f: Figure, x0: float, x1: float, bas: float) -> list[str]:
    """Voiture en silhouette pleine, « 2+ » blanc sur presque toute sa largeur."""
    xa, ya, xb, yb = bornes(VOITURE_2_PLUS)
    contour = _contours(VOITURE_2_PLUS, lambda b: b[2] - b[0] > 0.9 * (xb - xa))
    assert contour, "Contour extérieur de la voiture introuvable."
    larg = x1 - x0
    haut = bas - larg * (yb - ya) / (xb - xa) * f.kx / f.ky
    return [
        f.motif(NOIR, contour, x0, x1, bas),
        f.rectangle(NOIR, x0 + 0.17 * larg, haut + 0.1 * larg, x1 - 0.17 * larg, haut + 0.6 * larg),
        f.texte("2", x0 + 0.2 * larg, x0 + 0.48 * larg, bas - 0.36 * larg, BLANC, "L1"),
        f.rectangle(BLANC, x0 + 0.54 * larg, bas - 0.57 * larg, x0 + 0.82 * larg, bas - 0.505 * larg),
        f.rectangle(BLANC, x0 + 0.647 * larg, bas - 0.68 * larg, x0 + 0.713 * larg, bas - 0.395 * larg),
    ]


def _bus() -> str:
    return lire_traces("prescription/interdiction/B9f.svg")["path17"][1]


def sr55ab(fond: str) -> Dessin:
    """Annonce d'une voie réservée, gamme normale ; `fond` : bleu pour un C118, noir pour un XC118."""
    f = Figure(47, 37, 610, 513, 1900, 1650)
    return f.fini([
        f.rectangle(JAUNE, 47, 37, 657, 550, 26), f.rectangle(BLANC, 60, 53, 644, 538, 14), f.rectangle(GRIS, 60, 53, 644, 150, 14),
        f.rectangle(GRIS, 60, 120, 644, 210), f.rectangle(GRIS, 230.5, 210, 232.5, 538),
        f.texte("Panneau allumé", 139, 566, 114), f.texte("Voie réservée", 215, 580, 185),
        f.rectangle(BLANC, 128, 157, 156, 163), f.rectangle(BLANC, 128, 170, 156, 176),
        *_voiture_2_plus(f, 105, 188, 300), f.motif(NOIR, _bus(), 87, 206, 365),
        f.texte("TAXIS", 94, 200, 423, NOIR, "L1", 0.13),
        f.rectangle(fond, 318, 259, 552, 482),
        f.polygone(BLANC, *_losange(435, 370, 56, 94)), f.polygone(fond, *_losange(435, 370, 43, 71)),
    ])  # fmt: skip


def sr55c() -> Dessin:
    f = Figure(1438, 47, 532, 711, 950, 1270)
    return f.fini([
        f.rectangle(JAUNE, 1438, 47, 1970, 758, 24), f.rectangle(BLANC, 1462, 78, 1942, 735), f.rectangle(GRIS, 1462, 78, 1942, 265),
        f.texte("Voie", 1640, 1765, 162), f.texte("réservée", 1568, 1833, 245),
        *_voiture_2_plus(f, 1633, 1763, 412), f.motif(NOIR, _bus(), 1569, 1822, 560),
        f.texte("TAXIS", 1615, 1788, 672, NOIR, "L1", 0.13),
    ])  # fmt: skip


# --- Versions dynamiques ---


def xc118(fin: bool) -> Dessin:
    couches: list[Couche] = [*_CADRE, _polygone(BLANC_JAUNE, *_losange(32, 32, 16, 27)), _polygone(NOIR, *_losange(32, 32, 10, 17))]
    if fin:
        couches.append(_polygone(ROUGE_LUMINEUX, (1, 57.5), (57.5, 1), (63, 1), (63, 6.5), (6.5, 63), (1, 63)))
    return _sur_grille(couches)


def xc24a_losange() -> Dessin:
    """Voie de gauche réservée à certaines catégories de véhicules."""
    couches = [*_CADRE, *(c for x, bas in ((13.5, 21), (31.5, 60), (49.5, 60)) for c in _montante(x, 5, 13, bas, 1.5, 5.5))]
    couches += [_rect(BLANC_JAUNE, 12, 43, 15, 60), _polygone(BLANC_JAUNE, *_losange(13.5, 32, 4.8, 8.5))]
    return _sur_grille([*couches, _polygone(NOIR, *_losange(13.5, 32, 2.4, 4.6))])


# Colonnes allumées de chaque rangée, relevées point par point (64 × 14 points).
_VOITURE_BRANCHEE = (
    (), range(28, 36), (27, 28, 35, 36), (26, 27, 36, 37), (25, 26, 37, 38), (18, 25, 26, 38, 39, 40), (19, 25, 26, 40, 41, 42),
    (16, 20, 25, 26, 42, 43), (17, 19, 20, 26, 27, 43, 44), (18, 19, 20, 26, 27, 43, 44), (21, 26, 29, 38, 42, 43),
    (22, 23, 24, 25, 28, 29, 30, 32, 33, 34, 35, 37, 38, 39, 41, 42), (29, 38), (),
)  # fmt: skip


def xm4aa() -> Dessin:
    rangees = ["".join("1" if i in r else "0" for i in range(64)) for r in _VOITURE_BRANCHEE]
    return _fini(_grille(_semis(rangees, 0, 0), COTE_DANGER, 64), COTE_DANGER, COTE_DANGER * 14 / 64, 64, 14)


_FIGURE = "Figure du Journal officiel du 24 novembre 2026."
_POINTS = f"Matrice de points d'après la figure ; dimensions indicatives. {_FIGURE}"

SIGNAUX_2026: dict[str, tuple[str, Callable[[], Dessin], str, str]] = {
    "C118": ("indication", partial(_carre_bleu, _motif_c118, 677, 27.5, 551), ARRETE, f"Cadre du C4b. {_FIGURE}"),
    "C119": ("indication", partial(_carre_bleu, _motif_c118, 677, 27.5, 551, True), ARRETE, f"Cadre et barre du C4b. {_FIGURE}"),
    "C24a_ex6": ("indication", partial(_carre_bleu, _motif_c24a, 66, 58, 507), ARRETE, f"Sixième exemple du C24a. {_FIGURE}"),
    "M4aa": ("panonceaux", m4aa, ARRETE, f"Voiture redessinée ; dimensions indicatives. {_FIGURE}"),
    "SR54": ("securite-routiere", sr54, ARRETE, f"Taille moyenne, avec panonceau de hauteur indicative. {_FIGURE}"),
    "SR55a": ("securite-routiere", partial(sr55ab, BLEU), ARRETE, f"Gamme normale. {_FIGURE}"),
    "SR55b": ("securite-routiere", partial(sr55ab, NOIR), ARRETE, f"Gamme normale. {_FIGURE}"),
    "SR55c": (
        "securite-routiere",
        sr55c,
        ARRETE,
        f"Largeur de la gamme normale et proportions de la figure ; l'arrêté donne 950 × 2 250 mm. {_FIGURE}",
    ),
    "XC118": ("dynamiques", partial(xc118, False), ARRETE, _POINTS),
    "XC119": ("dynamiques", partial(xc118, True), ARRETE, _POINTS),
    "XC24a_losange": ("dynamiques", xc24a_losange, ARRETE, _POINTS),
    "XM4aa": ("dynamiques", xm4aa, ARRETE, _POINTS),
}
