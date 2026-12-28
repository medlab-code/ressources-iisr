# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Panneaux à partie variable et dispositifs dynamiques : X3, XCE15g, XCE15h, XCE45, XD41, XK3 et XK4.

Dessins d'après les annexes 1 et 4 à 8 de l'IISR, 9e partie, dans les pixels des figures agrandies (`Figure`).
Couleurs : arrêté du 24/11/1967, art. 10-2. Unités : 20 par mm réel.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import partial

from direction_iisr.d60 import composer_bis
from direction_iisr.sortie import dessiner_sortie, mesurer_sortie
from direction_iisr.texte import vectoriser_ligne
from ideogrammes_complementaires import lire_traces, path_plein
from signaux_complementaires import BLANC, NOIR, ROUGE, Dessin, bornes, caler, cercle, transformer
from signaux_dynamiques import (
    ARRETE_2020,
    BLANC_JAUNE,
    ORIGINE,
    Couche,
    _montante,
    _polygone,
    _rect,
    mot,
    points_lumineux,
)
from signaux_securite import BLEU, Figure

JAUNE = "#ffff00"
JAUNE_FEU = "#ffcc00"
GRIS_CADRE = "#808080"


def _ligne(
    f: Figure, texte: str, base: float, cap: float, x0: float | None = None, x1: float | None = None, cx: float | None = None,
    couleur: str = BLANC, police: str = "L1", serrage: float = 0.0,
) -> str:
    """Texte de capitale `cap` (pixels) calé à gauche en `x0`, à droite en `x1` ou centré sur `cx`."""
    h = cap * f.ky
    d, (a, _, b, _), _ = vectoriser_ligne(police, texte, h, interlettrage_u=-serrage * h)
    if x0 is not None:
        x = f.x(x0) - a
    elif x1 is not None:
        x = f.x(x1) - b
    else:
        x = f.x(cx) - (a + b) / 2
    return f'  <path fill="{couleur}" stroke="none" transform="translate({x:.1f},{f.y(base):.1f})" d="{d}" />'


def _ecran(f: Figure, x0: float, y0: float, x1: float, y1: float, colonnes: int, lignes: int, couches: list[Couche]) -> list[str]:
    """Afficheur placé dans une figure ; `couches` en points, depuis son coin haut-gauche."""
    larg, haut = f.x(x1) - f.x(x0), f.y(y1) - f.y(y0)
    couches = [(c, transformer(d, larg / colonnes, haut / lignes, 0, 0)) for c, d in couches]
    return [
        f'  <g transform="translate({f.x(x0):.1f},{f.y(y0):.1f})">',
        *points_lumineux(couches, larg, haut, colonnes, lignes),
        "  </g>",
    ]


# --- Signaux X3 des aires de contrôle ---


def _x3(haut: list[Couche], motif: list[Couche], bas: list[Couche]) -> Dessin:
    """Cadre gris et trois afficheurs ; `motif` en pixels de la figure, depuis le coin de l'écran central."""
    f = Figure(270, 117, 535, 826, 1400, 2160)
    corps = [f.rectangle(GRIS_CADRE, 270, 117, 805, 943)]
    corps += _ecran(f, 295, 141, 785, 364, 56, 25, haut)
    k = 96 / 490
    corps += _ecran(f, 295, 368, 785, 833, 96, 91, [(c, transformer(d, k, k, 0, 0)) for c, d in motif])
    return f.fini([*corps, *_ecran(f, 295, 837, 785, 916, 56, 9, bas)])


def _interdiction(cx: float, cy: float, r: float, epaisseur: float) -> list[Couche]:
    return [(ROUGE, cercle(cx, cy, r)), (NOIR, cercle(cx, cy, r - epaisseur))]


