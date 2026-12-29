# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Corrections déclarées des signaux Cerema, appliquées par `nettoyer-svg.py`.

Corrections toutes décrites par les tables ci-dessous :
- `ELEMENTS_A_RETIRER` : cotes, légendes, débris et dessins superposés ;
- `TEXTES` : `<text>` convertis en tracés (police incluse dans le fichier d'origine quand elle
  est exacte, sinon Typoroute L1 ou polices provisoires IISR 2002 du dépôt) ;
- `REMPLISSAGES`, `DESSINS`, `FACES_A_COMPLETER` et `DEPLACEMENTS` : dessins défectueux repris
  d'après l'annexe de l'arrêté de 1967 ou l'IISR ;
- `DECOUPES` : planches de deux signaux (panonceaux M3, balises J6) séparées en un fichier par signal ;
- `ECHELLES` : `width` / `height` ramenées au 1:5 (`viewBox` et tracés inchangés).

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
    # Trait de sol et balise de l'autre côté (voir DECOUPES).
    "balises/J6-d.svg": _p(13, 18),
    "balises/J6-g.svg": ("path13",) + _p(18, 22),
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
    # Planches de deux panonceaux (voir DECOUPES) : chaque fichier ne garde que le sien.
    "panonceaux/m3/M3a1.svg": _p(14, 16),
    "panonceaux/m3/M3a1_350x350.svg": _p(17, 19),
    "panonceaux/m3/M3a2.svg": _p(14, 16),
    "panonceaux/m3/M3a2_350x350.svg": ("complement-blanc-1", "path17", "path18"),
    "panonceaux/m3/M3b1.svg": _p(14, 16),
    "panonceaux/m3/M3b1_500x200.svg": ("complement-blanc-1", "path17", "path18"),
    "panonceaux/m3/M3b2.svg": _p(14, 16),
    "panonceaux/m3/M3b2_500x200.svg": ("complement-blanc-1", "path17", "path18"),
    "passages-niveau/G2.svg": ("text229", "path226"),
    "passages-niveau/G3.svg": ("text206", "path206"),
    # Barre du C114, chiffres du C25a et « vidéosurveillance » des SR4 (voir DESSINS).
    "indication/C114.svg": ("path16",),
    "indication/C25a.svg": ("path40",),
    "securite-routiere/SR4.svg": ("text30", "text37", "path23", "path24", "path53", "path54", "path42", "path43"),
    "securite-routiere/SR4_ex1_dc.svg": ("path19", "path20"),
    "securite-routiere/SR4_ex2_dc.svg": ("path19", "path20"),
    "services/CE29.svg": _p(23, 44),
    "symboles/su-se/SU1.svg": _p(43, 135) + (
        "text82", "text85", "text88", "text94", "text97", "text104", "text111", "text118",
        "text125", "text136",
    ),
    "symboles/su-se/SU3.svg": _p(30, 66) + ("text51", "text60"),
    # Tout le dessin d'origine, et le premier redessin (« correction-dessin-N »).
    "temporaire/k/K14.svg": ("image13",) + _p(15, 31)
                            + tuple(f"correction-dessin-{n}" for n in range(1, 9)),
    "temporaire/k/K2_ex1.svg": ("text20", "text23"),
    "temporaire/kd/KD22a.svg": _p(13, 20),
    "temporaire/kd/KD22a_1.svg": _p(13, 20),
    # Tout le dessin d'origine, remplacé par le panneau « Dév.2 » (voir DESSINS).
    "temporaire/kd/KD22a_2.svg": (
        "path13", "path14", "path15", "path16", "path17", "path18", "path19", "path21",
        "path22", "path24", "path25", "path27", "path28", "path29", "path31", "path32",
        "path33", "path34", "path39", "path40", "path41", "path42", "path44", "path45",
        "path46", "path48", "path49", "path51", "path52", "path54", "path55", "path56",
        "path58", "path59", "path60", "path61",
    ),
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
    "localisation/e/E38.svg": {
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
    "temporaire/k/K16.svg": {f"path{n}": "#ffec00" for n in (102, 109, 116, 123)},
    # Flèches réduites à leur contour.
    "panonceaux/m3/M3a2.svg": {"path17": "#000000"},
    "panonceaux/m3/M3b1.svg": {"path18": "#000000"},
    "panonceaux/m3/M3b2.svg": {"path18": "#000000"},
}

