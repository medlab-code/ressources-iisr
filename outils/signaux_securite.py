# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Panneaux d'information de sécurité routière (type SR) dont le Cerema ne fournit pas le SVG.

Dessins d'après l'annexe 27 de l'IISR, 5e partie. Les tracés du Cerema sont repris quand le motif existe. Les autres
motifs sont redessinés dans les pixels de la figure agrandie (`Figure`), puis portés à la taille réelle.
Dimensions : IISR 1re partie, p. 13 et 14 (gamme normale quand il y en a plusieurs). Unités : 20 par mm réel.
"""

from __future__ import annotations

from collections.abc import Callable
import math

from direction_iisr.texte import vectoriser_ligne
from direction_iisr.trace import chemin_rect_arrondi
from ideogrammes_complementaires import lire_traces, path_plein
from signaux_complementaires import BLANC, NOIR, ROUGE, Dessin, bornes, caler, cercle, transformer

GRIS = "#757575"
JAUNE = "#ffff00"
VERT = "#35b135"
BLEU = "#0000ff"
ORANGE = "#ff9512"  # teinte relevée sur la figure

Point = tuple[float, float]


class Figure:
    """Passage des pixels d'une figure officielle, dont le panneau commence en (x0, y0), aux unités du dessin."""

    def __init__(self, x0: float, y0: float, larg_px: float, haut_px: float, larg_mm: float, haut_mm: float) -> None:
        self.x0, self.y0 = x0, y0
        self.larg_mm, self.haut_mm = larg_mm, haut_mm
        self.kx, self.ky = larg_mm * 20.0 / larg_px, haut_mm * 20.0 / haut_px

    def x(self, px: float) -> float:
        return (px - self.x0) * self.kx

    def y(self, px: float) -> float:
        return (px - self.y0) * self.ky

    def polygone(self, couleur: str, *points: Point) -> str:
        return path_plein(couleur, "M " + " L ".join(f"{self.x(x):.1f},{self.y(y):.1f}" for x, y in points) + " Z")

    def rectangle(self, couleur: str, x0: float, y0: float, x1: float, y1: float, rayon: float = 0.0) -> str:
        x, y = self.x(x0), self.y(y0)
        return path_plein(couleur, chemin_rect_arrondi(x, y, self.x(x1) - x, self.y(y1) - y, rayon * self.kx))

    def trait(self, couleur: str, epaisseur: float, a: Point, b: Point) -> str:
        return (
            f'  <path fill="none" stroke="{couleur}" stroke-width="{epaisseur * self.kx:.1f}" '
            f'd="M {self.x(a[0]):.1f},{self.y(a[1]):.1f} L {self.x(b[0]):.1f},{self.y(b[1]):.1f}" />'
        )

    def disque(self, couleur: str, cx: float, cy: float, r: float) -> str:
        return path_plein(couleur, cercle(self.x(cx), self.y(cy), r * self.kx))

    def feu(self, couleur: str, cx: float, cy: float, r: float, debut: float, fin: float, trait: float) -> list[str]:
        """Feu allumé : disque et huit rayons."""
        x, y = self.x(cx), self.y(cy)
        rayons = []
        for i in range(8):
            c, s = math.cos(i * math.pi / 4) * self.kx, math.sin(i * math.pi / 4) * self.kx
            rayons.append(f"M {x + debut * c:.1f},{y + debut * s:.1f} L {x + fin * c:.1f},{y + fin * s:.1f}")
        return [
            f'  <path fill="none" stroke="{couleur}" stroke-width="{trait * self.kx:.1f}" d="{" ".join(rayons)}" />',
            self.disque(couleur, cx, cy, r),
        ]

    def motif(self, couleur: str, d: str, x0: float, x1: float, bas: float) -> str:
        """Tracé du Cerema aux proportions gardées, entre x0 et x1, posé sur `bas`."""
        xa, _, xb, yb = bornes(d)
        k = (self.x(x1) - self.x(x0)) / (xb - xa)
        return path_plein(couleur, transformer(d, k, k, self.x(x0) - k * xa, self.y(bas) - k * yb))

    def texte(
        self, texte: str, x0: float, x1: float, base: float, couleur: str = BLANC, police: str = "L4-fonce", serrage: float = 0.13
    ) -> str:
        """Texte posé sur `base`, réglé pour aller de x0 à x1.

        `serrage` : blanc retiré entre deux lettres, en hauteur de capitale. La L4 des figures est plus serrée que la
        police provisoire.
        """
        essai = vectoriser_ligne(police, texte, 1000.0, interlettrage_u=-1000.0 * serrage)[1]
        cap = 1000.0 * (self.x(x1) - self.x(x0)) / (essai[2] - essai[0])
        d, boite, _ = vectoriser_ligne(police, texte, cap, interlettrage_u=-cap * serrage)
        return (
            f'  <path fill="{couleur}" stroke="none" '
            f'transform="translate({self.x(x0) - boite[0]:.1f},{self.y(base):.1f})" d="{d}" />'
        )

    def fini(self, corps: list[str]) -> Dessin:
        return corps, self.larg_mm, self.haut_mm


