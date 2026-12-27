# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Corrections déclarées des signaux Cerema, appliquées par `nettoyer-svg.py`.

Trois sortes de corrections, toutes décrites par les tables ci-dessous :
- `ELEMENTS_A_RETIRER` : cotes, légendes, débris et dessins superposés ;
- `TEXTES` : `<text>` convertis en tracés (police incluse dans le fichier d'origine quand elle
  est exacte, sinon Typoroute L1 ou polices provisoires IISR 2002 du dépôt) ;
- `REMPLISSAGES` et `DESSINS` : dessins défectueux repris d'après l'annexe de l'arrêté de 1967.

Coordonnées des textes : repère d'affichage du fichier d'origine (viewBox commençant à 0,0).
"""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

NS = "{http://www.w3.org/2000/svg}"
RACINE = Path(__file__).resolve().parent.parent
POLICES = {
    "L1": RACINE / "polices/typoroute/ttf/Typoroute2002-L1_100.ttf",
    "L2": RACINE / "polices/provisoires-iisr/IISR2002-L2-provisoire.ttf",
    "L4": RACINE / "polices/provisoires-iisr/IISR2002-L4-fonce-provisoire.ttf",
    "L4c": RACINE / "polices/provisoires-iisr/IISR2002-L4-clair-provisoire.ttf",
    "L5": RACINE / "polices/provisoires-iisr/IISR2002-L5-provisoire.ttf",
}


def _p(debut: int, fin: int) -> tuple[str, ...]:
    return tuple(f"path{n}" for n in range(debut, fin + 1))


ELEMENTS_A_RETIRER: dict[str, tuple[str, ...]] = {
    # Traits de sol et bouts de pied.
    "balises/J1.svg": ("path13", "path18"),
    "balises/J1_bis.svg": ("path14", "path17"),
    "balises/J3.svg": ("path13", "path18"),
    "balises/J11.svg": ("path13",),
    "balises/J12.svg": ("path13",),
    "balises/J13.svg": ("path13", "path26"),
    "balises/J7.svg": _p(13, 26),
    "balises/J14a.svg": ("defs13", "path13", "defs15", "path15"),
    "balises/J15b.svg": _p(13, 64),
    "balises/J16.svg": ("path13",),
    "direction/d/D44.svg": ("text31",),
    "direction/d/D45.svg": ("text33",),
    "direction/dp/Dp1a.svg": ("text42",),
    "direction/dp/Dp1b.svg": ("text41",),
    "direction/dp/Dp2a.svg": ("text24",),
    "direction/dp/Dp2b.svg": ("text24",),
    "ideogrammes/ID15a33.svg": ("text32",),
    "ideogrammes/ID15a39.svg": ("image13",),
    "localisation/e/E41-42-43-44-45.svg": (
        "text44", "text49", "text52", "text57", "text62", "text67", "text72",
    ),
    "localisation/e/E52c_ex1.svg": _p(55, 126) + (
        "text59", "text74", "text77", "text81", "text86", "text93", "text97", "text108",
        "text113", "text116", "text119", "text123", "text129",
    ),
    "localisation/e/E52c_ex2.svg": _p(57, 124) + (
        "text66", "text71", "text74", "text80", "text90", "text97", "text101", "text113",
        "text121", "text124",
    ),
    "panonceaux/m11/M11a.svg": ("text26",),
    "passages-niveau/G2.svg": ("text229", "path226"),
    "passages-niveau/G3.svg": ("text206", "path206"),
    "securite-routiere/SR4.svg": ("text30", "text37", "path23", "path24"),
    "services/CE29.svg": _p(23, 44),
    "symboles/su-se/SU1.svg": _p(43, 135) + (
        "text82", "text85", "text88", "text94", "text97", "text104", "text111", "text118",
        "text125", "text136",
    ),
    "symboles/su-se/SU3.svg": _p(30, 66) + ("text51", "text60"),
    "temporaire/k/K14.svg": ("image13", "path31"),
    "temporaire/k/K2_ex1.svg": ("text20", "text23"),
    "temporaire/kd/KS1.svg": ("path13",),
    "temporaire/km/KM.svg": _p(23, 27) + ("text33", "text36", "text82", "text85"),
    "temporaire/kr/KR41.svg": _p(26, 28),
}

# Interlettrage, en fraction de la hauteur de capitale. Les chasses de la L4 (tracés
# Cerema) se passent d'interlettrage ; les valeurs négatives tiennent la largeur
# d'origine sur les lignes serrées.
_E4, _E5 = 0.0, 0.05


def _t(police, texte, cap, ancre, x, base, couleur="#ffffff", espace=None):
    if espace is None:
        espace = {"L4": _E4, "L4c": _E4, "L5": _E5}.get(police, 0.0)
    return (police, texte, cap, ancre, x, base, couleur, espace)


def _sculpteur(dx: float, dy: float) -> dict[str, tuple]:
    return (
        _t("L5", "La Porte du Soleil", 960, "milieu", 6734 - dx, 1634 - dy, espace=0.0),
        _t("L5", "Avoscan", 1037, "milieu", 6734 - dx, 5700 - dy),
        _t("L5", "sculpteur :", 827, "debut", 850 - dx, 3860 - dy),
    )


_EXACT = "incluse"
# {fichier: {id du <text>: (lignes…) ou "incluse"}}
TEXTES: dict[str, dict[str, tuple | str]] = {
    "direction/d/D42B_ex2.svg": {"text22": _EXACT},
    "direction/d/D42B_ex3.svg": {"text22": _EXACT},
    "direction/d/D51cr_dc.svg": {
        "text59": (_t("L4", "aire de", 1160, "milieu", 8766, 4985),),
        "text56": (_t("L4", "La Fayette", 1160, "milieu", 8766, 6875),),
    },
    "direction/dc/Dc29_ex2_dc.svg": {
        "text82": (_t("L4", "piscine municipale", 340, "debut", 1840, 1730),),
    },
    "direction/dc/Dc43_ex2_dc.svg": {
        "text76": (_t("L4", "toilettes publiques", 430, "debut", 2200, 4745),),
    },
    "direction/dp/Dp1a.svg": {
        "text37": (_t("L1", "S.O.S.", 1050, "milieu", 4450, 1780, "#000000", -0.14),),
    },
    "direction/dp/Dp1b.svg": {
        "text27": (_t("L1", "S.O.S.", 1050, "milieu", 9650, 1780, "#000000", -0.14),),
    },
    "direction/dv/Dv61_ex1.svg": {
        "text38": (_t("L1", "BOBIGNY", 1950, "debut", 7700, 3260, "#35b135"),),
        "text35": (_t("L4c", "Parc de Sevran", 1950, "debut", 7700, 6278, "#35b135"),),
        "text41": (_t("L1", "12", 1950, "fin", 36367, 3260, "#35b135"),),
    },
    "direction/dv/Dv61_ex2.svg": {
        "text37": (_t("L1", "BOBIGNY", 1950, "debut", 1000, 3260, "#35b135"),),
        "text34": (_t("L4c", "Parc de Sevran", 1950, "debut", 1000, 6278, "#35b135"),),
        "text40": (_t("L1", "12", 1950, "fin", 31041, 3260, "#35b135"),),
    },
    "indication/C23.svg": {
        "text51": (
            _t("L4", "stationnement réglementé", 740, "milieu", 10015, 11480, espace=-0.064),
            _t("L4", "s’adresser à la mairie", 740, "milieu", 10015, 12720, espace=-0.046),
        ),
        "text54": (_t("L4", "commune", 740, "milieu", 10015, 2450, espace=-0.049),),
        "text59": (_t("L2", "FONTAINE-LA-RIVIÈRE", 780, "milieu", 10015, 4050),),
    },
    "localisation/e/E31a.svg": {
        "text46": (_t("L4", "Pont de pierres", 1240, "milieu", 7656, 5560),),
        "text50": (_t("L4", "LES SALINS", 1240, "milieu", 6519, 14790, espace=-0.023),),
        "text54": (_t("L4", "Forêt de", 1140, "debut", 1200, 17640),),
        "text57": (_t("L4", "Fontainebleau", 1140, "debut", 1200, 19540),),
        "text61": (_t("L4", "Vallée de", 1240, "debut", 5127, 9010),),
        "text64": (_t("L4", "Chaudefour", 1240, "debut", 5127, 10930),),
    },
    "localisation/e/E32.svg": {
        "text45": (_t("L5", "vous entrez sur", 729, "milieu", 7114, 10580),),
        "text48": (_t("L5", "La Méridienne", 729, "milieu", 7114, 11880),),
        "text54": (_t("L5", "bonne route", 729, "milieu", 8569, 14740),),
    },
    "localisation/e/E34A_dc.svg": {
        "text25": (_t("L4", "aire des Sapins", 1230, "milieu", 6420, 1700, espace=-0.095),),
    },
    "localisation/e/E34B_dc.svg": {
        "text27": (_t("L4", "aire des Sapins", 1230, "milieu", 6420, 3527, espace=-0.095),),
    },
    "localisation/e/E35A_dc.svg": {
        "text24": (_t("L4", "aire de", 1240, "milieu", 4836, 1950),),
        "text27": (_t("L4", "La Fayette", 1240, "milieu", 4836, 3960),),
    },
    "localisation/e/E35B_dc.svg": {
        "text25": (_t("L4", "aire de", 1240, "milieu", 4836, 3780),),
        "text28": (_t("L4", "La Fayette", 1240, "milieu", 4836, 5790),),
    },
    "localisation/e/E37a.svg": dict(zip(("text40", "text43", "text46"), ((l,) for l in _sculpteur(0, 0)))),
    "localisation/e/E37a_cd.svg": dict(
        zip(("text35", "text38", "text41"), ((l,) for l in _sculpteur(201, 129)))
    ),
    "localisation/e/E37b.svg": {
        "text32": (_t("L5", "Roy", 1037, "milieu", 3966, 4000),),
        "text35": (_t("L5", "sculpteur :", 827, "debut", 850, 1700),),
    },
    "localisation/e/E37b_cd.svg": {
        "text28": (_t("L5", "Roy", 1037, "milieu", 3777, 3838),),
        "text31": (_t("L5", "sculpteur :", 827, "debut", 661, 1538),),
    },
    "localisation/e/E52b_ex2.svg": {"text39": _EXACT, "text42": _EXACT},
    "localisation/e/e31a-ex6_dc.svg": {
        "text37": (_t("L4", "col de Diane", 1700, "milieu", 9550, 2900),),
        "text40": (_t("L4", "altitude 1041 m", 1220, "milieu", 9550, 5080),),
    },
    "panonceaux/m9/M9e.svg": {
        "text19": (_t("L1", "S.O.S.", 2000, "debut", 1000, 6250, "#000000", -0.14),),
    },
    "panonceaux/m9/M9f.svg": {
        "text19": (_t("L1", "S.O.S.", 1750, "debut", 3250, 6250, "#000000", -0.14),),
    },
    "services/SC8_19.svg": {
        "text21": (_t("L1", "19", 3950, "milieu", 5500, 8086),),
    },
}

# Tracés existants à remplir : {fichier: {id: couleur}}
REMPLISSAGES: dict[str, dict[str, str]] = {
    "balises/J1.svg": {"path17": "#c6cace"},
    "balises/J1_bis.svg": {"path16": "#c6cace"},
    "balises/J11.svg": {"path18": "#c6cace", "path21": "#c6cace"},
    "balises/J14a.svg": {"path16": "#009035"},
    "balises/J14b.svg": {f"path{n}": "#009035" for n in (14, 15, 16, 17, 18, 19, 26, 27, 28, 29, 30, 31)},
    "localisation/e/E34B_dc.svg": {"path22": "#ff0000"},
    "ideogrammes/ID21b.svg": {
        "path20": "#000000", "path22": "#000000", "path24": "#000000", "path26": "#000000",
        "path28": "#fefefe",
    },
}

NOTES: dict[str, str] = {
    "balises/J1.svg": "Bande rétroréfléchissante blanche légèrement grisée pour la distinguer du corps. Trait de sol retiré.",
    "balises/J1_bis.svg": "Bande rétroréfléchissante blanche légèrement grisée pour la distinguer du corps. Trait de sol retiré.",
    "balises/J3.svg": "Trait de sol retiré.",
    "balises/J12.svg": "Trait de sol retiré.",
    "balises/J13.svg": "Trait de sol retiré.",
    "balises/J11.svg": "Bandes rétroréfléchissantes blanches légèrement grisées pour les distinguer du corps. Trait de sol retiré.",
    "balises/J7.svg": "Manche à air redessinée en tronc de cône d'après l'annexe de l'arrêté du 24 novembre 1967.",
    "balises/J14a.svg": "Dégradé de vert de l'original remplacé par un vert uni.",
    "balises/J14b.svg": "Vert aligné sur celui des balises J12 et J14a.",
    "balises/J15b.svg": "Plot redessiné : retouches de l'original supprimées, socle complété.",
    "localisation/e/E34B_dc.svg": "Fond du cartouche N 89 remis en rouge d'après l'annexe de l'arrêté du 24 novembre 1967.",
    "ideogrammes/ID21b.svg": "Skieur rempli en noir d'après l'annexe de l'arrêté du 24 novembre 1967.",
    "services/CE29.svg": "Dessins superposés retirés ; version conforme à l'annexe de l'arrêté du 24 novembre 1967.",
    "temporaire/k/K14.svg": "Ruban torsadé, fourni en image, redessiné en vectoriel.",
}

# Ruban K14 : bords relevés sur l'image d'origine (1500 × 370 points).
_BORD_A = [(5, 296), (70, 294), (210, 275), (350, 243), (485, 213), (625, 193), (740, 189),
           (905, 181), (1045, 158), (1190, 120), (1325, 92), (1465, 78), (1495, 77)]
_BORD_B = [(8, 364), (145, 354), (290, 323), (430, 285), (570, 237), (740, 189), (850, 158),
           (985, 120), (1125, 74), (1262, 35), (1400, 10), (1495, 5)]
_BANDES = [((1, 2), (0, 1)), ((3, 4), (2, 3)), ((5, 6), (4, 5)),
           ((7, 8), (6, 7)), ((9, 10), (8, 9)), ((11, 12), (10, 11))]


def _courbe(points: list[tuple[float, float]], i: int, j: int) -> list[str]:
    """Segments cubiques (Catmull-Rom) du point i au point j (dans un sens ou dans l'autre)."""
    def pt(k: int) -> tuple[float, float]:
        return points[max(0, min(len(points) - 1, k))]

    sortie = []
    pas = 1 if j > i else -1
    for k in range(i, j, pas):
        a, b, c, d = pt(k - pas), pt(k), pt(k + pas), pt(k + 2 * pas)
        c1 = (b[0] + (c[0] - a[0]) / 6, b[1] + (c[1] - a[1]) / 6)
        c2 = (c[0] - (d[0] - b[0]) / 6, c[1] - (d[1] - b[1]) / 6)
        sortie.append("C " + " ".join(f"{x:.0f},{y:.0f}" for x, y in (c1, c2, c)))
    return sortie


def _ruban_k14() -> list[dict[str, str]]:
    a, b = ([(5208 + 7.056 * x, 13545 + 7.06 * y) for x, y in bord] for bord in (_BORD_A, _BORD_B))

    def bande(ia: int, ja: int, ib: int, jb: int) -> str:
        return " ".join([
            f"M {a[ia][0]:.0f},{a[ia][1]:.0f}", *_courbe(a, ia, ja),
            f"L {b[jb][0]:.0f},{b[jb][1]:.0f}", *_courbe(b, jb, ib), "Z",
        ])

    entier = bande(0, len(a) - 1, 0, len(b) - 1)
    return [
        {"fill": "#fefefe", "fill-rule": "nonzero", "stroke": "none", "d": entier},
        *({"fill": "#ff0000", "stroke": "none", "d": bande(*ba, *bb)} for ba, bb in _BANDES),
        {"fill": "none", "stroke": "#1b1918", "stroke-width": "28", "d": entier},
    ]


def _manche_j7() -> list[dict[str, str]]:
    """Six sections de la manche (haut, bas, bombé), relevées sur la figure officielle."""
    def pt(x: float, y: float) -> str:
        return f"{3000 + 30 * (x - 110):.0f},{7603 + 30 * (y - 105):.0f}"

    hauts = [(262 + 78 * i, 105 + 26 * i) for i in range(6)]
    bas = [(250 + 79 * i, 327 + 10 * i) for i in range(6)]
    bombes = [79 - 8.8 * i for i in range(6)]

    def descente(i: int, sens: int = -1) -> str:
        (xh, yh), (xb, yb), b = hauts[i], bas[i], sens * bombes[i] * 4 / 3
        return f"C {pt(xh + b, yh)} {pt(xb + b, yb)} {pt(xb, yb)}"

    def montee(i: int) -> str:
        (xh, yh), (xb, yb), b = hauts[i], bas[i], -bombes[i] * 4 / 3
        return f"C {pt(xb + b, yb)} {pt(xh + b, yh)} {pt(xh, yh)}"

    noir = {"fill": "#1b1918", "stroke": "none"}
    trait = {"fill": "none", "stroke": "#1b1918", "stroke-width": "28"}
    hauban = {"fill": "none", "stroke": "#1b1918", "stroke-width": "110"}
    contour = f"M {pt(*hauts[0])} L {pt(*hauts[5])} {descente(5, 1)} L {pt(*bas[0])} {montee(0)} Z"
    return [
        {**noir, "d": f"M {pt(110, 197)} L {pt(128, 197)} {pt(128, 551)} {pt(110, 551)} Z"},
        {"fill": "#ffffff", "stroke": "none",
         "d": f"M {pt(110, 210)} L {pt(128, 210)} {pt(128, 214)} {pt(110, 214)} Z"},
        {**hauban, "d": f"M {pt(228, 130)} L {pt(129, 212)} {pt(228, 306)}"},
        {"fill": "#fefefe", "stroke": "none", "d": contour},
        *({"fill": "#e30016", "stroke": "none",
           "d": f"M {pt(*hauts[i])} L {pt(*hauts[i + 1])} {descente(i + 1)} L {pt(*bas[i])} {montee(i)} Z"}
          for i in (0, 2, 4)),
        {**trait, "d": contour},
    ]


def _plot_j15b() -> list[dict[str, str]]:
    trait = {"stroke": "#1b1918", "stroke-width": "40"}
    return [
        {"fill": "#b2b2b2", **trait,
         "d": "M 2089,7406 V 9606 A 8475,2125 0 0 0 19039,9606 V 7406 Z"},
        {"fill": "#cccccc", **trait,
         "d": "M 2089,7406 A 8475,2125 0 0 1 19039,7406 A 8475,2125 0 0 1 2089,7406 Z"},
        {"fill": "#ffffff", "stroke": "#1b1918", "stroke-width": "70",
         "d": "M 5655,7356 C 6361,5237 8340,3882 10564,3882 C 12788,3882 14767,5237 15473,7356 "
              "C 14790,8566 6338,8566 5655,7356 Z"},
    ]


# {fichier: (identifiant remplacé, fonction de dessin)}
DESSINS = {
    "temporaire/k/K14.svg": ("image13", _ruban_k14),
    "balises/J7.svg": ("path13", _manche_j7),
    "balises/J15b.svg": ("path13", _plot_j15b),
}

FICHIERS = set(ELEMENTS_A_RETIRER) | set(TEXTES) | set(REMPLISSAGES) | set(DESSINS)
PREFIXE_AJOUT = "correction-"


def note(cle: str) -> str:
    """Note de catalogue décrivant les corrections déclarées pour `cle` (vide si aucune)."""
    morceaux = []
    if cle in NOTES:
        morceaux.append(NOTES[cle])
    elif cle in ELEMENTS_A_RETIRER:
        morceaux.append("Cotes, légendes ou débris de l'original retirés.")
    if cle in TEXTES:
        exact = all(v == _EXACT for v in TEXTES[cle].values())
        morceaux.append(
            "Textes convertis en tracés avec la police incluse dans l'original."
            if exact else
            "Textes recomposés en tracés avec les polices du dépôt (police d'origine absente)."
        )
    return " ".join(morceaux)


def _texte_police(ligne: tuple) -> tuple[str, float, float, str]:
    """Retourne (d, xmin, xmax, couleur) d'une ligne, ligne de base à l'origine."""
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.svgPathPen import SVGPathPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.ttLib import TTFont

    police, texte, cap, _, _, _, couleur, espace = ligne
    font = _CACHE.setdefault(police, None) or TTFont(POLICES[police])
    _CACHE[police] = font
    glyphes, cmap = font.getGlyphSet(), font.getBestCmap()
    z = cap / font["OS/2"].sCapHeight
    trace, bornes = SVGPathPen(glyphes, ntos=lambda v: f"{v:.0f}"), BoundsPen(glyphes)
    x = 0.0
    for c in texte:
        if ord(c) not in cmap:
            raise RuntimeError(f"Caractère {c!r} absent de {POLICES[police].name}")
        nom = cmap[ord(c)]
        for pen in (trace, bornes):
            glyphes[nom].draw(TransformPen(pen, (z, 0, 0, -z, x, 0)))
        x += glyphes[nom].width * z + espace * cap
    return trace.getCommands(), bornes.bounds[0], bornes.bounds[2], couleur


_CACHE: dict = {}


def _texte_inclus(root: ET.Element, texte: ET.Element) -> list[dict[str, str]]:
    """Trace un <text> avec les glyphes <font> du fichier, aux positions d'origine."""
    def nom_police(v: str) -> str:
        return re.sub(r"\s*embedded", "", v.split(",")[0].strip(" '\"")).lower()

    polices = {}
    for f in root.iter(f"{NS}font"):
        face = f.find(f"{NS}font-face")
        polices[nom_police(face.get("font-family"))] = (
            float(face.get("units-per-em")),
            {g.get("unicode"): (float(g.get("horiz-adv-x")), g.get("d")) for g in f.iter(f"{NS}glyph")},
        )
    sortie, etat = [], {"x": 0.0, "y": 0.0}

    def parcourir(e: ET.Element, famille: str, taille: float, fill: str) -> None:
        famille = e.get("font-family", famille)
        taille = float(e.get("font-size", f"{taille}px").removesuffix("px"))
        fill = e.get("fill", fill)
        if e.get("x"):
            etat.update(x=float(e.get("x")), y=float(e.get("y")))
        for c in (e.text or "") if e.tag == f"{NS}tspan" else "":
            cadratin, glyphes = polices[nom_police(famille)]
            avance, d = glyphes[c]
            z = taille / cadratin
            if d:
                sortie.append({
                    "fill": fill, "stroke": "none", "d": " ".join(d.split()),
                    "transform": f"translate({etat['x']:.0f},{etat['y']:.0f}) scale({z:.5f},{-z:.5f})",
                })
            etat["x"] += avance * z
        for enfant in e:
            parcourir(enfant, famille, taille, fill)

    parcourir(texte, "", 0.0, "#000000")
    return sortie


def appliquer(root: ET.Element, cle: str) -> Counter:
    """Applique les corrections de `cle` ; retourne la variation du nombre de primitives par balise.

    Sans effet sur un fichier déjà corrigé.
    """
    delta: Counter = Counter()
    if cle not in FICHIERS:
        return delta
    par_id = {e.get("id"): e for e in root.iter() if e.get("id")}
    parents = {enfant: parent for parent in root.iter() for enfant in parent}
    presents = [i for i in ELEMENTS_A_RETIRER.get(cle, ()) if i in par_id]
    textes = {i: v for i, v in TEXTES.get(cle, {}).items()}
    if not presents and not any(i in par_id for i in textes) and cle not in REMPLISSAGES:
        return delta

    def ajouter(attributs: list[dict[str, str]], parent: ET.Element, rang: int, base: str) -> None:
        for n, att in enumerate(attributs):
            chemin = ET.Element(f"{NS}path", {**att, "id": f"{PREFIXE_AJOUT}{base}-{n + 1}"})
            parent.insert(rang + n, chemin)
            delta["path"] += 1

    if not any(i in par_id for i in textes):
        textes = {}  # fichier déjà corrigé
    for ident, lignes in textes.items():
        if ident not in par_id:
            raise RuntimeError(f"{ident} introuvable dans {cle}")
        texte = par_id[ident]
        parent = parents[texte]
        if lignes == _EXACT:
            traces = _texte_inclus(root, texte)
        else:
            m = re.fullmatch(r"translate\((-?[\d.]+)[ ,]+(-?[\d.]+)\)", parent.get("transform", ""))
            if not m:
                raise RuntimeError(f"Groupe parent de {ident} sans translation simple dans {cle}")
            dx, dy = float(m[1]), float(m[2])
            traces = []
            for ligne in lignes:
                d, gauche, droite, couleur = _texte_police(ligne)
                ancre, x, base = ligne[3:6]
                x -= {"debut": gauche, "fin": droite, "milieu": (gauche + droite) / 2}[ancre]
                traces.append({
                    "fill": couleur, "stroke": "none", "d": d,
                    "transform": f"translate({x - dx:.0f},{base - dy:.0f})",
                })
        rang = list(parent).index(texte)
        parent.remove(texte)
        delta["text"] -= 1
        ajouter(traces, parent, rang, ident)

    for ident in presents:
        elem = par_id[ident]
        parent = parents[elem]
        rang = list(parent).index(elem)
        parent.remove(elem)
        if elem.tag != f"{NS}defs":  # les définitions ne sont pas des primitives
            delta[elem.tag.removeprefix(NS)] -= 1
        if cle in DESSINS and ident == DESSINS[cle][0]:
            ajouter(DESSINS[cle][1](), parent, rang, "dessin")

    for ident, couleur in REMPLISSAGES.get(cle, {}).items():
        par_id[ident].set("fill", couleur)

    # Polices incluses devenues inutiles.
    if not any(e.tag == f"{NS}text" for e in root.iter()):
        for parent in list(root.iter()):
            for f in [e for e in parent if e.tag == f"{NS}font"]:
                parent.remove(f)
        for d in [e for e in root if e.tag == f"{NS}defs" and len(e) == 0]:
            root.remove(d)
    return Counter({k: v for k, v in delta.items() if v})
