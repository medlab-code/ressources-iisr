# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Signaux lumineux de circulation (type R), dont le Cerema ne fournit aucun SVG.

Dessins d'après l'annexe de l'arrêté du 24/11/1967 et l'IISR, 6e partie. Boîtier, visière, couleurs et rayons des feux
clignotants suivent les cotes des `KR11v`, `KR11j` et `KR1` du Cerema. Les coordonnées sont en rayons de feu, l'origine
étant le centre du feu du haut ; les feux ont 200 mm de diamètre (IISR 6e partie, art. 109-4). Unités : 20 par mm réel.
"""

from __future__ import annotations

from collections.abc import Callable
from functools import partial
import math

from direction_iisr.texte import vectoriser_ligne
from direction_iisr.trace import chemin_rect_arrondi
from ideogrammes_complementaires import lire_traces, path_plein
from signaux_complementaires import Dessin, bornes, cercle, transformer

NOIR = "#1b1918"
BLANC = "#ffffff"
ROUGE = "#e30016"
JAUNE = "#ffec00"
VERT = "#009035"
ETEINT = "#b3b3b3"

R = 2000.0  # rayon d'un feu de 200 mm
LARGEUR = 2.926  # boîtier d'un feu ; cotes du `KR11v.svg`
PAS = 2.49
MARGE_HAUT = 1.53
MARGE_BAS = 1.20
RAYON_CLIGNOTANT = 2.4  # bout des rayons d'un feu clignotant ; cotes du `KR1.svg`

Point = tuple[float, float]
Boite = tuple[float, float, float, float]
Pictogramme = Callable[[str, float, float], list[str]]  # couleur, centre


def _polygone(couleur: str, points: list[Point], cx: float = 0.0, cy: float = 0.0, k: float = 1.0) -> str:
    return path_plein(couleur, "M " + " L ".join(f"{(cx + k * x) * R:.1f},{(cy + k * y) * R:.1f}" for x, y in points) + " Z")


def _rect(couleur: str, x0: float, y0: float, x1: float, y1: float, rayon: float = 0.0) -> str:
    return path_plein(couleur, chemin_rect_arrondi(x0 * R, y0 * R, (x1 - x0) * R, (y1 - y0) * R, rayon * R))


def _disque(couleur: str, cx: float, cy: float, r: float = 1.0) -> str:
    return path_plein(couleur, cercle(cx * R, cy * R, r * R))


def _trait(couleur: str, epaisseur: float, points: list[Point], rond: bool = False) -> str:
    bout = ' stroke-linecap="round" stroke-linejoin="round"' if rond else ""
    chemin = " L ".join(f"{x * R:.1f},{y * R:.1f}" for x, y in points)
    return f'  <path fill="none" stroke="{couleur}" stroke-width="{epaisseur * R:.1f}"{bout} d="M {chemin}" />'


def _anneau(couleur: str, cx: float, cy: float) -> str:
    return (
        f'  <path fill="none" stroke="{couleur}" stroke-width="{0.11 * R:.1f}" '
        f'd="{cercle(cx * R, cy * R, 0.945 * R)}" />'
    )


def _visiere(cx: float, cy: float) -> str:
    ext, inte = 1.334 * R, 1.169 * R
    x, y = cx * R, cy * R
    return path_plein(BLANC, (
        f"M {x - ext:.1f},{y:.1f} A {ext:.1f},{ext:.1f} 0 0 1 {x + ext:.1f},{y:.1f} H {x + inte:.1f} "
        f"A {inte:.1f},{inte:.1f} 0 0 0 {x - inte:.1f},{y:.1f} Z"
    ))


def _rayons(couleur: str, cx: float, cy: float, debut: float = 0.95) -> list[str]:
    """Six rayons, sans les verticaux : « ce symbole signifie qu'il s'agit d'un feu clignotant »."""
    return [
        _trait(couleur, 0.214, [
            (cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))) for r in (debut, RAYON_CLIGNOTANT)
        ])
        for a in (0, 45, 135, 180, 225, 315)
    ]