# Tracés pleins dont la face a été coupée ; le contour (identifiant + 2) reprend le même tracé.
FACES_A_COMPLETER: dict[str, tuple[int, ...]] = {
    "temporaire/k/K16.svg": (
        13, 29, 43, 57, 72, 88, 102, 116, 131, 147, 161, 175,  # séparateurs colorés
        196, 204, 210, 218,  # séparateurs gris
    ),
}

# Tracés à déplacer : {fichier: {transform: identifiants}} (identifiants absents ignorés).
DEPLACEMENTS: dict[str, dict[str, tuple[str, ...]]] = {
    # Blocs et traits des 2e et 3e rangées tombés sur la première.
    "temporaire/k/K16.svg": {
        "translate(-2,12827)": _p(72, 87) + _p(97, 100) + _p(111, 114) + _p(125, 128),
        "translate(-2,6048)": _p(131, 146) + _p(156, 159) + _p(170, 173) + _p(184, 187),
    },
}

# Fichiers du Cerema réunissant deux signaux : {fichier ajouté: fichier tiré directement de l'original}.
DECOUPES: dict[str, str] = {
    f"panonceaux/m3/{nom}_{format_}.svg": f"panonceaux/m3/{nom}.svg"
    for nom, format_ in (("M3a1", "350x350"), ("M3a2", "350x350"), ("M3b1", "500x200"), ("M3b2", "500x200"))
} | {"balises/J6-g.svg": "balises/J6-d.svg"}


def _echelle(denominateur: int, dossier: str, *noms: str) -> dict[str, int]:
    return {f"{dossier}/{nom}.svg": denominateur for nom in noms}


# Fichiers dont les `width` / `height` d'origine ne sont pas au 1:5 : {fichier: dénominateur d'origine}.
# Preuve : cotes de l'IISR (1re partie, art. 5-3, 9-1 et 9-2 ; 8e partie, annexes II, III et V).
# Les bornes et plaquettes E52 à E54, sans cote réglementaire, suivent les formats des fabricants.
ECHELLES: dict[str, int] = {
    **_echelle(10, "balises", "J1", "J1_bis", "J3", "J4-d", "J4-g", "J4ex2", "J6-d", "J6-g", "J10-d", "J10-g", "J11", "J12",
               "J13"),
    **_echelle(10, "indication", "C14_ex1", "C14_ex2", "C14_ex3", "C14_ex4"),
    **_echelle(20, "indication", "C25a", "C25b"),
    **_echelle(10, "intersections-priorite", "AB5"),
    **_echelle(10, "localisation/e", "E52a_ex1", "E52a_ex2", "E52a_ex3", "E52b_ex2", "E52c_ex1", "E52c_ex2",
               "E53a_ex1", "E53a_ex2", "E53b_ex1", "E53b_ex2", "E53c_ex1", "E53c_ex2", "E54a_ex", "E54b_ex1",
               "E54b_ex2", "E54c_ex"),
    **_echelle(10, "panonceaux/m3", "M3a1", "M3a1_350x350", "M3a2", "M3a2_350x350", "M3b1", "M3b1_500x200",
               "M3b2", "M3b2_500x200", "M3b3", "M3b4"),
    **_echelle(10, "panonceaux/m4", "M4g", "M4y"),
    **_echelle(10, "panonceaux/m7", "M7_ex1", "M7_ex2", "M7_ex3"),
    **_echelle(10, "panonceaux/m9", "M9g", "M9zG2", "M9zex1cdr"),
    **_echelle(10, "panonceaux/m10", "M10a_ex2", "M10z"),
    **_echelle(15, "securite-routiere", "SR3_18_12", "SR3_24_16", "SR3_36_24"),
    **_echelle(10, "securite-routiere", "SR3d", "SR3e"),
    **_echelle(10, "temporaire/k", "K1", "K2_ex1", "K2_ex2", "K5A", "K5B", "K5D", "K5c"),
    **_echelle(20, "temporaire/k", "K8"),
    **_echelle(10, "temporaire/kc", "KC1_ex1", "KC1_ex2", "KC1_ex3"),
    **_echelle(20, "temporaire/kd", "KD8_ex1", "KD8_ex2", "KD8_ex3", "KD8_ex4", "KD8_ex5", "KD8_ex6"),
    **_echelle(10, "temporaire/kd", "KD9_ex4", "KD10_a_dc", "KD10_ex1", "KD10_ex2", "KD10_ex3", "KD10b_ex1",
               "KD10b_ex2", "KD21a", "KD21b", "KD22a", "KD22a_1", "KD22a_2", "KD22b", "KD22b_2", "KD42a",
               "KD42a_ex1", "KD42a_ex2", "KD42b", "KD42c", "KD42d", "KD42e", "KD43a", "KD43a_ex1", "KD43a_ex2",
               "KD43b", "KD43c", "KD43d", "KD69a"),
}