def x3a() -> Dessin:
    """Affectation de voies : voie de gauche interdite aux véhicules de transport en commun."""
    bus = lire_traces("prescription/obligation/B27a.svg")["path16"][1]
    motif = [*_montante(135, 18, 97, 435, 18, 63), *_montante(329, 18, 97, 435, 18, 63), *_interdiction(141, 268, 92, 10)]
    motif.append((BLANC_JAUNE, caler(bus, 76, 243, 206)))
    return _x3([*mot("CONTROLE", 4, 4), *mot("A", 8, 15), *mot("600", 20, 15), *mot("m", 38, 15)], motif, [])


def x3b() -> Dessin:
    """Interception : poids lourds dirigés vers la sortie."""
    camion = lire_traces("prescription/interdiction/B8.svg")["path17"][1]
    motif = [
        *_interdiction(206, 128, 108, 11),
        (BLANC_JAUNE, caler(camion, 143, 84, 269)),
        _rect(BLANC_JAUNE, 190, 238, 224, 425),
        _polygone(BLANC_JAUNE, (222, 341), (360, 280), (370, 302), (222, 367)),
        _polygone(BLANC_JAUNE, (347, 255), (413, 255), (385, 313)),
    ]
    return _x3(mot("CONTROLE", 4, 4), motif, [*mot("150", 16, 1), *mot("m", 34, 1)])


# --- Tableaux de service ---


def _signal_carburant(f: Figure, x0: float, y0: float, x1: float) -> list[str]:
    """Signal CE15a réduit, comme sur les figures (l'arrêté cite le CE15c)."""
    traces = lire_traces("services/CE15a.svg")
    xa, ya, xb, _ = bornes(traces["path13"][1])
    k = (f.x(x1) - f.x(x0)) / (xb - xa)
    dx, dy = f.x(x0) - k * xa, f.y(y0) - k * ya
    return [
        path_plein(couleur, transformer(traces[f"path{n}"][1], k, k, dx, dy))
        for n, couleur in ((13, BLANC), (15, BLEU), (16, BLANC), (17, NOIR))
    ]


def _logo(f: Figure, x0: float, y0: float, x1: float, y1: float, bord: float) -> list[str]:
    """Emplacement du logo du distributeur."""
    return [
        f.rectangle(NOIR, x0, y0, x1, y1),
        f.rectangle(BLANC, x0 + bord, y0 + bord, x1 - bord, y1 - bord),
        _ligne(f, "LOGO", (y0 + y1) / 2 + 11, 22, cx=(x0 + x1) / 2, couleur=NOIR),
    ]


def xce15g() -> Dessin:
    """Prix des carburants sur l'autoroute."""
    f = Figure(0, 0, 1240, 840, 4000, 2710)
    corps = [f.rectangle(BLANC, 0, 0, 1240, 840, 16), f.rectangle(BLEU, 10, 10, 1230, 830, 8)]
    corps += _signal_carburant(f, 46, 43, 208)
    corps += [
        _ligne(f, "sur A75", 150, 62, x0=275, police="L4-fonce", serrage=-0.14),
        _ligne(f, "SP95", 324, 62, cx=700, police="L2"),
        _ligne(f, "GAZOLE", 324, 62, cx=1035, police="L2"),
    ]
    lignes = (("15", "0,99", "0,79"), ("68", "1,00", "0,77"), ("125", "0,98", "0,76"))
    for y, (distance, *prix) in zip((351, 510, 667), lignes):
        corps += _logo(f, 45, y + 3, 183, y + 137, 11)
        corps += [
            _ligne(f, distance, y + 100, 62, x1=368, police="L4-fonce", serrage=-0.06),
            _ligne(f, "km", y + 100, 50, x1=502, police="L4-fonce"),
        ]
        for x, (unite, _, *decimales) in zip((566, 901), prix):
            chiffres = [*mot(unite, 4, 4), *mot("".join(decimales), 14, 4)]
            corps += _ecran(f, x, y, x + 271, y + 135, 30, 15, chiffres)
            corps.append(f.polygone(BLANC_JAUNE, *((x + a, y + b) for a, b in ((99, 88), (111, 88), (111, 100), (106, 114), (97, 114), (100, 101)))))
    return f.fini(corps)