def _assembler(corps: list[str], *boites: Boite) -> Dessin:
    """Ramène à l'origine un dessin fait autour du premier feu."""
    x0, y0 = min(b[0] for b in boites), min(b[1] for b in boites)
    x1, y1 = max(b[2] for b in boites), max(b[3] for b in boites)
    groupe = [f'  <g transform="translate({-x0 * R:.1f},{-y0 * R:.1f})">', *corps, "  </g>"]
    return groupe, (x1 - x0) * R / 20.0, (y1 - y0) * R / 20.0


def _boite_rayons(cx: float, cy: float) -> Boite:
    # Les bouts obliques dépassent peu du carré inscrit ; 0,08 couvre leur demi-épaisseur.
    d = RAYON_CLIGNOTANT * math.sqrt(0.5) + 0.08
    return cx - RAYON_CLIGNOTANT, cy - d, cx + RAYON_CLIGNOTANT, cy + d


# --- Pictogrammes, dans un cercle de rayon 1 ---


def _fleche(couleur: str, cx: float, cy: float, angle: float = 0.0, k: float = 1.0) -> list[str]:
    """Flèche vers la gauche, tournée de `angle` degrés dans le sens des aiguilles d'une montre."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    hampe = [(-0.22, -0.12), (0.84, -0.12), (0.84, 0.12), (-0.22, 0.12)]
    pointe = [(-0.80, 0.0), (-0.45, -0.67), (-0.20, -0.55), (-0.50, 0.0), (-0.20, 0.55), (-0.45, 0.67)]
    return [_polygone(couleur, [(x * c - y * s, x * s + y * c) for x, y in p], cx, cy, k) for p in (hampe, pointe)]


def _fleche_double(couleur: str, cx: float, cy: float, sens: int = 1, k: float = 1.0) -> list[str]:
    """Flèche directe et flèche tournante, à droite (`sens` 1) ou à gauche (-1)."""
    formes = (
        [(-0.36, -0.42), (-0.13, -0.42), (-0.13, 0.80), (-0.36, 0.80)],
        [(-0.245, -0.76), (0.18, -0.50), (0.07, -0.29), (-0.245, -0.49), (-0.56, -0.29), (-0.67, -0.50)],
        [(-0.13, 0.18), (0.33, 0.18), (0.33, 0.40), (-0.13, 0.40)],
        [(0.78, 0.29), (0.55, -0.13), (0.33, -0.02), (0.50, 0.29), (0.33, 0.60), (0.55, 0.71)],
    )
    return [_polygone(couleur, [(sens * x, y) for x, y in forme], cx, cy, k) for forme in formes]


def _cycle(couleur: str, cx: float, cy: float, k: float = 0.76, dy: float = 0.05, sens: int = -1) -> list[str]:
    """Cycle du M12a, tourné vers la gauche (`sens` -1) ou la droite (1) ; `k` est sa demi-largeur."""
    d = lire_traces("panonceaux/m12/M12a.svg")["path15"][1]
    x0, y0, x1, y1 = bornes(d)
    e = 2 * k * R / (x1 - x0)
    return [path_plein(couleur, transformer(d, sens * e, e, cx * R - sens * e * (x0 + x1) / 2, (cy + dy) * R - e * (y0 + y1) / 2))]


def _texte(texte: str, couleur: str, x0: float, x1: float, base: float, serrage: float) -> str:
    """Mot en L1 allant de x0 à x1, posé sur `base` ; `serrage` : blanc retiré entre lettres, en hauteur de capitale."""
    b = vectoriser_ligne("L1", texte, 1000.0, interlettrage_u=-1000.0 * serrage)[1]
    cap = 1000.0 * (x1 - x0) * R / (b[2] - b[0])
    d, b, _ = vectoriser_ligne("L1", texte, cap, interlettrage_u=-cap * serrage)
    return (
        f'  <path fill="{couleur}" stroke="none" transform="translate({x0 * R - b[0]:.1f},{base * R:.1f})" d="{d}" />'
    )


def _bus(couleur: str, cx: float, cy: float) -> list[str]:
    return [_texte("BUS", couleur, cx - 0.78, cx + 0.78, cy + 0.32, 0.13)]


def _barre(couleur: str, cx: float, cy: float, angle: float = 0.0) -> list[str]:
    """Barre des feux de transport en commun, inclinée de `angle` degrés sur l'horizontale."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    points = [(-0.74, -0.2), (0.74, -0.2), (0.74, 0.2), (-0.74, 0.2)]
    return [_polygone(couleur, [(x * c - y * s, x * s + y * c) for x, y in points], cx, cy)]