_FORMATS_M3 = {"M3a1": ("700 × 350", "350 × 350"), "M3a2": ("700 × 350", "350 × 350"),
               "M3b1": ("700 × 200", "500 × 200"), "M3b2": ("700 × 200", "500 × 200")}

NOTES: dict[str, str] = {
    **{
        f"panonceaux/m3/{nom}{suffixe}.svg":
            f"Panonceau de {format_} mm, séparé de la planche de deux panonceaux du Cerema."
        for nom, formats in _FORMATS_M3.items()
        for suffixe, format_ in (("", formats[0]), ("_" + formats[1].replace(" × ", "x"), formats[1]))
    },
    **{
        f"panonceaux/m3/{nom}.svg":
            f"Panonceau de {_FORMATS_M3[nom][0]} mm, séparé de la planche de deux panonceaux du Cerema. "
            "Flèche vide dans l'original, remplie d'après l'annexe de l'arrêté."
        for nom in ("M3a2", "M3b1", "M3b2")
    },
    "balises/J1.svg": "Bande rétroréfléchissante blanche légèrement grisée pour la distinguer du corps. Trait de sol retiré.",
    "balises/J1_bis.svg": "Bande rétroréfléchissante blanche légèrement grisée pour la distinguer du corps. Trait de sol retiré.",
    "balises/J3.svg": "Trait de sol retiré.",
    "balises/J6-d.svg": "Balise du côté droit de la route, séparée de la planche des deux côtés du Cerema. Trait de sol retiré.",
    "balises/J6-g.svg": "Balise du côté gauche de la route, séparée de la planche des deux côtés du Cerema. Trait de sol retiré.",
    "balises/J12.svg": "Trait de sol retiré.",
    "balises/J13.svg": "Trait de sol retiré.",
    "balises/J11.svg": "Bandes rétroréfléchissantes blanches légèrement grisées pour les distinguer du corps. Trait de sol retiré.",
    "balises/J7.svg": "Manche à air redessinée en tronc de cône d'après l'annexe de l'arrêté du 24 novembre 1967.",
    "balises/J14a.svg": "Dégradé de vert de l'original remplacé par un vert uni.",
    "balises/J14b.svg": "Vert aligné sur celui des balises J12 et J14a.",
    "balises/J15b.svg": "Plot redessiné : retouches de l'original supprimées, socle complété.",
    "localisation/e/E34B_dc.svg": "Fond du cartouche N 89 remis en rouge d'après l'annexe de l'arrêté du 24 novembre 1967.",
    "ideogrammes/ID21b.svg": "Skieur rempli en noir d'après l'annexe de l'arrêté du 24 novembre 1967.",
    "temporaire/k/K16.svg": "Faces des séparateurs complétées, rangées superposées remises en place, "
                            "troisième rangée en rouge et jaune (orange-rouge non admis).",
    "temporaire/kd/KD22a.svg": "Panneaux superposés : seul « Déviation » (exemple 1) est conservé.",
    "temporaire/kd/KD22a_1.svg": "Panneaux superposés : seul « Déviation » (exemple 1) est conservé.",
    "temporaire/kd/KD22a_2.svg": "Dessin remplacé par le panneau « Dév.2 » (exemple 2, symbole KS1).",
    "indication/C114.svg": "Vélo absent de l'original, repris du C113.",
    "indication/C25a.svg": "Limitation à 80 km/h hors agglomération (90 dans l'original), d'après l'annexe modifiée "
                           "par l'arrêté du 12 décembre 2018.",
    "localisation/e/E32.svg": "Fichier E31b du Cerema, ancien code du panneau.",
    "localisation/e/E38.svg": "Fichier E32 du Cerema, ancien code du panneau.",
    **dict.fromkeys(
        ("securite-routiere/SR4.svg", "securite-routiere/SR4_ex1_dc.svg", "securite-routiere/SR4_ex2_dc.svg"),
        "« vidéosurveillance » remplacé par « vidéoprotection » d'après l'annexe de l'arrêté du 24 novembre 1967.",
    ),
    "services/CE29.svg": "Dessins superposés retirés ; version conforme à l'annexe de l'arrêté du 24 novembre 1967.",
    "temporaire/k/K14.svg": "Rubans redessinés à plat ; l'IISR (8e partie, annexe II) ne montre des rubans "
                            "torsadés qu'à titre d'exemple.",
}