def xce15h() -> Dessin:
    """Prix des carburants hors autoroute, à la prochaine sortie."""
    f = Figure(0, 0, 1193, 1253, 3000, 3151)
    corps = [f.rectangle(NOIR, 0, 0, 1193, 1253, 14), f.rectangle(BLANC, 10, 10, 1183, 1243, 6)]
    corps += [f.rectangle(NOIR, 5, 160, 1188, 170), f.rectangle(NOIR, 5, 320, 1188, 330)]
    corps += dessiner_sortie(mesurer_sortie("19", 57 * f.ky / 20.0), f.x(49), f.y(28))
    corps += _signal_carburant(f, 55, 185, 180)
    corps += [
        _ligne(f, "5", 114, 54, x1=1140, couleur=NOIR),
        _ligne(f, "Hors autoroute", 273, 54, x0=253, couleur=NOIR, police="L4-clair", serrage=-0.3),
        _ligne(f, "SP 95", 441, 48, cx=626, couleur=NOIR),
        _ligne(f, "GAZOLE", 441, 48, cx=1008, couleur=NOIR, serrage=0.08),
    ]
    lignes = (("6", "1.25", "1.02"), ("9", "1.32", "1.09"), ("12", "1.28", "1.07"), ("14", "1.39", "1.01"), ("15", "1.32", "0.99"))
    for i, (distance, *prix) in enumerate(lignes):
        y = 503 + 140.6 * i
        corps += _logo(f, 63, y - 20, 170, y + 87, 6)
        corps += [
            _ligne(f, distance, y + 73, 54, x1=280, couleur=NOIR, police="L4-clair"),
            _ligne(f, "km", y + 73, 54, x1=410, couleur=NOIR, police="L4-clair"),
        ]
        for x, (unite, _, *decimales) in zip((523, 906), prix):
            corps.append(f.rectangle(NOIR, x, y, x + 206, y + 87))
            corps += [
                _ligne(f, c, y + 73, 54, cx=x + dx, couleur=BLANC_JAUNE) for c, dx in ((unite, 24), (decimales[0], 118), (decimales[1], 174))
            ]
            corps.append(f.rectangle(BLANC_JAUNE, x + 66, y + 62, x + 77, y + 73))
    return f.fini(corps)


def xce45() -> Dessin:
    """Places de stationnement disponibles pour les poids lourds sur trois aires."""
    f = Figure(14, 8, 1226, 904, 2800, 2070)
    corps = [f.rectangle(BLANC, 14, 8, 1240, 912, 20), f.rectangle(BLEU, 27, 21, 1227, 899, 8)]
    for x in (396, 652):
        corps += [f.rectangle(BLANC, x, 90, x + 189, 279), f.rectangle(BLEU, x + 7, 97, x + 182, 272)]
    p = lire_traces("ideogrammes/ID1a.svg")
    xa, ya, xb, _ = bornes(p["path20"][1])
    k = (f.x(545) - f.x(436)) / (xb - xa)
    dx, dy = f.x(436) - k * xa, f.y(118) - k * ya
    corps += [path_plein(c, transformer(p[n][1], k, k, dx, dy)) for n, c in (("path20", BLANC), ("path21", BLEU))]
    corps.append(f.motif(BLANC, lire_traces("symboles/sc/SC1a.svg")["path16"][1], 684, 808, 227))
    for haut, distance, etat in ((378, "1", "LIBRE"), (553, "23", "LIBRE"), (725, "56", "COMPLET")):
        base = haut + 111
        corps += [
            _ligne(f, distance, base, 109, x1=240, police="L4-fonce", serrage=0.05),
            _ligne(f, "km", base, 62, x1=374, police="L4-fonce", serrage=0.05),
        ]
        for i in range(7):
            x = 433 + 103.4 * i
            corps.append(f.rectangle(NOIR, x, haut, x + 98, haut + 118))
            if i < len(etat):
                corps.append(_ligne(f, etat[i], base, 104, cx=x + 49, couleur=BLANC_JAUNE, police="L2"))
    return f.fini(corps)