def _point(couleur: str, cx: float, cy: float) -> list[str]:
    return [_disque(couleur, cx, cy, 0.38)]


# --- Ensembles de feux circulaires ---

Feu = tuple[str, Pictogramme | None, bool]  # couleur, pictogramme, clignotant


def _feu(cx: float, cy: float, feu: Feu, anneau: str = BLANC) -> list[str]:
    couleur, picto, clignotant = feu
    corps = [_visiere(cx, cy)]
    if clignotant:
        corps += _rayons(couleur, cx, cy)
    if picto is None:
        return [*corps, _disque(couleur, cx, cy)]
    return [*corps, _disque(NOIR, cx, cy), _anneau(anneau, cx, cy), *picto(couleur, cx, cy)]


def _colonne(*feux: Feu) -> Dessin:
    boitier = (-LARGEUR / 2, -MARGE_HAUT, LARGEUR / 2, PAS * (len(feux) - 1) + MARGE_BAS)
    boites = [boitier, *(_boite_rayons(0, i * PAS) for i, feu in enumerate(feux) if feu[2])]
    corps = [_rect(NOIR, *boitier)]
    for i, feu in enumerate(feux):
        corps += _feu(0, i * PAS, feu, anneau=JAUNE if feu[2] else BLANC)
    return _assembler(corps, *boites)


def _tricolore(picto: Pictogramme | None = None, bas_jaune: bool = False) -> Dessin:
    bas: Feu = (JAUNE, picto, True) if bas_jaune else (VERT, picto, False)
    return _colonne((ROUGE, picto, False), (JAUNE, picto, False), bas)


def _anticipation(picto: Pictogramme, cote: int) -> Dessin:
    """Feu d'anticipation clignotant accolé à un tricolore au rouge : à droite (1), à gauche (-1) ou dessous (0)."""
    principal: tuple[Feu, ...] = ((ROUGE, None, False), (ETEINT, None, False), (ETEINT, None, False))
    if cote == 0:
        return _colonne(*principal, (JAUNE, picto, True))
    bas = 2 * PAS
    colonne = (-LARGEUR / 2, -MARGE_HAUT, LARGEUR / 2, bas + MARGE_BAS)
    x = cote * LARGEUR
    accole = (x - LARGEUR / 2, bas - 1.42, x + LARGEUR / 2, bas + MARGE_BAS)
    # Les deux boîtiers se recouvrent d'un filet pour ne laisser aucun jour entre eux.
    corps = [_rect(NOIR, *colonne), _rect(NOIR, accole[0] - 0.01, accole[1], accole[2] + 0.01, accole[3])]
    for i, feu in enumerate(principal):
        corps += _feu(0, i * PAS, feu)
    corps += _feu(x, bas, (JAUNE, picto, True), anneau=JAUNE)
    return _assembler(corps, colonne, accole, _boite_rayons(x, bas))


def _transport(angle: float) -> Dessin:
    """Feux blancs des transports en commun ; `angle` est celui de la barre du bas."""
    return _colonne((BLANC, _barre, False), (BLANC, _point, False), (BLANC, partial(_barre, angle=angle), False))


def _cycle_et_fleche(fleche: Pictogramme) -> Pictogramme:
    def picto(couleur: str, cx: float, cy: float) -> list[str]:
        return [*_cycle(couleur, cx, cy, 0.6, -0.24, sens=1), *fleche(couleur, cx, cy + 0.47)]

    return picto