def _ancien(actuel: str) -> str:
    return f"Ancien code ; aujourd'hui {actuel}."


_SANS_FIGURE = "Sans figure dans l'annexe de l'arrêté du 24 novembre 1967 (version de septembre 2025)."
_D31B = "Ancien modèle à flèche montante ; aujourd'hui D31e (sortie non numérotée), à flèche oblique vers le bas."
_M11B = _ancien("M11b1 (période) ou M11b2 (aire piétonne ou zone)")

# Fichiers du Cerema dont le code ou le dessin n'est plus celui des textes en vigueur ; notes de catalogue seulement.
STATUTS: dict[str, str] = {
    "danger/A9.svg": _ancien("A9b"),
    "direction/d/D31B_ex1.svg": _D31B,
    "direction/d/D31B_ex2.svg": _D31B,
    "direction/d/D64.svg": _SANS_FIGURE,
    "ideogrammes/ID15a47.svg": "Dessin de l'IISR (5e partie, version du 5 septembre 2025, p. 95) ; l'annexe de l'arrêté "
                               "du 24 novembre 1967 (septembre 2025, p. 51 du PDF) en montre un autre (falaise, arbre et chemin).",
    "indication/C60.svg": _ancien("D47a"),
    "indication/C61.svg": _ancien("D47b"),
    "indication/C63.svg": _ancien("D47c"),
    "indication/C64d_ex1.svg": "Ancien symbole du télépéage ; le symbole actuel est celui de C64d_ex2.",
    "indication/C7.svg": _SANS_FIGURE,
    "localisation/e/E35A.svg": _ancien("E34c"),
    "localisation/e/E35A_dc.svg": _ancien("E34c"),
    "localisation/e/E35B.svg": _ancien("E34d"),
    "localisation/e/E35B_dc.svg": _ancien("E34d"),
    "panonceaux/m10/M10BL.svg": "Autre fichier du M10b (même dessin, plus grand).",
    "panonceaux/m11/M11b.svg": _M11B,
    "panonceaux/m11/M11b_ex1.svg": _M11B,
    "panonceaux/m11/M11b_ex1_dc.svg": _M11B,
    "panonceaux/m11/M11b_ex2.svg": _M11B,
    "panonceaux/m11/M11b_ex2_dc.svg": _M11B,
    "panonceaux/m9/M9zG2.svg": "Exemple de M9z, figuré à l'annexe de l'arrêté du 24 novembre 1967.",
    "panonceaux/m9/M9zex1cdr.svg": "Exemple de M9z, figuré à l'annexe de l'arrêté du 24 novembre 1967.",
    "panonceaux/m9/M9g.svg": _SANS_FIGURE,
    "securite-routiere/SR3_18_12.svg": _ancien("SR3a"),
    "securite-routiere/SR3_24_16.svg": _ancien("SR3a"),
    "securite-routiere/SR3_36_24.svg": _ancien("SR3a"),
    "temporaire/kx/KX50.svg": _ancien("KXC50"),
}