def xd41() -> Dessin:
    """Annonce d'un itinéraire « Bis », puis de ses mentions."""
    f = Figure(675, 1267, 646, 399, 2154, 1330)
    corps = []
    for y in (1267, 1471):
        corps += [f.rectangle(NOIR, 675, y, 1321, y + 195, 5), f.rectangle(JAUNE, 679, y + 4, 1317, y + 191, 2)]
    corps += [
        _ligne(f, "Itinéraire Bis", 1351, 48, cx=998, couleur=NOIR, police="L4-clair"),
        _ligne(f, "1 500 m", 1427, 48, cx=998, couleur=NOIR, police="L4-clair"),
    ]
    bis = composer_bis(["TOULOUSE", "BAYONNE"], 48 * f.ky / 20.0, 4 * f.kx, set())
    corps += bis["dessiner"]((f.larg_mm * 20 - bis["w"]) / 2, f.y(1568.5) - bis["h"] / 2)
    return f.fini(corps)


# --- Barrière et glissière ---


def xk3(equipee: bool) -> Dessin:
    """Barrière dynamique ; un pixel de `Figure` vaut ici un millimètre.

    Rectangles de 300 mm sur 240 mm et bas de la lisse à 940 mm du sol (IISR, art. 161). `equipee` : avec un B1 au
    milieu de la lisse et deux feux KR2 de 200 mm.
    """
    sol = 1500 if equipee else 1280
    f = Figure(0, 0, 6170, sol, 6170, sol)
    haut = sol - 1180
    corps = [f.rectangle(BLEU, 0, sol - 1280, 580, sol)]
    if equipee:
        for x in (1520, 5120):
            corps += [f.rectangle(GRIS_CADRE, x - 20, haut - 60, x + 20, haut), *f.feu(JAUNE_FEU, x, haut - 160, 100, 115, 150, 10)]
    corps += [f.rectangle(NOIR, 170, haut, 6170, haut + 240), f.rectangle(BLANC, 178, haut + 8, 6162, haut + 232)]
    corps += [f.rectangle(ROUGE, 470 + 600 * i, haut + 8, 770 + 600 * i, haut + 232) for i in range(10)]
    corps += [f.disque(NOIR, 280, haut + 120, 44), f.disque("#e0e0e0", 280, haut + 120, 38)]
    if equipee:
        traces = lire_traces("prescription/interdiction/B1.svg")
        xa, ya, xb, yb = bornes(traces["path13"][1])
        dx, dy = f.x(3320) - (xa + xb) / 2, f.y(haut + 120) - (ya + yb) / 2
        corps += [
            path_plein(c, transformer(traces[n][1], 1, 1, dx, dy)) for n, c in (("path13", BLANC), ("path15", ROUGE), ("path16", BLANC))
        ]
    return f.fini(corps)


# Séparations des tronçons de la glissière sur la figure agrandie deux fois : arête haute avant, puis pied.
_JOINTS = (
    ((57, 20), (27, 141)), ((157, 57), (125, 185)), ((263, 94), (229, 233)), ((378, 134), (341, 284)),
    ((491, 172), (452, 332)), ((620, 218), (578, 391)), ((761, 267), (715, 454)), ((914, 320), (865, 523)),
    ((1079, 378), (1026, 598)), ((1261, 440), (1204, 680)), ((1459, 509), (1396, 769)), ((1700, 605), (1604, 861)),
    ((2134, 866), (2059, 1178)),
)  # fmt: skip
_FEUX = (
    (114, 22, 10), (220, 57, 11), (330, 95, 11), (445, 133, 13), (568, 174, 13), (704, 217, 16), (846, 266, 16),
    (1010, 320, 18), (1185, 374, 18), (1380, 435, 20), (1588, 511, 20),
)  # fmt: skip