def r11v_arriere() -> Dessin:
    """Répétition arrière, facultative, du feu rouge d'un R11v."""
    boitier = (-LARGEUR / 2, -MARGE_HAUT, LARGEUR / 2, 2 * PAS + MARGE_BAS)
    croix = [_rect(ROUGE, -0.75, -0.135, 0.75, 0.135), _rect(ROUGE, -0.135, -0.75, 0.135, 0.75)]
    return _assembler([_rect(NOIR, *boitier), _visiere(0, 0), _anneau(BLANC, 0, 0), *croix], boitier)


# --- Affectation de voies (R21) ---


def _r21(motif: Callable[[], list[str]], rond: bool, clignotant: bool = False) -> Dessin:
    fond = _disque(NOIR, 0, 0) if rond else _rect(NOIR, -1, -1, 1, 1)
    boites: list[Boite] = [(-1, -1, 1, 1)]
    corps = [fond, *motif()]
    if clignotant:
        # Les rayons partent du bord du signal ; ceux des angles d'un carré partent donc de plus loin.
        for a in (0, 45, 135, 180, 225, 315):
            debut = 1.0 if rond or a % 90 == 0 else math.sqrt(2.0) + 0.06
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            corps.append(_trait(JAUNE, 0.17, [(debut * c, debut * s), (2.4 * c, 2.4 * s)]))
        boites.append(_boite_rayons(0, 0))
    return _assembler(corps, *boites)


def _croix() -> list[str]:
    d = 0.85 * math.sqrt(0.5)
    return [_trait(ROUGE, 0.3, [(-d, -d), (d, d)]), _trait(ROUGE, 0.3, [(-d, d), (d, -d)])]


def _fleche_voie(couleur: str, angle: float = 0.0, k: float = 1.0) -> list[str]:
    """Flèche vers le bas, tournée de `angle` degrés dans le sens inverse des aiguilles d'une montre."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    hampe = [(-0.12, -0.93), (0.12, -0.93), (0.12, 0.24), (-0.12, 0.24)]
    pointe = [(0, 0.92), (-0.78, 0.45), (-0.65, 0.24), (0, 0.63), (0.65, 0.24), (0.78, 0.45)]
    return [_polygone(couleur, [(x * c + y * s, -x * s + y * c) for x, y in p], 0, 0, k) for p in (hampe, pointe)]


# --- Feux pour piétons, dans les pixels des figures agrandies ---


def _figurine(couleur: str, tete: tuple[float, float, float], tronc: list[Point], membres: list[tuple[float, list[Point]]]) -> list[str]:
    return [
        _disque(couleur, *tete),
        _polygone(couleur, tronc),
        *(_trait(couleur, epaisseur, points, rond=True) for epaisseur, points in membres),
    ]


def _placer(k: float, x0: float, y0: float) -> Callable[..., list[Point]]:
    """Passage des pixels d'une figure aux rayons de feu : échelle `k`, origine en (x0, y0)."""
    return lambda *points: [((x - x0) * k, (y - y0) * k) for x, y in points]


def _debout(couleur: str, k: float, x: float, y: float, jambes: float, bras: float) -> list[str]:
    """Piéton immobile de hauteur `k`, tête en haut à (x, y) ; écarts des pieds et des mains en part de sa hauteur."""
    p = _placer(k, -x / k, -y / k)
    membres = []
    for s in (-1, 1):
        membres.append((0.069 * k, p((s * 0.088, 0.238), (s * 0.118, 0.27), (s * bras, 0.52))))
        membres.append((0.093 * k, p((s * 0.042, 0.52), (s * jambes, 0.953))))
    tronc = p(
        (-0.03, 0.15), (0.03, 0.15), (0.035, 0.19), (0.09, 0.204), (0.12, 0.25), (0.09, 0.36), (0.089, 0.53),
        (0.0, 0.60), (-0.089, 0.53), (-0.09, 0.36), (-0.12, 0.25), (-0.09, 0.204), (-0.035, 0.19),
    )
    return _figurine(couleur, (x, y + 0.09 * k, 0.09 * k), tronc, membres)