def _rubans_k14() -> list[dict[str, str]]:
    """Deux rubans à plat, à bandes obliques à 45° de largeurs égales."""
    gauche, haut, longueur, hauteur, ecart, bandes = 4724, 4709, 10784, 488, 976, 11
    largeur = longueur / bandes

    def couper(points: list, borne: float, sens: int) -> list:
        """Garde la partie du polygone située du côté `sens` de la verticale x = borne."""
        sortie = []
        for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
            dedans1, dedans2 = (x1 - borne) * sens >= 0, (x2 - borne) * sens >= 0
            if dedans1:
                sortie.append((x1, y1))
            if dedans1 != dedans2:
                sortie.append((borne, y1 + (y2 - y1) * (borne - x1) / (x2 - x1)))
        return sortie

    def chemin(points: list) -> str:
        return "M " + " L ".join(f"{x:.0f},{y:.0f}" for x, y in points) + " Z"

    traces = []
    for y, fond in ((haut, "#fefefe"), (haut + hauteur + ecart, "#ffff00")):
        bas, droite = y + hauteur, gauche + longueur
        cadre = chemin([(gauche, y), (droite, y), (droite, bas), (gauche, bas)])
        traces.append({"fill": fond, "stroke": "none", "d": cadre})
        for k in range(-1, bandes, 2):  # une bande sur deux en rouge
            x = gauche + k * largeur
            bande = [(x, bas), (x + largeur, bas), (x + largeur + hauteur, y), (x + hauteur, y)]
            bande = couper(couper(bande, gauche, 1), droite, -1)
            traces.append({"fill": "#ff0000", "stroke": "none", "d": chemin(bande)})
        traces.append({"fill": "none", "stroke": "#1b1918", "stroke-width": "28", "d": cadre})
    return traces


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