def xk4() -> Dessin:
    """Glissière mobile fermant une voie, vue en perspective."""
    f = Figure(17, 0, 2309, 1190, 3000, 1546)

    def profil(joint: tuple[tuple[float, float], tuple[float, float]], retour: bool = False) -> str:
        (xh, yh), (xb, yb) = joint
        h = yb - yh
        a, b, c, d = (xh, yh), (xh, yh + 0.56 * h), (xh, yh + 0.8 * h), (xb, yh + 0.8 * h)
        points = [(f.x(x), f.y(y)) for x, y in (a, b, c, d, (xb, yb))]
        if retour:
            points.reverse()
            return "L {0[0]:.0f},{0[1]:.0f} C {1[0]:.0f},{1[1]:.0f} {2[0]:.0f},{2[1]:.0f} {3[0]:.0f},{3[1]:.0f} L {4[0]:.0f},{4[1]:.0f}".format(*points)
        return "{0[0]:.0f},{0[1]:.0f} L {1[0]:.0f},{1[1]:.0f} C {2[0]:.0f},{2[1]:.0f} {3[0]:.0f},{3[1]:.0f} {4[0]:.0f},{4[1]:.0f}".format(*points)

    def arriere(i: int) -> tuple[float, float]:
        x, y = _JOINTS[i][0]
        return (2238, 860) if i == 12 else (x + 18 + 2.9 * i, y - 0.4 * i)

    corps = []
    for i in range(12):
        avant, dessus = ("#aeadac", "#a3a2a1") if i == 11 else ((ROUGE, "#d00000") if i % 2 == 0 else ("#f4f4f4", BLANC))
        corps.append(f.polygone(dessus, _JOINTS[i][0], arriere(i), arriere(i + 1), _JOINTS[i + 1][0]))
        d = f"M {profil(_JOINTS[i])} {profil(_JOINTS[i + 1], True)} Z"
        corps.append(f'  <path fill="{avant}" stroke="#4a4a4a" stroke-width="30" stroke-linejoin="round" d="{d}" />')
        corps.append(f.trait("#4a4a4a", 1.2, arriere(i), arriere(i + 1)))
    bout = ((2238, 860), (2318, 1178))
    corps.append(f'  <path fill="#959492" stroke="#4a4a4a" stroke-width="30" stroke-linejoin="round" d="M {profil(_JOINTS[12])} {profil(bout, True)} Z" />')
    for x, y, r in _FEUX:
        corps += [f.rectangle("#1b1918", x - 0.18 * r, y + r, x + 0.18 * r, y + 1.9 * r), f.disque("#1b1918", x, y, r + 1.5), f.disque("#ee7f1a", x, y, r - 1.5)]
    return f.fini(corps)


_COMPOSE = "Dimensions indicatives, relevées en proportion sur la figure."
_CARBURANT = f"Signal CE15a comme sur la figure (l'arrêté cite le CE15c) ; emplacements des logos laissés vides. {_COMPOSE}"

TABLEAUX: dict[str, tuple[str, Callable[[], Dessin], str, str]] = {
    code: ("dynamiques", dessin, arrete, note)
    for code, dessin, arrete, note in (
        ("X3a", x3a, ORIGINE, f"Exemple de message. {_COMPOSE}"),
        ("X3b", x3b, ORIGINE, f"Exemple de message. {_COMPOSE}"),
        ("XCE15g", xce15g, ORIGINE, _CARBURANT),
        ("XCE15h", xce15h, ORIGINE, _CARBURANT),
        ("XCE45", xce45, ARRETE_2020, _COMPOSE),
        ("XD41", xd41, ORIGINE, f"Exemple de la figure, recomposé avec les polices du dépôt. {_COMPOSE}"),
        ("XK3", partial(xk3, False), ORIGINE, "Rectangles de 300 × 240 mm ; longueur indicative."),
        ("XK3_equipee", partial(xk3, True), ORIGINE, "Avec un B1 de 850 mm et deux feux KR2 de 200 mm ; longueur indicative."),
        ("XK4", xk4, ORIGINE, "Position active, avec feux KR1 ; vue en perspective, non à l'échelle."),
    )
}