def _marchant(couleur: str, k: float, x: float, y: float) -> list[str]:
    """Piéton en marche vers la gauche, de hauteur `k` ; (x, y) est le haut de sa tête (figure du R12m)."""
    e = k / 437.0
    p = _placer(e, 1429 - x / e, 145 - y / e)
    tronc = p(
        (1417, 210), (1445, 210), (1449, 232), (1490, 242), (1503, 262), (1482, 290), (1480, 370), (1488, 400),
        (1448, 425), (1420, 390), (1414, 330), (1392, 310), (1392, 280), (1402, 254),
    )
    membres = [
        (30 * e, p((1408, 290), (1393, 340), (1347, 370))),
        (30 * e, p((1488, 257), (1518, 290), (1538, 396))),
        (38 * e, p((1438, 398), (1372, 552))),
        (38 * e, p((1469, 398), (1530, 552))),
        (28 * e, p((1347, 554), (1372, 565))),
        (28 * e, p((1513, 570), (1538, 559))),
    ]
    return _figurine(couleur, (x, y + 36 * e, 36 * e), tronc, membres)


def _arceau(couleur: str, epaisseur: float, larg: float, haut: float, rayon: float) -> str:
    """Contour ouvert en bas, aux angles arrondis en haut, dont l'axe du trait part de (0, 0)."""
    w, h, r = larg * R, haut * R, rayon * R
    return (
        f'  <path fill="none" stroke="{couleur}" stroke-width="{epaisseur * R:.1f}" '
        f'd="M 0,{h:.1f} V {r:.1f} A {r:.1f},{r:.1f} 0 0 1 {r:.1f},0 H {w - r:.1f} A {r:.1f},{r:.1f} 0 0 1 {w:.1f},{r:.1f} V {h:.1f}" />'
    )


def r12() -> Dessin:
    """Signal bicolore destiné aux piétons."""
    e = 0.06
    corps = [
        _rect(BLANC, 0, 0.5, 5.3, 4.62),
        _rect(BLANC, 0, 0, 5.3, 1.5, 0.7),
        _arceau(NOIR, 2 * e, 5.3, 4.62, 0.7),
        _rect(NOIR, 0.4, 0.6, 2.4, 4.62),
        _rect(NOIR, 2.9, 0.6, 4.9, 4.62),
        *_debout(ROUGE, 3.38, 1.4, 0.89, 0.125, 0.21),
        *_marchant(VERT, 3.38, 3.88, 0.89),
    ]
    return _assembler(corps, (-e, -e, 5.3 + e, 4.62))


def r12m() -> Dessin:
    """Signal bicolore destiné aux piétons et aux cycles."""
    k = 4.0 / 705.0
    p = _placer(k, 960, 0)
    corps = [_rect(NOIR, 0, 0, 4.0, 865 * k)]
    x, y = p((996, 43))[0]
    corps += [
        f'  <g transform="translate({x * R:.1f},{y * R:.1f})">',
        _arceau(BLANC, 24 * k, 626 * k, 788 * k, 82 * k),
        "  </g>",
        *_debout(ROUGE, 437 * k, 214 * k, 145 * k, 0.083, 0.193),
        *_marchant(VERT, 437 * k, 469 * k, 145 * k),
        *_cycle(ROUGE, 216 * k, 715 * k, 120 * k, 0),
        *_cycle(VERT, 480 * k, 715 * k, 120 * k, 0),
    ]
    return _assembler(corps, (0, 0, 4.0, 865 * k))