# Panneau « Dév.2 », repris à l'identique du fichier KD22a d'origine : (couleur, tracé).
_TRACES_DEV2 = (
    ("#1b1918",
     "m 5326,14638 c -219,-4 -426,-197 -426,-398 l 1,-3201 c 0,-165 177,-402 396,-402 l 10039,1 c 90,0 179,30 249,81 l 2055,1579 c 231,178 212,515 26,658 l -2074,1592 c -65,49 -153,88 -226,88 z"),
    ("#ffec00",
     "m 5345,14421 c -147,0 -227,-105 -228,-213 -1,-107 -4,-3062 -3,-3157 3,-94 101,-198 208,-198 108,0 9962,0 10019,0 57,0 110,31 127,51 l 1457,1731 -1414,1687 c -36,47 -101,100 -165,100 z"),
    ("#1b1918",
     "m 5787,11543 v 2188 h 6876 v -2188 z"),
    ("#ffec00",
     "m 10884,13446 43,-262 c 101,-66 199,-137 296,-212 96,-75 187,-155 275,-240 84,-78 157,-166 219,-263 31,-51 56,-106 75,-165 5,-18 7,-36 6,-54 -2,-18 -6,-36 -14,-54 -10,-24 -23,-45 -41,-63 -19,-19 -40,-33 -64,-43 -26,-10 -54,-16 -83,-17 -29,-1 -57,3 -85,13 -17,6 -32,13 -46,22 -14,10 -26,20 -36,32 -11,12 -20,26 -27,41 -7,15 -12,31 -14,47 l -290,-3 c 1,-27 5,-53 12,-79 7,-26 16,-51 28,-74 12,-23 27,-45 44,-65 18,-20 37,-38 58,-55 28,-24 59,-44 92,-61 34,-17 68,-30 103,-39 49,-13 99,-20 150,-22 52,-1 102,2 153,10 35,8 71,18 105,32 34,13 66,30 96,50 35,24 63,53 88,89 23,35 39,73 47,115 6,37 8,73 6,110 -2,36 -8,72 -20,108 -11,43 -27,84 -48,124 -21,39 -45,76 -73,110 -45,54 -92,108 -141,160 -51,52 -102,102 -155,149 -63,59 -129,114 -198,166 -70,52 -142,101 -216,145 h 688 l -44,248 z"),
    ("#ffec00",
     "m 10268,13427 47,-243 219,1 -52,242 z"),
    ("#ffec00",
     "m 9314,13429 -101,-1127 h 217 l 62,924 395,-924 h 236 l -533,1127 z"),
    ("#ffec00",
     "m 6648,13161 h 267 c 28,-1 54,-6 80,-15 26,-9 50,-22 72,-39 25,-19 48,-39 68,-62 21,-23 38,-48 53,-76 40,-70 69,-144 88,-221 18,-65 31,-132 40,-199 8,-66 12,-133 11,-200 0,-26 -3,-52 -10,-78 -7,-26 -18,-50 -33,-72 -8,-13 -17,-26 -28,-37 -10,-11 -22,-21 -35,-28 -13,-7 -27,-14 -42,-18 -15,-4 -30,-6 -46,-4 h -294 z m 0,0 z m -328,275 293,-1597 h 520 c 40,0 80,5 118,16 40,11 76,27 110,47 34,20 65,44 93,72 28,28 52,60 72,95 23,43 41,89 53,136 13,47 19,94 19,143 1,78 -3,156 -13,235 -10,80 -25,157 -45,232 -12,50 -27,99 -47,146 -19,48 -40,95 -64,140 -23,41 -51,80 -83,117 -31,36 -66,69 -106,99 -22,19 -46,35 -71,48 -26,14 -52,26 -80,36 -28,10 -56,17 -85,22 -28,5 -57,7 -87,7 z"),
    ("#ffec00",
     "m 8310,12208 197,-355 h 260 l -308,355 z m 0,0 z m 244,518 c 4,-23 5,-48 5,-74 0,-11 0,-22 1,-35 1,-12 1,-24 1,-37 0,-10 -2,-23 -7,-40 -4,-8 -9,-19 -17,-34 -7,-11 -17,-20 -28,-28 -6,-4 -17,-11 -35,-18 -20,-5 -34,-8 -44,-8 -17,0 -32,2 -44,6 -17,5 -31,11 -43,17 -5,2 -17,12 -35,28 -15,15 -26,31 -34,46 -6,10 -14,26 -24,48 -11,25 -19,47 -25,68 -10,30 -18,53 -23,69 z m 0,0 z m -74,329 h 271 c -8,22 -13,39 -17,51 -3,9 -7,17 -10,26 -3,9 -6,17 -8,24 -16,40 -36,73 -58,100 -21,28 -47,54 -80,78 -36,28 -73,50 -111,65 -46,17 -87,26 -124,29 -40,3 -82,1 -126,-3 -44,-8 -87,-21 -127,-39 -17,-7 -33,-17 -48,-32 -18,-12 -31,-26 -38,-42 -16,-20 -31,-44 -45,-71 -15,-34 -25,-60 -30,-77 -8,-29 -13,-54 -14,-78 -3,-23 -3,-52 -2,-82 4,-78 14,-150 29,-217 16,-73 39,-142 67,-209 16,-42 41,-83 74,-124 32,-37 69,-68 108,-94 41,-27 84,-46 130,-57 43,-12 92,-19 146,-19 14,3 27,4 39,4 6,1 12,2 18,3 6,1 13,1 21,1 25,5 52,12 76,22 25,12 47,26 67,41 19,16 35,30 46,44 9,11 20,29 35,53 9,20 16,39 22,58 6,19 11,40 13,65 4,59 4,118 0,177 -3,59 -11,119 -22,178 l -620,5 c -1,9 -2,17 -3,24 -1,8 -1,15 -1,21 0,7 0,14 -1,22 -1,7 -1,14 -1,22 0,17 1,40 4,69 4,23 9,45 17,67 1,14 7,27 20,41 8,13 21,24 37,31 12,9 27,14 46,15 12,4 29,3 48,-2 16,-6 31,-14 45,-24 17,-12 32,-28 46,-46 12,-15 24,-35 35,-59 3,-6 8,-17 13,-32 1,-3 5,-14 13,-29 z"),
)