def _rogner(points: list[Point], x0: float, y0: float, x1: float, y1: float) -> list[Point]:
    """Partie d'un polygone convexe comprise dans un rectangle (Sutherland-Hodgman)."""
    for axe, borne, sens in ((0, x0, 1), (0, x1, -1), (1, y0, 1), (1, y1, -1)):
        sortie: list[Point] = []
        for a, b in zip(points, points[1:] + points[:1]):
            da, db = sens * (a[axe] - borne), sens * (b[axe] - borne)
            if da >= 0:
                sortie.append(a)
            if da * db < 0:
                t = da / (da - db)
                sortie.append((a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
        points = sortie
    return points


def _voiture_face() -> str:
    return lire_traces("securite-routiere/SR3_24_16.svg")["path22"][1]


def _camion() -> str:
    return lire_traces("panonceaux/m4/M4g.svg")["path16"][1]


# --- SR3 : contrôle automatisé de la vitesse ---


def _sr3(haut: Callable[[Figure], list[str]], bas: Callable[[Figure], list[str]]) -> Dessin:
    """Fond du SR3a, moto, voiture et camion pris entre deux radars."""
    traces = lire_traces("securite-routiere/SR3_24_16.svg")
    f = Figure(0, 0, 594, 890, 1200, 1800)
    k = 24000.0 / 10668.0
    corps = [
        path_plein(couleur, transformer(traces[nom][1], k, k, -5167 * k, -6850 * k))
        for nom, couleur in (("path13", JAUNE), ("path15", GRIS), ("path16", GRIS), ("path17", BLANC))
    ]
    corps += [
        f.motif(NOIR, traces["path23"][1], 35, 224, 281),
        f.motif(NOIR, _voiture_face(), 182, 356, 446),
        f.motif(NOIR, _camion(), 267, 556, 674),
    ]
    # Ondes : abscisse des bouts, demi-hauteur, flèche et épaisseur ; le radar de gauche est le symétrique, plus bas.
    for sens, x_radar, y_radar in ((-1, 540, 314), (1, 50, 578)):
        corps.append(f.disque(NOIR, x_radar, y_radar, 18.5))
        for recul, demi, fleche, epaisseur in ((36, 57.5, 27, 10), (73, 91, 43, 11), (115, 125, 56, 15)):
            x = f.x(x_radar + sens * recul)
            r = (fleche**2 + demi**2) / (2 * fleche) * f.kx
            corps.append(
                f'  <path fill="none" stroke="{NOIR}" stroke-width="{epaisseur * f.kx:.1f}" stroke-linecap="round" '
                f'd="M {x:.1f},{f.y(y_radar - demi):.1f} A {r:.1f},{r:.1f} 0 0 {1 if sens > 0 else 0} '
                f'{x:.1f},{f.y(y_radar + demi):.1f}" />'
            )
    return f.fini([*corps, *haut(f), *bas(f)])


def sr3b() -> Dessin:
    """Zone de contrôle automatisé de la vitesse (radars fréquents)."""

    def haut(f: Figure) -> list[str]:
        texte = lire_traces("securite-routiere/SR3_24_16.svg")["path26"][1]
        return [path_plein(BLANC, caler(texte, f.x(52), f.y(53), f.x(541)))]

    return _sr3(haut, lambda f: [
        f.texte("CONTRÔLES", 160, 437, 796, police="L1", serrage=0.0),
        f.texte("RADARS FRÉQUENTS", 52, 543, 851, police="L1", serrage=0.0),
    ])


def _sr3c(ouvrage: str, demi_largeur: float) -> Dessin:
    return _sr3(
        lambda f: [f.texte("Contrôles", 184, 416, 63), f.texte("automatiques", 140, 456, 133)],
        lambda f: [
            f.texte("sur toute la", 168, 432, 792),
            f.texte(f"longueur du {ouvrage}", 299 - demi_largeur, 299 + demi_largeur, 858),
        ],
    )


def sr3c1() -> Dessin:
    """Contrôle automatisé de la vitesse sur toute la longueur du tunnel."""
    return _sr3c("tunnel", 215)


def sr3c2() -> Dessin:
    """Contrôle automatisé de la vitesse sur toute la longueur du chantier."""
    return _sr3c("chantier", 237)


def sr3c3() -> Dessin:
    """Contrôle automatisé de la vitesse sur toute la longueur du pont."""
    return _sr3c("pont", 193)


# --- SR51 : passage à niveau ---


def _dents(a: Point, b: Point, creux: float) -> list[Point]:
    """Bord de ruban dentelé de a à b, rentrant de `creux` vers la gauche du sens de parcours."""
    dx, dy = (b[0] - a[0]) / 10.0, (b[1] - a[1]) / 10.0
    n = math.hypot(dx, dy)
    return [
        (a[0] + i * dx + (i % 2) * creux * dy / n, a[1] + i * dy - (i % 2) * creux * dx / n)
        for i in range(11)
    ]


def sr51() -> Dessin:
    """Interdiction de s'engager sur un passage à niveau si l'on risque d'y être immobilisé."""
    f = Figure(0, 0, 804, 931, 1200, 1390)
    corps = [
        f.rectangle(JAUNE, 0, 0, 804, 931, 22),
        f.rectangle(GRIS, 14, 14, 790, 230, 10),
        f.rectangle(BLANC, 14, 201, 790, 920),
        f.texte("Laissez libre", 206, 606, 84),
        f.texte("la voie ferrée", 187, 615, 182),
    ]
    for epaisseur, a, b in (
        (9, (194, 204), (124, 575)), (9, (98, 699), (52, 917)),
        (10, (462, 204), (572, 482)), (10, (631, 644), (733, 917)),
        (4.5, (329, 211), (333, 263)), (4.5, (338, 349), (342, 401)), (4.5, (347, 487), (351, 538)),
        (4.5, (357, 648), (361, 710)), (4.5, (365, 776), (369, 846)),
    ):
        corps.append(f.trait(NOIR, epaisseur, a, b))
    # Voie ferrée : traverses au pas de 81 px, puis rails.
    for i in range(-1, 10):
        x, y = 62 + 80.8 * i, 598 - 15.2 * i
        traverse = _rogner([(x, y), (x + 40, y - 7), (x + 79, y + 85), (x + 36, y + 92)], 14, 201, 790, 920)
        if len(traverse) > 2:
            corps.append(f.polygone(GRIS, *traverse))
    corps += [f.trait(NOIR, 8, (14, 628), (790, 482)), f.trait(NOIR, 8, (14, 689), (790, 545))]
    for x0, x1, bas, allume in ((355, 452, 286, False), (365, 481, 388, False), (379, 521, 515, False), (412, 645, 883, True)):
        larg = x1 - x0
        corps.append(f.motif(NOIR, _voiture_face(), x0, x1, bas))
        for part in (0.129, 0.864):
            cx, cy = x0 + part * larg, bas - 0.387 * larg
            if allume:
                corps += [f.disque(NOIR, cx, cy, 16), *f.feu(ROUGE, cx, cy, 13, 17, 26, 5)]
            else:
                corps.append(f.disque(ROUGE, cx, cy, 0.062 * larg))
    corps += [
        f.polygone(ROUGE, *_dents((364, 554), (383, 520), -7), *_dents((619, 617), (602, 650), -7)),
        f.polygone(ROUGE, *_dents((397, 670), (374, 636), -7), *_dents((578, 494), (602, 522), -7)),
    ]
    return f.fini(corps)


# --- SR52 : distance de sécurité en tunnel ---


def _arche(f: Figure, x0: float, x1: float, bas: float) -> str:
    traces = lire_traces("indication/C111.svg")
    pierres = " ".join(transformer(traces[f"path{i}"][1], 1, 1, 0, 0) for i in range(17, 30))
    return f.motif(BLANC, pierres, x0, x1, bas)


def _voiture_profil(f: Figure, x0: float, x1: float, bas: float) -> list[str]:
    traces = lire_traces("panonceaux/m4/M4a.svg")
    k = (f.x(x1) - f.x(x0)) / (14435 - 6106)
    return [
        path_plein(couleur, transformer(traces[f"path{i}"][1], k, k, f.x(x0) - k * 6106, f.y(bas) - k * 15800))
        for i, couleur in ((18, NOIR), (16, NOIR), (17, NOIR), (19, BLANC), (20, BLANC))
    ]


def _plots(f: Figure, y: float, r: float, *abscisses: float) -> list[str]:
    """Plots bleus espacés, reliés par des pointillés."""
    corps = []
    for a, b in zip(abscisses, abscisses[1:]):
        debut, fin = a + 1.9 * r, b - 1.9 * r
        cote = 0.32 * r
        for i in range(6):
            x = debut + (fin - debut) * i / 5
            corps.append(path_plein(NOIR, chemin_rect_arrondi(f.x(x - cote / 2), f.y(y) - cote * f.kx / 2, cote * f.kx, cote * f.kx, 0)))
    for x in abscisses:
        corps += f.feu(BLEU, x, y, r, r, 1.75 * r, 0.16 * r)
    return corps


def sr52a() -> Dessin:
    """Distance de sécurité en tunnel, identique pour tous les véhicules."""
    f = Figure(815, 10, 1057, 908, 1050, 1050)
    return f.fini([
        f.rectangle(JAUNE, 815, 10, 1872, 918, 45),
        f.rectangle(GRIS, 842, 33, 1845, 895, 25),
        _arche(f, 1174, 1503, 312),
        f.rectangle(BLANC, 914, 347, 1778, 598),
        f.rectangle(BLANC, 914, 632, 1778, 863),
        f.texte("Vérifiez votre", 1168, 1504, 440, NOIR, "L4-clair", 0.08),
        f.texte("distance de sécurité", 1001, 1713, 538, NOIR, "L4-clair", 0.08),
        *_voiture_profil(f, 1016, 1230, 797),
        *_voiture_profil(f, 1463, 1677, 797),
        *_plots(f, 770, 16, 1270, 1422),
    ])


def sr52b() -> Dessin:
    """Distance de sécurité en tunnel, différente selon la catégorie de véhicule (exemple : voitures et poids lourds)."""
    f = Figure(1897, 5, 662, 913, 1050, 1500)
    return f.fini([
        f.rectangle(JAUNE, 1897, 5, 2559, 918, 22),
        f.rectangle(GRIS, 1909, 16.6, 2547, 906.4, 10),
        _arche(f, 2087, 2364, 316),
        f.rectangle(BLANC, 1957, 371, 2498, 527),
        f.rectangle(BLANC, 1957, 552, 2498, 696),
        f.rectangle(BLANC, 1957, 724, 2498, 861),
        f.texte("Vérifiez votre", 2115, 2326, 427, NOIR, "L4-clair", 0.08),
        f.texte("distance de sécurité", 2012, 2456, 489, NOIR, "L4-clair", 0.08),
        *_voiture_profil(f, 1966, 2098, 662),
        *_voiture_profil(f, 2243, 2377, 662),
        *_plots(f, 645, 11, 2123, 2217),
        *_voiture_profil(f, 1966, 2098, 836),
        f.motif(NOIR, _camion(), 2345, 2481, 836),
        *_plots(f, 819, 11, 2123, 2217, 2310),
    ])


# --- SR53 : véhicule arrêté sur le bord d'une route à chaussées séparées ---


def _sr53(droite_longue: bool = False) -> tuple[Figure, list[str]]:
    """Chaussée, talus et véhicule de service communs aux trois panneaux, dans les pixels de la figure du SR53a."""
    f = Figure(8, 8, 1543, 1319, 3500, 3000)
    rive = ((1033, 256), (1062, 256)) if droite_longue else ((988, 178), (1015, 178))
    corps = [
        f.rectangle(JAUNE, 8, 8, 1551, 1327, 72),
        f.rectangle(GRIS, 44, 44, 1516, 1292, 50),
        path_plein(VERT, (
            f"M {f.x(1216):.1f},{f.y(44):.1f} H {f.x(1466):.1f} A {50 * f.kx:.1f},{50 * f.ky:.1f} 0 0 1 "
            f"{f.x(1516):.1f},{f.y(94):.1f} V {f.y(365):.1f} Z"
        )),
        f.polygone(BLANC, (180, 44), (200, 44), (44, 335), (44, 270)),
        f.polygone(BLANC, (560, 44), (571, 44), (572, 168), (557, 168)),
        f.polygone(BLANC, (917, 44), (940, 44), rive[1], rive[0]),
        f.polygone(BLANC, (1058, 328), (1100, 328), (1485, 1014), (1399, 1014)),
        f.rectangle(BLANC, 1190, 148, 1443, 417, 15),
        f.rectangle(BLANC, 1216, 400, 1243, 460, 3),
        f.rectangle(BLANC, 1390, 400, 1418, 460, 3),
    ]
    # Chevrons rouges : bandes de 29 px au pas de 63 px, de pente 1,25 de part et d'autre de l'axe.
    axe = 1317.0
    for i in range(5):
        y = 290 - 63 * i
        for cote in (-1, 1):
            bord = axe + cote * 107
            bande = [(axe, y), (bord, y + 1.25 * 107), (bord, y + 1.25 * 107 + 29), (axe, y + 29)]
            bande = _rogner(bande, axe - 107, 159, axe + 107, 346)
            if len(bande) > 2:
                corps.append(f.polygone(ROUGE, *bande))
    corps += [
        f.rectangle(GRIS, 1240, 191, 1393, 276, 12),
        *f.feu(ORANGE, 1316, 121, 21, 21, 50, 4),
        *f.feu(ORANGE, 1218, 383, 14, 14, 33, 3.5),
        *f.feu(ORANGE, 1414, 383, 14, 14, 33, 3.5),
    ]
    return f, corps


def _deux_points(f: Figure) -> list[str]:
    """« : » de « Véhicule arrêté : », absent de la police L4 provisoire."""
    return [
        f.polygone(BLANC, (1009, 232), (1031, 232), (1028, 256), (1006, 256)),
        f.polygone(BLANC, (1003, 279), (1025, 279), (1022, 303), (1000, 303)),
    ]


def _exclamation(f: Figure, x: float, base: float) -> list[str]:
    """« ! » commençant à l'abscisse `x`, absent de la police L4 provisoire."""
    return [
        f.polygone(BLANC, (x, base), (x + 23, base), (x + 27, base - 24), (x + 4, base - 24)),
        f.polygone(BLANC, (x + 9, base - 41), (x + 24, base - 41), (x + 45, base - 126), (x + 20, base - 126)),
    ]


def sr53a() -> Dessin:
    """Véhicule arrêté : ralentir."""
    f, corps = _sr53()
    return f.fini([
        *corps,
        f.polygone(BLANC, (552, 386), (577, 388), (571, 566), (541, 563)),
        f.polygone(BLANC, (532, 749), (560, 750), (553, 976), (520, 975)),
        f.motif(BLANC, _voiture_face(), 711, 1119, 1041),
        f.texte("Véhicule arrêté", 186, 960, 303),
        *_deux_points(f),
        f.texte("Ralentissez", 343, 1116, 1206),
        *_exclamation(f, 1172, 1206),
    ])


def sr53b() -> Dessin:
    """Véhicule arrêté : changer de voie."""
    f, corps = _sr53()
    fleche = (
        (451, 345), (532, 423), (429, 423), (441, 549), (846, 574), (846, 627), (751, 627), (750, 589), (300, 566),
        (383, 423), (254, 421),
    )
    return f.fini([
        *corps,
        f.polygone(BLANC, *fleche),
        f.polygone(BLANC, (532, 749), (560, 750), (553, 976), (520, 975)),
        f.motif(BLANC, _voiture_face(), 711, 1119, 1041),
        f.disque(BLANC, 763, 888, 25),
        *f.feu(ORANGE, 763, 888, 23, 31, 52, 7),
        f.texte("Véhicule arrêté", 186, 960, 303),
        *_deux_points(f),
        f.texte("Changez de voie", 167, 1285, 1203),
        *_exclamation(f, 1337, 1203),
    ])


def sr53c() -> Dessin:
    """Véhicule arrêté : respecter le corridor de sécurité."""
    f, corps = _sr53(droite_longue=True)
    return f.fini([
        *corps,
        f.polygone(BLANC, (552, 388), (577, 389), (573, 486), (545, 486)),
        f.polygone(BLANC, (526, 918), (557, 918), (553, 976), (520, 976)),
        f.motif(BLANC, _voiture_face(), 239, 456, 290),
        f.disque(BLANC, 267, 206, 13),
        *f.feu(ORANGE, 267, 206, 13, 13, 30, 3.5),
        f.texte("Respectez", 419, 1110, 597),
        f.texte("le corridor", 515, 1225, 896),
        f.texte("de sécurité", 621, 1375, 1208),
    ])


_CONTROLES = "Fond, moto et voiture du SR3a, camion du M4g ; ondes redessinées."
_TUNNEL = "Arche du C111, véhicules des M4 ; proportions de la figure adaptées aux dimensions réglementaires."
_CORRIDOR = "Voiture du SR3a ; chaussée et véhicule de service redessinés."

# Code -> (dossier, dessin, source, note du catalogue), comme `signaux_complementaires.SIGNAUX`.
SIGNAUX_SECURITE: dict[str, tuple[str, Callable[[], Dessin], str, str]] = {
    "SR3b": ("securite-routiere", sr3b, "arrêté INTS1305701A du 4 mars 2013", _CONTROLES),
    "SR3c1": ("securite-routiere", sr3c1, "arrêté INTS1514451A du 29 juin 2015", _CONTROLES),
    "SR3c2": ("securite-routiere", sr3c2, "arrêté INTS1514451A du 29 juin 2015", _CONTROLES),
    "SR3c3": ("securite-routiere", sr3c3, "arrêté INTS1514451A du 29 juin 2015", _CONTROLES),
    "SR51": (
        "securite-routiere", sr51, "arrêté INTS2521311A du 4 septembre 2025",
        "Voitures du SR3a ; le reste est redessiné. Dimensions non réglementées, déduites de la figure.",
    ),
    "SR52a": ("securite-routiere", sr52a, "arrêté INST2212512A du 13 juin 2022", _TUNNEL),
    "SR52b": ("securite-routiere", sr52b, "arrêté INST2212512A du 13 juin 2022", _TUNNEL),
    "SR53a": ("securite-routiere", sr53a, "arrêté INST2510065A du 4 avril 2025", _CORRIDOR),
    "SR53b": ("securite-routiere", sr53b, "arrêté INST2510065A du 4 avril 2025", _CORRIDOR),
    "SR53c": ("securite-routiere", sr53c, "arrêté INST2510065A du 4 avril 2025", _CORRIDOR),
}