def r12pps() -> Dessin:
    """Signal pour passage piéton spécifique : trait vertical jaune clignotant entre les deux figurines."""
    k = 4.0 / 397.0
    corps = [
        _rect(NOIR, 0, 0, 4.0, 273 * k, 22 * k),
        *_debout(ROUGE, 229 * k, 91 * k, 22 * k, 0.09, 0.2),
        *_marchant(VERT, 220 * k, 303 * k, 27 * k),
    ]
    p = _placer(k, 1271, 76)
    for i, yc in enumerate((119, 166, 213, 260, 307)):
        corps.append(_polygone(JAUNE, p((1439, yc - 18), (1501, yc - 18), (1501, yc + 18), (1439, yc + 18))))
        # Éclats : pointes latérales partout, et rayons vers l'extérieur aux deux bouts.
        for x, bout in ((1439, 1409), (1501, 1531)):
            corps.append(_polygone(JAUNE, p((x, yc - 7), (bout, yc), (x, yc + 7))))
        if i in (0, 4):
            s = -1 if i == 0 else 1
            bord = yc + s * 17
            corps.append(_polygone(JAUNE, p((1463, bord), (1470, bord + s * 26), (1477, bord))))
            corps.append(_polygone(JAUNE, p((1439, bord - s * 8), (1424, bord + s * 17), (1452, bord))))
            corps.append(_polygone(JAUNE, p((1501, bord - s * 8), (1516, bord + s * 17), (1488, bord))))
    return _assembler(corps, (0, 0, 4.0, 273 * k))


def _r12dt(couleur: str) -> Dessin:
    """Décompteur de temps pour piétons (exemple : « 07 »)."""
    k = 4.0 / 357.0
    p = _placer(k, 1290, 487)
    zero = f'  <path fill="none" stroke="{couleur}" stroke-width="{27 * k * R:.1f}" d="' + chemin_rect_arrondi(
        *(v * k * R for v in (75.5, 100.5, 77, 118, 38)),
    ) + '" />'
    corps = [
        _rect(NOIR, 0, 0, 4.0, 325 * k, 62 * k),
        zero,
        _trait(couleur, 13 * k, p((1378, 672), (1429, 602))),
        _polygone(couleur, p((1480, 574), (1580, 574), (1580, 598), (1527, 719), (1495, 719), (1546, 601), (1480, 601))),
    ]
    return _assembler(corps, (0, 0, 4.0, 325 * k))


def r25() -> Dessin:
    """Signal d'arrêt pour piétons : figurine fixe, « STOP » clignotant."""
    k = 4.0 / 279.0
    p = _placer(k, 798, 1581)
    corps = [
        _rect(NOIR, 0, 0, 4.0, 356 * k),
        _disque(ROUGE, 139 * k, 39 * k, 19 * k),
        _polygone(ROUGE, p(
            (829, 1638), (1045, 1638), (966, 1676), (988, 1826), (937, 1727), (887, 1826), (909, 1676),
        )),
        _texte("STOP", ROUGE, 21 * k, 257 * k, 335 * k, 0.17),
    ]
    return _assembler(corps, (0, 0, 4.0, 356 * k))


# --- Table des signaux ---

ORIGINE = "arrêté du 24 novembre 1967"
ARRETE_2015 = "arrêté INTS1522163A du 23 septembre 2015"
ARRETE_2022 = "arrêté INTS2212512A du 13 juin 2022"

_BOITIER = "Cotes et couleurs du KR11v ; feux de 200 mm."
_PIETON = "Figurines redessinées ; dimensions indicatives."
_CYCLE = "Cotes du KR11v, cycle du M12a ; feux de 200 mm."
_VOIE = "Redessin ; dimensions indicatives."
_BUS = "Cotes du KR11v, mention en Typoroute L1 ; feux de 200 mm."

FLECHES: dict[str, Pictogramme] = {
    "d": partial(_fleche, angle=90.0),
    "td": partial(_fleche, angle=180.0),
    "tg": _fleche,
    "dtd": partial(_fleche_double, sens=1),
    "dtg": partial(_fleche_double, sens=-1),
}
_COTES = {"d": 0, "td": 1, "tg": -1, "dtd": 1, "dtg": -1}