def _dev2_kd22a() -> list[dict[str, str]]:
    # Écart entre les translations de groupe des deux fichiers d'origine.
    return [{"fill": fill, "stroke": "none", "d": d, "transform": "translate(1641,-1261)"}
            for fill, d in _TRACES_DEV2]


def _velo_c114() -> list[dict[str, str]]:
    """Vélo du C113 (même repère) sous la barre rouge d'origine."""
    velo = next(e for e in ET.parse(RACINE / "signaux/indication/C113.svg").iter() if e.get("id") == "path16")
    barre = ("m 3816,19115 11301,-11306 907,1 c 111,0 190,90 194,198 l -2,903 -11299,11302 h -912 "
             "c -102,-6 -190,-90 -190,-194 z")
    return [{"fill": "#fefefe", "stroke": "none", "d": velo.get("d")},
            {"fill": "#ff0000", "stroke": "none", "d": barre}]


def _ligne(police: str, texte: str, cap: float, milieu: float, base: float, couleur: str, espace: float) -> dict[str, str]:
    """Ligne centrée sur `milieu`, dans le repère du groupe."""
    d, gauche, droite, _ = _texte_police(_t(police, texte, cap, "milieu", 0, 0, couleur, espace))
    return {"fill": couleur, "stroke": "none", "d": d,
            "transform": f"translate({milieu - (gauche + droite) / 2:.0f},{base:.0f})"}


def _chiffres_c25a() -> list[dict[str, str]]:
    return [_ligne("L1", "80", 960, 8622, 15373, "#000000", -0.14)]


# Milieu et ligne de base de « vidéosurveillance » dans les deux exemples du SR4.
_SR4_AUTOROUTE, _SR4_TUNNEL = (10225, 16760), (10225, 22375)


def _videoprotection(*places: tuple[int, int]) -> list[dict[str, str]]:
    return [_ligne("L4", "vidéoprotection", 376, x, y, "#fefefe", -0.037) for x, y in places]


# {fichier: (identifiant remplacé, fonction de dessin)}
DESSINS = {
    "temporaire/k/K14.svg": ("path15", _rubans_k14),
    "balises/J7.svg": ("path13", _manche_j7),
    "indication/C114.svg": ("path16", _velo_c114),
    "indication/C25a.svg": ("path40", _chiffres_c25a),
    "securite-routiere/SR4.svg": ("path53", lambda: _videoprotection(_SR4_AUTOROUTE, _SR4_TUNNEL)),
    "securite-routiere/SR4_ex1_dc.svg": ("path19", lambda: _videoprotection(_SR4_AUTOROUTE)),
    "securite-routiere/SR4_ex2_dc.svg": ("path19", lambda: _videoprotection(_SR4_TUNNEL)),
    "balises/J15b.svg": ("path13", _plot_j15b),
    "temporaire/kd/KD22a_2.svg": ("path13", _dev2_kd22a),
}