# Code -> (dossier, dessin, source, note du catalogue), comme `signaux_complementaires.SIGNAUX`.
FEUX: dict[str, tuple[str, Callable[[], Dessin], str, str]] = {
    code: ("feux", dessin, arrete, note)
    for code, dessin, arrete, note in (
        ("R1", partial(_colonne, (JAUNE, None, True)), ORIGINE, "Feu de balisage et d'alerte, identique au KR1 ; dimensions indicatives."),
        ("R11v", _tricolore, ORIGINE, _BOITIER),
        ("R11v_arriere", r11v_arriere, ORIGINE, f"Répétition arrière facultative. {_BOITIER}"),
        ("R11j", partial(_tricolore, bas_jaune=True), ORIGINE, _BOITIER),
        ("R12", r12, ORIGINE, _PIETON),
        ("R12dt_rouge", partial(_r12dt, ROUGE), ARRETE_2022, "Chiffres redessinés ; dimensions indicatives."),
        ("R12dt_vert", partial(_r12dt, VERT), ARRETE_2022, "Chiffres redessinés ; dimensions indicatives."),
        ("R12m", r12m, ARRETE_2022, f"Cycle du M12a. {_PIETON}"),
        ("R12pps", r12pps, ARRETE_2015, _PIETON),
        ("R13b", partial(_tricolore, _bus), ORIGINE, _BUS),
        ("R13bj", partial(_tricolore, _bus, True), ORIGINE, f"Sans figure officielle, d'après le texte de l'IISR. {_BUS}"),
        ("R13c", partial(_tricolore, _cycle), ORIGINE, _CYCLE),
        ("R13cj", partial(_tricolore, _cycle, True), ORIGINE, f"Sans figure officielle, d'après le texte de l'IISR. {_CYCLE}"),
        *((f"R14{sens}", partial(_tricolore, picto), ORIGINE, _BOITIER) for sens, picto in FLECHES.items()),
        ("R15b", partial(_anticipation, _bus, 1), ORIGINE, _BUS),
        ("R15c", partial(_anticipation, _cycle, 1), ORIGINE, _CYCLE),
        *((f"R16{sens}", partial(_anticipation, picto, _COTES[sens]), ORIGINE, _BOITIER) for sens, picto in FLECHES.items()),
        ("R17", partial(_transport, 90.0), ORIGINE, _BOITIER),
        ("R18tg", partial(_transport, 59.0), ORIGINE, _BOITIER),
        ("R18td", partial(_transport, 121.0), ORIGINE, _BOITIER),
        ("R19_td", partial(_anticipation, _cycle_et_fleche(partial(_fleche, angle=180.0, k=0.5)), 1), ARRETE_2015, _CYCLE),
        ("R19_dtd", partial(_anticipation, _cycle_et_fleche(partial(_fleche_double, k=0.5)), 1), ARRETE_2015, _CYCLE),
        ("R21a", partial(_r21, _croix, False), ORIGINE, _VOIE),
        ("R21a_rond", partial(_r21, _croix, True), ORIGINE, _VOIE),
        ("R21b", partial(_r21, partial(_fleche_voie, VERT), False), ORIGINE, _VOIE),
        ("R21b_rond", partial(_r21, partial(_fleche_voie, VERT), True), ORIGINE, _VOIE),
        ("R21c_droite", partial(_r21, partial(_fleche_voie, JAUNE, 45.0, 0.9), False, True), ORIGINE, _VOIE),
        ("R21c_droite_rond", partial(_r21, partial(_fleche_voie, JAUNE, 45.0, 0.9), True, True), ORIGINE, _VOIE),
        ("R21c_gauche", partial(_r21, partial(_fleche_voie, JAUNE, -45.0, 0.9), False, True), ORIGINE, _VOIE),
        ("R21c_gauche_rond", partial(_r21, partial(_fleche_voie, JAUNE, -45.0, 0.9), True, True), ORIGINE, _VOIE),
        ("R22v", _tricolore, ORIGINE, _BOITIER),
        ("R22j", partial(_tricolore, bas_jaune=True), ORIGINE, _BOITIER),
        ("R23v", partial(_colonne, (ROUGE, None, False), (VERT, None, False)), ORIGINE, _BOITIER),
        ("R23j", partial(_colonne, (ROUGE, None, False), (JAUNE, None, True)), ORIGINE, _BOITIER),
        ("R24", partial(_colonne, (ROUGE, None, True)), ORIGINE, _BOITIER),
        ("R25", r25, ORIGINE, "Figurine redessinée, « STOP » en Typoroute L1 ; dimensions indicatives."),
    )
}