FICHIERS = (set(ELEMENTS_A_RETIRER) | set(TEXTES) | set(REMPLISSAGES) | set(DESSINS)
            | set(FACES_A_COMPLETER) | set(DEPLACEMENTS) | set(ECHELLES))
PREFIXE_AJOUT = "correction-"
# Nom des tracés ajoutés par DESSINS (« dessin » par défaut) ; distinct quand d'anciens
# « correction-dessin-N » sont à retirer.
NOMS_DESSINS = {"temporaire/k/K14.svg": "rubans"}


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
    if cle in STATUTS:
        morceaux.append(STATUTS[cle])
    if cle in ECHELLES:
        morceaux.append(f"Échelle ramenée au 1:5 (1:{ECHELLES[cle]} dans l'original).")
    return " ".join(morceaux)


def mettre_a_l_echelle(root: ET.Element, cle: str) -> None:
    """`width` / `height` au 1:5, calculées depuis la viewBox (100 unités = 1 mm dans l'original)."""
    if cle not in ECHELLES:
        return
    _, _, largeur, hauteur = (float(v) for v in root.get("viewBox").split())
    root.set("width", f"{round(largeur * ECHELLES[cle] / 500, 3):g}mm")
    root.set("height", f"{round(hauteur * ECHELLES[cle] / 500, 3):g}mm")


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


def _completer_face(d: str) -> str:
    """Recoud une face coupée en deux sous-tracés (sans effet sur un tracé déjà complet)."""
    # Face droite : « h L z m 0,0 X,Y » devient « h L l X-L,Y ».
    d = re.sub(
        r"h (\d+) z m 0,0 (\d+),(\d+)",
        lambda m: f"h {m[1]} l {int(m[2]) - int(m[1])},{m[3]}", d,
    )

    # Face courbe : la seconde courbe repart de la fin de la première (W,H).
    def courbe(m: re.Match) -> str:
        w, h = int(m[2]), int(m[3])
        points = (p.split(",") for p in m[4].split())
        return m[1] + " c " + " ".join(f"{int(x) - w},{int(y) - h}" for x, y in points)

    return re.sub(r"(c \S+ \S+ (-?\d+),(-?\d+)) z m 0,0 c (\S+ \S+ \S+)", courbe, d)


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
    reprises = (REMPLISSAGES, FACES_A_COMPLETER, DEPLACEMENTS)
    if not presents and not any(i in par_id for i in textes) and not any(cle in t for t in reprises):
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
            ajouter(DESSINS[cle][1](), parent, rang, NOMS_DESSINS.get(cle, "dessin"))

    for ident, couleur in REMPLISSAGES.get(cle, {}).items():
        par_id[ident].set("fill", couleur)

    for n in FACES_A_COMPLETER.get(cle, ()):
        d = _completer_face(par_id[f"path{n}"].get("d"))
        for ident in (f"path{n}", f"path{n + 2}"):
            par_id[ident].set("d", d)

    for transform, identifiants in DEPLACEMENTS.get(cle, {}).items():
        for ident in identifiants:
            if ident in par_id:
                par_id[ident].set("transform", transform)

    # Polices incluses devenues inutiles.
    if not any(e.tag == f"{NS}text" for e in root.iter()):
        for parent in list(root.iter()):
            for f in [e for e in parent if e.tag == f"{NS}font"]:
                parent.remove(f)
        for d in [e for e in root if e.tag == f"{NS}defs" and len(e) == 0]:
            root.remove(d)
    return Counter({k: v for k, v in delta.items() if v})
