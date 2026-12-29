#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Nettoie, classe et complète les signaux SVG officiels du Cerema.

Usage :
    python3 outils/nettoyer-svg.py [--entree brut/cerema-svg] [--sortie signaux]
        [--catalogue donnees/catalogue-signaux.json]

Règles de nettoyage :
- Conserve intégralement les couleurs, coordonnées de tracés, viewBox et dimensions
  (sauf cadres déclarés, voir ci-dessous).
- Supprime les métadonnées LibreOffice / Inkscape / Sodipodi / OpenOffice.
- Supprime les clipPath pleine page A4 hérités de LibreOffice et les BoundingBox vides.
- Supprime les groupes vides et aplatit les groupes purement structurels sans attribut
  géométrique ni visuel.
- Retire le rectangle blanc opaque d'arrière-plan lorsqu'il est détecté avec certitude.
- Préserve à l'identique les espaces et retours à la ligne internes des `<text>`.

Écarts volontaires avec les originaux (tables explicites ci-dessous) :
- certains dessins Cerema n'ont qu'un contour sans remplissage : des fonds blancs
  (`id="complement-blanc-N"`) sont ajoutés sous le dessin ;
- des rectangles blancs de fond parasites sont retirés ;
- des cadres qui coupaient le dessin, ou trop larges après correction, sont ajustés ;
- cotes, légendes, textes et dessins défectueux, planches à découper, échelles : voir `corrections_signaux.py`.
Les fichiers concernés sont signalés dans le catalogue (`note`, `complete_hors_cerema`).

Le nombre de primitives graphiques visibles est vérifié strictement pour chaque fichier,
en tenant compte exactement des retraits et ajouts déclarés.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import time
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parent))
import corrections_signaux  # noqa: E402

NS_SVG = "http://www.w3.org/2000/svg"
NS_XLINK = "http://www.w3.org/1999/xlink"

PREFIXES_A_SUPPRIMER = (
    "{http://www.inkscape.org/namespaces/inkscape}",
    "{http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd}",
    "{http://xml.openoffice.org/svg/export}",
)

BALISES_PRIMITIVES = {
    "path",
    "polygon",
    "polyline",
    "rect",
    "circle",
    "ellipse",
    "line",
    "use",
    "image",
    "text",
}

ATTRIBUTS_GROUPE_SIGNIFICATIFS = {
    "transform",
    "clip-path",
    "mask",
    "filter",
    "opacity",
    "style",
    "fill",
    "stroke",
    "fill-rule",
    "fill-opacity",
    "stroke-width",
    "stroke-opacity",
    "stroke-linejoin",
    "stroke-linecap",
    "stroke-dasharray",
    "stroke-dashoffset",
    "stroke-miterlimit",
    "display",
    "visibility",
    "color",
    "font-family",
    "font-size",
    "font-weight",
    "text-anchor",
}

# Fichiers du Cerema ignorés : {fichier: original dont il est la copie exacte}.
DOUBLONS_IGNORES: dict[str, str] = {
    "Panneaux_A/auou.svg": "Panneaux_A/A13a.svg",
    # Depuis l'arrêté du 4 septembre 2025, ces codes désignent le péage en flux libre (`signaux-generes/indication/`).
    "Panneaux_C/C65a.svg": "Panneaux_D/Signaux_D/D46a.svg",
    "Panneaux_C/C65b.svg": "Panneaux_D/Signaux_D/D46b.svg",
}

# Fichiers du Cerema renommés (ancien code, planche séparée) : {chemin d'origine: nom dans le dépôt}.
RENOMMAGES = {
    "Panneaux_E_EB/Signaux_E/E31b.svg": "E32.svg",
    "Panneaux_E_EB/Signaux_E/E32.svg": "E38.svg",
    # Planche des deux côtés de la route, séparée (voir DECOUPES).
    "Panneaux_G_balises_J/Balises_J/J6.svg": "J6-d.svg",
}

CLASSEMENT_DOSSIERS: dict[str, str] = {
    "Panneaux_A": "danger",
    "Panneaux_AB": "intersections-priorite",
    "Panneaux_B/Interdiction": "prescription/interdiction",
    "Panneaux_B/Fin_interdiction": "prescription/fin-interdiction",
    "Panneaux_B/Obligation": "prescription/obligation",
    "Panneaux_B/Fin_obligation": "prescription/fin-obligation",
    "Panneaux_B/Prescription_zonale": "prescription/prescription-zonale",
    "Panneaux_C": "indication",
    "Panneaux_CE": "services",
    "Panneaux_D/Signaux_D": "direction/d",
    "Panneaux_D/Signaux_Da": "direction/da",
    "Panneaux_D/Signaux_Dc": "direction/dc",
    "Panneaux_D/Signaux_Dp": "direction/dp",
    "Panneaux_D/Signaux_Dv": "direction/dv",
    "Panneaux_E_EB/Signaux_E": "localisation/e",
    "Panneaux_E_EB/Signaux_EB": "localisation/eb",
    "Panneaux_G_balises_J/Signaux_G": "passages-niveau",
    "Panneaux_G_balises_J/Balises_J": "balises",
    "Panneaux_H": "information",
    "Panneaux_SR": "securite-routiere",
    "panneaux_K/Signaux_AK": "temporaire/ak",
    "panneaux_K/signaux_K": "temporaire/k",
    "panneaux_K/Signaux_KC": "temporaire/kc",
    "panneaux_K/Signaux_KD": "temporaire/kd",
    "panneaux_K/Signaux_KM": "temporaire/km",
    "panneaux_K/Signaux_KR": "temporaire/kr",
    "panneaux_K/Signaux_KX": "temporaire/kx",
    "Panonceaux_M/Type_M1": "panonceaux/m1",
    "Panonceaux_M/Type_M2": "panonceaux/m2",
    "Panonceaux_M/Type_M3": "panonceaux/m3",
    "Panonceaux_M/Type_M4": "panonceaux/m4",
    "Panonceaux_M/Type_M5": "panonceaux/m5",
    "Panonceaux_M/Type_M6": "panonceaux/m6",
    "Panonceaux_M/Type_M7": "panonceaux/m7",
    "Panonceaux_M/Type_M8": "panonceaux/m8",
    "Panonceaux_M/Type_M9": "panonceaux/m9",
    "Panonceaux_M/Type_M10": "panonceaux/m10",
    "Panonceaux_M/Type_M11": "panonceaux/m11",
    "Panonceaux_M/Type_M12": "panonceaux/m12",
    "Ideogrammes_ID": "ideogrammes",
    "Symboles_SC": "symboles/sc",
    "Symboles_SI": "symboles/si",
    "Symboles_SU_SE": "symboles/su-se",
}

# Contours sans remplissage à doubler d'un fond blanc (chemin relatif à --sortie -> ids).
CONTOURS_A_REMPLIR: dict[str, tuple[str, ...]] = {
    "symboles/sc/SC3.svg": ("path13",),
    "symboles/si/SI7.svg": ("path13",),
    "symboles/si/SI8.svg": ("path13",),
    "symboles/si/SI9.svg": ("path13",),
    "balises/J1.svg": ("path14",),
    "balises/J1_bis.svg": ("path15",),
    "balises/J3.svg": ("path16",),
    "balises/J6-d.svg": ("path19",),
    "balises/J6-g.svg": ("path14",),
    "balises/J10-d.svg": ("path16", "path20", "path23"),
    "balises/J10-g.svg": ("path16", "path17", "path19"),
    "balises/J11.svg": ("path18", "path21"),
    "balises/J12.svg": ("path18", "path21"),
    "temporaire/k/K5D.svg": ("path18", "path21"),
    "temporaire/k/K1.svg": ("path15",),
    "temporaire/k/K5A.svg": ("path16",),
    "temporaire/k/K5c.svg": ("path18", "path25"),
    "temporaire/k/K15_ex1.svg": ("path23", "path29"),
    "panonceaux/m4/M4z.svg": ("path13",),
    "panonceaux/m6/M6j.svg": ("path13",),
    "panonceaux/m9/M9C.svg": ("path13",),
    "panonceaux/m9/M9g.svg": ("path13",),
    "panonceaux/m9/M9j1.svg": ("path13",),
    "panonceaux/m9/M9j2.svg": ("path13",),
    "panonceaux/m6/M6h.svg": ("path14",),
    "panonceaux/m3/M3a2.svg": ("path18",),
    "panonceaux/m3/M3b1.svg": ("path17",),
    "panonceaux/m3/M3b2.svg": ("path17",),
    "panonceaux/m8/M8d.svg": ("path15",),
    "panonceaux/m8/M8e.svg": ("path15",),
    "panonceaux/m8/M8e_bis.svg": ("path23",),
    "panonceaux/m9/M9A.svg": ("path15",),
    "panonceaux/m9/M9B.svg": ("path13",),
    "panonceaux/m9/M9D.svg": ("path15",),
    "panonceaux/m9/M9z_ex1.svg": ("path13",),
    "panonceaux/m9/M9z_ex2.svg": ("path55",),
    "panonceaux/m9/M9z_ex3.svg": ("path72",),
    "panonceaux/m9/M9z_ex4.svg": ("path46",),
    "panonceaux/m9/M9z_ex5.svg": ("path61",),
    "panonceaux/m9/M9z_ex6.svg": ("path40",),
    "panonceaux/m9/M9z_ex7.svg": ("path56",),
    "panonceaux/m9/M9z_ex8.svg": ("path60",),
    "panonceaux/m9/M9z_ex9.svg": ("path54",),
    "panonceaux/m9/M9z_ex10.svg": ("path88",),
    "panonceaux/m9/M9z_ex11.svg": ("path29",),
    "panonceaux/m9/M9z_ex12.svg": ("path13",),
    "panonceaux/m9/M9z_ex13.svg": ("path58",),
    "panonceaux/m9/M9z_ex14.svg": ("path34",),
    "panonceaux/m9/M9z_ex15.svg": ("path58",),
    "panonceaux/m9/M9z_ex16.svg": ("path85",),
    "information/H12_ex.svg": ("path344",),
    "information/H12_ex_dc.svg": ("path322",),
    "passages-niveau/G2.svg": ("path43", "path151"),
    "passages-niveau/G3.svg": (
        "path72",
        "path122",
        "path150",
        "path151",
        "path180",
        "path185",
        "path186",
    ),
}

# Contours dessinés en segments séparés : (id d'un segment du groupe visé, tracé fermé).
TRACES_A_REMPLIR: dict[str, tuple[tuple[str, str], ...]] = {
    "ideogrammes/ID10.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID11.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID12a.svg": (("path13", "M 3121,4767 H 18117 V 19761 H 3121 Z"),),
    "ideogrammes/ID12b.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID13a.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID14b.svg": (("path13", "M 2654,5772 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID15b.svg": (("path13", "M 2654,5772 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID15c.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID15d.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID16a.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID16b.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID16e.svg": (("path13", "M 2654,5770 H 17650 V 20763 H 2654 Z"),),
    "ideogrammes/ID17.svg": (("path13", "M 2655,5770 H 17651 V 20764 H 2655 Z"),),
    "ideogrammes/ID18.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID19.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID20e.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID22.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID24.svg": (("path13", "M 2654,5772 H 17650 V 20766 H 2654 Z"),),
    "ideogrammes/ID25.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID26a.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID27.svg": (("path13", "M 2654,5772 H 17650 V 20766 H 2654 Z"),),
    "ideogrammes/ID28.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID3.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID30.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID38.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID4.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID5a.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID5b.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID6.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID7.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID8.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "ideogrammes/ID9.svg": (("path13", "M 2654,5771 H 17650 V 20765 H 2654 Z"),),
    "balises/J15a.svg": (
        (
            "path13",
            "M 5039,16102 h 8649 c 94,0 128,-30 195,-83 38,-30 88,-83 120,-121 "
            "51,-58 70,-107 102,-174 l 1578,-5069 c 1,-158 -127,-323 -293,-323 "
            "-101,0 -214,10 -304,10 L 15117,10341 l -7346,468 c -76,3 -172,79 -230,116 "
            "-25,16 -200,176 -222,214 -22,38 -2303,4932 -2303,4932 z",
        ),
    ),
    "balises/J16.svg": (("path261", "M 9573,19544 H 10423 V 20386 H 9573 Z"),),
    "direction/dp/Dp1a.svg": (
        (
            "path26",
            "M 3975,6101 H 15198 C 15470,6102 15590,6255 15585,6488 V 8192 "
            "C 15585,8406 15412,8579 15198,8579 H 3975 C 3761,8579 3588,8406 3588,8192 "
            "V 6488 C 3588,6274 3761,6101 3975,6101 Z",
        ),
    ),
    "direction/dp/Dp1b.svg": (
        (
            "path30",
            "M 4095,5203 H 15318 C 15532,5203 15705,5376 15705,5590 V 7294 "
            "C 15705,7508 15532,7681 15318,7681 H 4095 C 3881,7681 3708,7508 3708,7294 "
            "V 5590 C 3708,5376 3881,5203 4095,5203 Z",
        ),
    ),
}

# Rectangles blancs de fond parasites que la détection automatique ne traite pas : fonds
# partiels, ou fonds de page communs à plusieurs plaques (la plaque réelle est dessinée dessus).
RECTANGLES_A_RETIRER: dict[str, tuple[str, ...]] = {
    # Fond du petit panonceau des planches M3, retiré des deux fichiers qui en sont tirés.
    **{
        f"panonceaux/m3/{nom}.svg": ("path13",)
        for nom in ("M3a1", "M3a1_350x350", "M3a2", "M3a2_350x350",
                    "M3b1", "M3b1_500x200", "M3b2", "M3b2_500x200")
    },
    # Rectangles blancs dépassant des coins arrondis des trois signaux de la planche.
    "securite-routiere/SR2.svg": ("path13", "path14", "path15"),
    "panonceaux/m6/M6h.svg": ("path13",),
    "balises/J14b.svg": ("path13",),
    "direction/d/D44.svg": ("path27",),
    "direction/d/D44_dc.svg": ("path13",),
    "direction/d/D45.svg": ("path29",),
    "direction/d/D45_dc.svg": ("path13",),
    "direction/d/D64.svg": ("path13",),
    "direction/d/D74a.svg": ("path13",),
    "direction/d/D74b.svg": ("path13",),
    "direction/da/Da51br.svg": ("path13",),
    "direction/dc/Dc29_ex1.svg": ("path13",),
    "direction/dc/Dc29_ex2.svg": ("path13",),
    "direction/dc/Dc29_ex2_dc.svg": ("path23",),
    "direction/dc/Dc43_ex1.svg": ("path13",),
    "direction/dc/Dc43_ex2.svg": ("path13",),
    "direction/dp/Dp2a.svg": ("path22",),
    "direction/dp/Dp2b.svg": ("path22",),
    "localisation/e/E37a.svg": ("path32",),
    "localisation/e/E37b.svg": ("path25",),
    "localisation/e/E52a_ex1.svg": ("path13",),
    "localisation/e/E52a_ex2.svg": ("path13",),
    "localisation/e/E52a_ex3.svg": ("path13",),
    "localisation/e/E52b_ex1.svg": ("path13",),
    "localisation/e/E52b_ex1_dc.svg": ("path13",),
    "localisation/e/E52b_ex2.svg": ("path23",),
    "localisation/e/E52c_ex1.svg": ("path46",),
    "localisation/e/E52c_ex2.svg": ("path45",),
    "localisation/e/E53a_ex1.svg": ("path13",),
    "localisation/e/E53a_ex2.svg": ("path13",),
    "localisation/e/E53b_ex1.svg": ("path13",),
    "localisation/e/E53b_ex2.svg": ("path13",),
    "localisation/e/E53c_ex1.svg": ("path13",),
    "localisation/e/E53c_ex2.svg": ("path13",),
    "localisation/e/E54a_ex.svg": ("path13",),
    "localisation/e/E54b_ex1.svg": ("path13",),
    "localisation/e/E54b_ex2.svg": ("path13",),
    "localisation/e/E54c_ex.svg": ("path13",),
    "panonceaux/m1/M1_ex5.svg": ("path13", "path14"),
    "panonceaux/m4/M4h.svg": ("path13",),
    "panonceaux/m6/M6d_ex1.svg": ("path13", "path14"),
    "panonceaux/m6/M6d_ex2.svg": ("path13", "path14"),
    "panonceaux/m7/M7_ex1.svg": ("path13", "path14"),
    "panonceaux/m7/M7_ex2.svg": ("path13", "path14"),
    "panonceaux/m7/M7_ex3.svg": ("path13", "path14"),
    "temporaire/kd/KD8_ex5.svg": ("path13",),
    "temporaire/kd/KD9_ex4.svg": ("path13",),
    "temporaire/kr/KR43.svg": ("path13",),
    "temporaire/kr/KR43ex1_dc.svg": ("path13",),
}

# Cadres (viewBox) trop étroits dans l'original (dessin coupé à l'affichage), ou resserrés sur le
# signal après retrait des cotes, légendes et textes débordants.
# Les dimensions en mm suivent (échelle inchangée : 100 unités = 1 mm).
CADRES_A_CORRIGER: dict[str, str] = {
    "balises/J1.svg": "3459 0 2003 13005",
    "balises/J1_bis.svg": "3459 0 2003 13005",
    "balises/J3.svg": "5589 0 2003 13005",
    "balises/J6-d.svg": "14128 0 1519 10785",
    "balises/J6-g.svg": "2922 0 1519 10785",
    "balises/J11.svg": "1307 0 2006 8001",
    "balises/J12.svg": "1307 0 2006 8001",
    "balises/J13.svg": "1854 0 2505 11920",
    "balises/J7.svg": "0 -14 17226 13395",
    "balises/J15b.svg": "2 0 16992 7906",
    "balises/J16.svg": "1306 -1 872 7339",
    "direction/d/D44.svg": "2744 132 7374 10993",
    "direction/d/D45.svg": "4333 286 7053 8621",
    "direction/d/D51cr_dc.svg": "0 0 14478 10785",
    "direction/dc/Dc29_ex2_dc.svg": "904 389 7239 3173",
    "direction/dc/Dc43_ex2_dc.svg": "0 0 9036 5001",
    "direction/dp/Dp1a.svg": "0 0 12030 2510",
    "direction/dp/Dp1b.svg": "0 0 12029 2510",
    "direction/dp/Dp2a.svg": "10 9 14022 4025",
    "direction/dp/Dp2b.svg": "22 10 14031 4030",
    "direction/dv/Dv61_ex1.svg": "0 0 40002 7501",
    "direction/dv/Dv61_ex2.svg": "0 0 35001 7501",
    "ideogrammes/ID15a33.svg": "672 0 15048 15046",
    "ideogrammes/ID15a39.svg": "0 0 15049 15046",
    "indication/C23.svg": "3007 0 14013 14012",
    "localisation/e/E31a.svg": "0 0 15928 23524",
    "localisation/e/E38.svg": "0 0 14160 25906",
    "localisation/e/E34A_dc.svg": "0 0 12842 2228",
    "localisation/e/E34B_dc.svg": "0 0 12842 4055",
    "localisation/e/E35A_dc.svg": "0 1 9671 4687",
    "localisation/e/E35B_dc.svg": "0 0 9671 6518",
    "localisation/e/E37a.svg": "200 128 13069 9260",
    "localisation/e/E37a_cd.svg": "0 0 13068 6299",
    "localisation/e/E37b.svg": "0 161 8014 8113",
    "localisation/e/E37b_cd.svg": "1 0 7555 4726",
    "localisation/e/E41-42-43-44-45.svg": "0 0 15492 18707",
    "localisation/e/E52b_ex2.svg": "28 24 7834 6503",
    "localisation/e/E52c_ex1.svg": "4094 1946 2510 2510",
    "localisation/e/E52c_ex2.svg": "3892 1907 3502 2509",
    "localisation/e/e31a-ex6_dc.svg": "0 1 19101 6134",
    "panonceaux/m11/M11a.svg": "0 0 6095 3051",
    "panonceaux/m3/M3a1.svg": "0 8578 7022 3512",
    "panonceaux/m3/M3a1_350x350.svg": "1574 14 3508 3524",
    "panonceaux/m3/M3a2.svg": "6990 0 7054 3550",
    "panonceaux/m3/M3a2_350x350.svg": "14 22 3506 3512",
    "panonceaux/m3/M3b1.svg": "8010 10 7046 2016",
    "panonceaux/m3/M3b1_500x200.svg": "26 30 5016 1984",
    "panonceaux/m3/M3b2.svg": "8006 4 7044 2046",
    "panonceaux/m3/M3b2_500x200.svg": "22 24 5016 2010",
    "panonceaux/m6/M6h.svg": "4 2164 10069 3079",
    "securite-routiere/SR2.svg": "31 23 6572 22700",
    "panonceaux/m9/M9e.svg": "22 20 14031 7030",
    "panonceaux/m9/M9f.svg": "19 21 14027 7027",
    "passages-niveau/G2.svg": "0 0 18173 14555",
    "passages-niveau/G3.svg": "0 0 18163 14933",
    "securite-routiere/SR4.svg": "20 24 4902 7882",
    "services/CE29.svg": "16 1478 14032 14032",
    "symboles/su-se/SU1.svg": "1692 2528 12004 7005",
    "symboles/su-se/SU3.svg": "1601 590 7003 14155",
    "temporaire/k/K14.svg": "0 0 10812 1980",
    "temporaire/kd/KD22a.svg": "1668 1378 12944 3015",
    "temporaire/kd/KD22a_1.svg": "1668 1378 12944 3015",
    "temporaire/kd/KD22a_2.svg": "0 0 12910 4001",
    "temporaire/kd/KS1.svg": "0 0 13755 4380",
    "temporaire/km/KM.svg": "1154 624 17426 1031",
    "temporaire/kr/KR41.svg": "0 6927 13010 3010",
    "direction/d/D43a_dc.svg": "0 0 8464 7874",
    "temporaire/kd/KD44b_ex2.svg": "0 0 21326 15802",
    "temporaire/kr/KR42.svg": "-1498 0 23554 25977",
    "temporaire/kr/KR42_ex1_cd.svg": "-1498 0 23554 12007",
    "temporaire/kr/KR42ex2_dc.svg": "-1498 0 23554 12007",
}

# Supports sans couleur dans l'original ni dans les textes : gris des supports Cerema (K2, K10, K15).
GRIS_SUPPORT = "#c0c0c0"
CONTOURS_GRIS: dict[str, tuple[str, ...]] = {
    "temporaire/k/K1.svg": ("path15",),
    "passages-niveau/G3.svg": ("path150", "path151", "path185", "path186"),
}

PREFIXE_COMPLEMENT = "complement-"

COULEUR_RE = re.compile(r"#[0-9a-fA-F]{3,6}|rgb\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*\)")
URL_CLIP_RE = re.compile(r"^url\(#([^)]+)\)$")
DIM_MM_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*mm\s*$", re.I)

ET.register_namespace("", NS_SVG)
ET.register_namespace("xlink", NS_XLINK)


def nom_local(tag: str) -> str:
    """Retourne le nom local d'une balise XML sans espace de noms."""
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def est_namespace_a_supprimer(nom: str) -> bool:
    """Indique si une balise ou un attribut appartient à un espace d'éditeur à retirer."""
    return nom.startswith(PREFIXES_A_SUPPRIMER)


def est_bounding_box_vide(elem: ET.Element) -> bool:
    """Détecte les rectangles `BoundingBox` invisibles générés par LibreOffice."""
    if nom_local(elem.tag) != "rect":
        return False
    return (
        elem.attrib.get("class") == "BoundingBox"
        and elem.attrib.get("fill", "").strip().lower() == "none"
        and elem.attrib.get("stroke", "").strip().lower() == "none"
    )


def compter_primitives_visibles(root: ET.Element) -> dict[str, int]:
    """Compte les primitives graphiques hors `<defs>` et hors `BoundingBox` vides."""
    comptes: dict[str, int] = {}

    def parcourir(elem: ET.Element) -> None:
        loc = nom_local(elem.tag)
        if loc in ("defs", "clipPath", "mask", "pattern", "metadata", "title", "desc"):
            return
        if est_namespace_a_supprimer(elem.tag):
            return
        if loc in BALISES_PRIMITIVES and not est_bounding_box_vide(elem):
            comptes[loc] = comptes.get(loc, 0) + 1
        for enfant in elem:
            parcourir(enfant)

    parcourir(root)
    return comptes


def est_clip_pleine_page_a4(clip_elem: ET.Element) -> bool:
    """Reconnaît les `clipPath` pleine page (A4 ou US Letter, portrait/paysage) de LibreOffice."""
    cid = clip_elem.attrib.get("id", "")
    if cid not in ("presentation_clip_path", "presentation_clip_path_shrink"):
        return False
    enfants = list(clip_elem)
    if len(enfants) != 1 or nom_local(enfants[0].tag) != "rect":
        return False
    rect = enfants[0]
    try:
        largeur = float(rect.attrib.get("width", "0"))
        hauteur = float(rect.attrib.get("height", "0"))
    except ValueError:
        return False
    petit, grand = sorted((largeur, hauteur))
    return (petit >= 20900 and grand >= 29600) or (petit >= 21400 and grand >= 27800)


def nettoyer_attributs(elem: ET.Element) -> None:
    """Retire les attributs d'éditeurs (Inkscape, Sodipodi, OpenOffice)."""
    for cle in list(elem.attrib):
        if est_namespace_a_supprimer(cle):
            del elem.attrib[cle]


def contient_element_graphique(elem: ET.Element) -> bool:
    """Indique si un sous-arbre contient au moins une primitive graphique."""
    for noeud in elem.iter():
        loc = nom_local(noeud.tag)
        if loc in BALISES_PRIMITIVES and not est_bounding_box_vide(noeud):
            return True
    return False


def nettoyer_arbre(root: ET.Element, detecter_fond: bool = True) -> bool:
    """Applique les règles de nettoyage sur un arbre SVG ; indique si un fond a été retiré."""
    nettoyer_attributs(root)
    if root.attrib.get("version") == "1.2":
        root.attrib["version"] = "1.1"

    clips_supprimes: set[str] = set()

    def passe_suppression(parent: ET.Element) -> None:
        for enfant in list(parent):
            if est_namespace_a_supprimer(enfant.tag):
                parent.remove(enfant)
                continue
            loc = nom_local(enfant.tag)
            if loc == "metadata":
                parent.remove(enfant)
                continue
            if loc == "defs":
                classe = enfant.attrib.get("class", "")
                if classe in ("TextShapeIndex", "EmbeddedBulletChars"):
                    parent.remove(enfant)
                    continue
                if classe == "ClipPathGroup":
                    for sous in list(enfant):
                        if nom_local(sous.tag) == "clipPath" and est_clip_pleine_page_a4(sous):
                            clips_supprimes.add(sous.attrib["id"])
                            enfant.remove(sous)
                if len(enfant) == 0:
                    parent.remove(enfant)
                    continue
                nettoyer_attributs(enfant)
                continue
            if est_bounding_box_vide(enfant):
                parent.remove(enfant)
                continue
            nettoyer_attributs(enfant)
            passe_suppression(enfant)
            if loc == "g" and not contient_element_graphique(enfant):
                parent.remove(enfant)

    passe_suppression(root)

    # Retirer uniquement les références aux clipPath pleine page effectivement supprimés.
    if clips_supprimes:
        for elem in root.iter():
            clip_val = elem.attrib.get("clip-path", "").strip()
            corresp = URL_CLIP_RE.match(clip_val)
            if corresp and corresp.group(1) in clips_supprimes:
                del elem.attrib["clip-path"]

    # Supprimer les attributs id/class purement internes LibreOffice sur <g> et aplatir
    # les <g> sans aucun attribut géométrique ou visuel.
    def passe_aplatissement(parent: ET.Element) -> None:
        i = 0
        while i < len(parent):
            enfant = parent[i]
            loc = nom_local(enfant.tag)
            if loc in ("defs", "clipPath", "mask", "pattern"):
                i += 1
                continue
            passe_aplatissement(enfant)
            if loc == "g" and not (set(enfant.attrib.keys()) & ATTRIBUTS_GROUPE_SIGNIFICATIFS):
                # Remplacer le groupe inutile par ses enfants dans le même ordre.
                sous_elements = list(enfant)
                parent.remove(enfant)
                for j, sous in enumerate(sous_elements):
                    parent.insert(i + j, sous)
                continue
            i += 1

    passe_aplatissement(root)
    return detecter_fond and supprimer_fond_blanc_parasite(root)


def bbox_rectangle_simple(d: str) -> tuple[float, float, float, float] | None:
    """Retourne (xmin, ymin, xmax, ymax) si `d` est un rectangle axial simple sans courbe."""
    if re.search(r"[CcQqAaSsTt]", d):
        return None
    jetons = re.findall(r"[A-Za-z]|-?\d+(?:\.\d+)?", d)
    pts: list[tuple[float, float]] = []
    x = 0.0
    y = 0.0
    cmd: str | None = None
    i = 0
    while i < len(jetons):
        j = jetons[i]
        if j.isalpha():
            cmd = j
            i += 1
            if cmd in ("Z", "z"):
                continue
        if cmd in ("M", "L"):
            x, y = float(jetons[i]), float(jetons[i + 1])
            i += 2
            pts.append((x, y))
        elif cmd in ("m", "l"):
            x += float(jetons[i])
            y += float(jetons[i + 1])
            i += 2
            pts.append((x, y))
            if cmd == "m":
                cmd = "l"
        elif cmd == "H":
            x = float(jetons[i])
            i += 1
            pts.append((x, y))
        elif cmd == "h":
            x += float(jetons[i])
            i += 1
            pts.append((x, y))
        elif cmd == "V":
            y = float(jetons[i])
            i += 1
            pts.append((x, y))
        elif cmd == "v":
            y += float(jetons[i])
            i += 1
            pts.append((x, y))
        else:
            return None
    if not (4 <= len(pts) <= 5):
        return None
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    for px, py in pts:
        if (abs(px - xmin) > 1.0 and abs(px - xmax) > 1.0) or (
            abs(py - ymin) > 1.0 and abs(py - ymax) > 1.0
        ):
            return None
    return (xmin, ymin, xmax, ymax)


def points_ancrage_chemin(d: str) -> list[tuple[float, float]]:
    """Liste les points d'ancrage d'un chemin SVG."""
    jetons = re.findall(r"[A-Za-z]|-?\d+(?:\.\d+)?", d)
    xs: list[float] = []
    ys: list[float] = []
    x = 0.0
    y = 0.0
    cmd: str | None = None
    i = 0
    while i < len(jetons):
        j = jetons[i]
        if j.isalpha():
            cmd = j
            i += 1
            if cmd in ("Z", "z"):
                continue
        try:
            if cmd in ("M", "L", "T"):
                x, y = float(jetons[i]), float(jetons[i + 1])
                i += 2
            elif cmd in ("m", "l", "t"):
                x += float(jetons[i])
                y += float(jetons[i + 1])
                i += 2
                if cmd == "m":
                    cmd = "l"
            elif cmd == "H":
                x = float(jetons[i])
                i += 1
            elif cmd == "h":
                x += float(jetons[i])
                i += 1
            elif cmd == "V":
                y = float(jetons[i])
                i += 1
            elif cmd == "v":
                y += float(jetons[i])
                i += 1
            elif cmd == "C":
                x, y = float(jetons[i + 4]), float(jetons[i + 5])
                i += 6
            elif cmd == "c":
                x += float(jetons[i + 4])
                y += float(jetons[i + 5])
                i += 6
            elif cmd in ("S", "Q"):
                x, y = float(jetons[i + 2]), float(jetons[i + 3])
                i += 4
            elif cmd in ("s", "q"):
                x += float(jetons[i + 2])
                y += float(jetons[i + 3])
                i += 4
            elif cmd == "A":
                x, y = float(jetons[i + 5]), float(jetons[i + 6])
                i += 7
            elif cmd == "a":
                x += float(jetons[i + 5])
                y += float(jetons[i + 6])
                i += 7
            else:
                break
            xs.append(x)
            ys.append(y)
        except (IndexError, ValueError):
            break
    return list(zip(xs, ys))


def emprise_approchee_chemin(d: str) -> tuple[float, float]:
    """Estime (largeur, hauteur) d'un chemin SVG d'après ses points d'ancrage."""
    points = points_ancrage_chemin(d)
    if not points:
        return (0.0, 0.0)
    xs, ys = zip(*points)
    return (max(xs) - min(xs), max(ys) - min(ys))


def est_fond_blanc_parasite(root: ET.Element) -> tuple[ET.Element, ET.Element] | None:
    """Identifie un premier `<path>` blanc rectangulaire opaque couvrant le panneau arrondi."""
    vb = root.attrib.get("viewBox", "").replace(",", " ").split()
    if len(vb) != 4:
        return None
    try:
        vw = float(vb[2])
        vh = float(vb[3])
    except ValueError:
        return None
    if vw <= 0 or vh <= 0:
        return None

    paths_visibles: list[tuple[ET.Element, ET.Element]] = []

    def parcourir(parent: ET.Element) -> None:
        for enfant in parent:
            loc = nom_local(enfant.tag)
            if loc in ("defs", "clipPath", "mask", "pattern", "metadata", "title", "desc"):
                continue
            if loc == "path":
                paths_visibles.append((parent, enfant))
                if len(paths_visibles) >= 2:
                    return
            else:
                parcourir(enfant)
                if len(paths_visibles) >= 2:
                    return

    parcourir(root)
    if len(paths_visibles) < 2:
        return None

    parent0, p0 = paths_visibles[0]
    _, p1 = paths_visibles[1]
    fond = p0.attrib.get("fill", "").strip().lower()
    contour = p0.attrib.get("stroke", "none").strip().lower()
    if fond not in ("#ffffff", "#fefefe") or contour not in ("none", ""):
        return None

    bb = bbox_rectangle_simple(p0.attrib.get("d", ""))
    if not bb:
        return None
    rw = bb[2] - bb[0]
    rh = bb[3] - bb[1]
    # Marge de 10 % : un <text> débordant peut agrandir la page (M9e, M9f).
    if rw < 0.90 * vw or rh < 0.90 * vh:
        return None

    d1 = p1.attrib.get("d", "")
    # Coins arrondis : courbes, ou polygone à nombreux sommets (petits segments).
    if not re.search(r"[CcAa]", d1) and len(points_ancrage_chemin(d1)) < 20:
        return None
    w1, h1 = emprise_approchee_chemin(d1)
    if w1 < 0.85 * vw or h1 < 0.85 * vh:
        return None

    return (parent0, p0)


def supprimer_fond_blanc_parasite(root: ET.Element) -> bool:
    """Supprime le rectangle blanc opaque d'arrière-plan s'il est détecté avec certitude."""
    cible = est_fond_blanc_parasite(root)
    if cible is None:
        return False
    parent0, p0 = cible
    parent0.remove(p0)
    return True


def completer_fonds_blancs(root: ET.Element, cle: str, en_place: bool = False) -> tuple[int, int]:
    """Applique les retraits et ajouts déclarés pour `cle` ; retourne (retirés, ajoutés).

    Sans effet si le fichier contient déjà des compléments ; avec `en_place`, un rectangle
    absent est considéré comme déjà retiré.
    """
    contours = CONTOURS_A_REMPLIR.get(cle, ())
    traces = TRACES_A_REMPLIR.get(cle, ())
    retraits = RECTANGLES_A_RETIRER.get(cle, ())
    if not (contours or traces or retraits):
        return (0, 0)
    if any(e.get("id", "").startswith(PREFIXE_COMPLEMENT) for e in root.iter()):
        return (0, 0)

    parents = {enfant: parent for parent in root.iter() for enfant in parent}
    par_id = {e.get("id"): e for e in root.iter() if e.get("id")}

    def trouver(ident: str) -> ET.Element:
        if ident not in par_id:
            raise RuntimeError(f"Identifiant {ident} introuvable dans {cle}")
        return par_id[ident]

    gris = CONTOURS_GRIS.get(cle, ())
    a_inserer = [(parents[trouver(i)], trouver(i).attrib["d"], i in gris) for i in contours]
    a_inserer += [(parents[trouver(i)], d, False) for i, d in traces]

    if en_place:
        retraits = tuple(i for i in retraits if i in par_id)
    for ident in retraits:
        rect = trouver(ident)
        if (
            rect.get("fill", "").strip().lower() not in ("#ffffff", "#fefefe")
            or rect.get("stroke", "none").strip().lower() != "none"
            or bbox_rectangle_simple(rect.get("d", "")) is None
        ):
            raise RuntimeError(f"{ident} n'est pas un rectangle blanc sans contour dans {cle}")
        parents[rect].remove(rect)

    # Au début du groupe (sous tout le reste, même repère), numérotés dans l'ordre.
    rangs: dict[ET.Element, int] = {}
    for numero, (parent, d, est_gris) in enumerate(a_inserer, start=1):
        fond = ET.Element(
            f"{{{NS_SVG}}}path",
            {
                "fill": GRIS_SUPPORT if est_gris else "#ffffff",
                "stroke": "none",
                "d": d,
                "id": f"{PREFIXE_COMPLEMENT}{'gris' if est_gris else 'blanc'}-{numero}",
            },
        )
        rang = rangs.get(parent, 0)
        parent.insert(rang, fond)
        rangs[parent] = rang + 1

    return (len(retraits), len(a_inserer))


def corriger_cadre(root: ET.Element, cle: str) -> bool:
    """Applique le cadre déclaré pour `cle` (idempotent) ; retourne True si le fichier est déclaré."""
    cadre = CADRES_A_CORRIGER.get(cle)
    if cadre is None:
        return False
    _, _, largeur, hauteur = (float(v) for v in cadre.split())
    root.set("viewBox", cadre)
    root.set("width", f"{largeur / 100:g}mm")
    root.set("height", f"{hauteur / 100:g}mm")
    return True


CLES_COMPLETEES = set(CONTOURS_A_REMPLIR) | set(TRACES_A_REMPLIR)
CLES_CORRIGEES = set(CADRES_A_CORRIGER) | corrections_signaux.FICHIERS


def note_corrections(cle: str) -> str:
    """Note de catalogue décrivant tous les écarts déclarés avec l'original."""
    morceaux = []
    gris = len(CONTOURS_GRIS.get(cle, ()))
    blancs = len(CONTOURS_A_REMPLIR.get(cle, ())) + len(TRACES_A_REMPLIR.get(cle, ())) - gris
    if blancs:
        morceaux.append(f"Fonds blancs absents de l'original Cerema ajoutés (nombre : {blancs}).")
    if gris:
        morceaux.append(f"Supports remplis en gris, couleur non précisée par les textes (nombre : {gris}).")
    if cle in RECTANGLES_A_RETIRER:
        morceaux.append(
            f"Rectangle blanc de fond parasite retiré (nombre : {len(RECTANGLES_A_RETIRER[cle])})."
        )
    morceaux.append(corrections_signaux.note(cle))
    if cle in CADRES_A_CORRIGER:
        morceaux.append("Cadre corrigé.")
    return " ".join(m for m in morceaux if m)


def extraire_mm(valeur: str | None) -> float | None:
    """Extrait une dimension numérique en millimètres depuis un attribut SVG."""
    if not valeur:
        return None
    m = DIM_MM_RE.match(valeur)
    if not m:
        return None
    return round(float(m.group(1)), 3)


def extraire_couleurs(texte_svg: str) -> list[str]:
    """Recense les couleurs hexadécimales et rgb() distinctes d'un SVG."""
    trouvees: set[str] = set()
    for c in COULEUR_RE.findall(texte_svg):
        norm = c.lower()
        if re.fullmatch(r"#[0-9a-f]{3}", norm):
            norm = "#" + "".join(ch * 2 for ch in norm[1:])
        trouvees.add(norm)
    return sorted(trouvees)


def normaliser_xml(root: ET.Element) -> bytes:
    """Sérialise l'arbre XML nettoyé avec une indentation propre en UTF-8.

    L'intérieur des `<text>` est restitué à l'identique : tout espace ajouté y décalerait le rendu.
    """
    textes = [
        (texte, [(noeud, noeud.text, noeud.tail) for noeud in texte.iter()])
        for texte in root.iter()
        if nom_local(texte.tag) == "text"
    ]
    # Nettoyer les retours/espaces parasites hérités des entités &#10; de LibreOffice.
    for elem in root.iter():
        if nom_local(elem.tag) not in ("text", "tspan"):
            if elem.text is not None and elem.text.strip() == "":
                elem.text = None
            if elem.tail is not None and elem.tail.strip() == "":
                elem.tail = None
    ET.indent(root, space="  ")
    for texte, contenus in textes:
        for noeud, contenu, suite in contenus:
            noeud.text = contenu
            if noeud is not texte:
                noeud.tail = suite
    corps = ET.tostring(root, encoding="unicode")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n' + corps + "\n").encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Nettoie et classe les signaux SVG du Cerema.")
    parser.add_argument("--entree", type=Path, default=Path("brut/cerema-svg"))
    parser.add_argument("--sortie", type=Path, default=Path("signaux"))
    parser.add_argument("--catalogue", type=Path, default=Path("donnees/catalogue-signaux.json"))
    parser.add_argument(
        "--en-place",
        action="store_true",
        help="Re-nettoie directement les SVG déjà classés dans --sortie en conservant le catalogue.",
    )
    args = parser.parse_args()

    dossier_entree: Path = args.entree
    dossier_sortie: Path = args.sortie
    chemin_catalogue: Path = args.catalogue

    entrees_existantes: dict[str, dict] = {}
    if args.en_place:
        if not chemin_catalogue.exists():
            raise RuntimeError(f"Catalogue existant introuvable pour --en-place : {chemin_catalogue}")
        cat_existant = json.loads(chemin_catalogue.read_text(encoding="utf-8"))
        source_meta = cat_existant.get("source", {})
        taille_brute_totale = cat_existant.get("taille_brute_octets", 0)
        for e in cat_existant.get("signaux", []):
            entrees_existantes[e["chemin"]] = e
        taches = [
            (Path(e["chemin"]), Path(e["chemin"]), e["source_cerema"])
            for e in cat_existant.get("signaux", [])
        ]
    else:
        manifeste_path = dossier_entree / "manifeste-brut.json"
        if not manifeste_path.exists():
            raise RuntimeError(f"Manifeste brut introuvable : {manifeste_path}")
        manifeste = json.loads(manifeste_path.read_text(encoding="utf-8"))
        source_meta = {
            "organisme": "Cerema — Équipements des routes et des rues",
            "page": manifeste.get("source_page"),
            "depot_box": manifeste.get("source_box"),
            "licence": "Etalab-2.0",
            "date_recuperation": manifeste.get("date_recuperation", time.strftime("%Y-%m-%d")),
        }
        taille_brute_totale = 0

        fichiers_svg = sorted(
            p for p in dossier_entree.rglob("*.svg")
            if p.is_file() and p.relative_to(dossier_entree).as_posix() not in DOUBLONS_IGNORES
        )
        if not fichiers_svg:
            raise RuntimeError(f"Aucun SVG trouvé dans {dossier_entree}")

        dossiers_inconnus: set[str] = set()
        for p in fichiers_svg:
            dossier_rel = p.parent.relative_to(dossier_entree).as_posix()
            if dossier_rel not in CLASSEMENT_DOSSIERS:
                dossiers_inconnus.add(dossier_rel)
        if dossiers_inconnus:
            raise RuntimeError(
                f"Dossier(s) Cerema inconnu(s) dans {dossier_entree} : {sorted(dossiers_inconnus)}"
            )

        taches = []
        destinations_vues: dict[Path, str] = {}
        for p in fichiers_svg:
            dossier_rel = p.parent.relative_to(dossier_entree).as_posix()
            sous_dossier_cible = CLASSEMENT_DOSSIERS[dossier_rel]
            rel = f"{dossier_rel}/{p.name}"
            cible = dossier_sortie / sous_dossier_cible / RENOMMAGES.get(rel, p.name)
            if cible in destinations_vues:
                raise RuntimeError(
                    f"Collision de nom vers {cible} : {destinations_vues[cible]} et {dossier_rel}/{p.name}"
                )
            destinations_vues[cible] = f"{dossier_rel}/{p.name}"
            taches.append((p, cible, f"{dossier_rel}/{p.name}"))

        # Second fichier tiré d'un même original (planches de deux panonceaux).
        par_cle = {c.relative_to(dossier_sortie).as_posix(): (s, o) for s, c, o in taches}
        for ajout, origine in corrections_signaux.DECOUPES.items():
            if origine not in par_cle:
                raise RuntimeError(f"Planche à découper introuvable : {origine}")
            src, source_cerema = par_cle[origine]
            taches.append((src, dossier_sortie / ajout, source_cerema))

    entrees_catalogue: list[dict] = []
    octets_avant = 0
    octets_apres = 0
    nb_fonds_blancs = 0
    nb_rectangles = 0
    nb_complements = 0
    nb_completes = 0
    nb_cadres = 0
    nb_corriges = 0
    cles_vues: set[str] = set()

    for src, cible, source_cerema in taches:
        brut = src.read_bytes()
        octets_avant += len(brut)
        try:
            root = ET.fromstring(brut)
        except ET.ParseError as exc:
            raise RuntimeError(f"XML invalide dans {source_cerema} : {exc}") from exc

        avant = compter_primitives_visibles(root)
        total_avant = sum(avant.values())
        if total_avant < 1:
            raise RuntimeError(f"Aucune primitive graphique visible dans {source_cerema}")

        # Fond traité par la table explicite : une détection automatique prendrait ensuite la
        # plaque elle-même pour un fond.
        cle = cible.relative_to(dossier_sortie).as_posix()
        fond_supprime = nettoyer_arbre(root, detecter_fond=cle not in RECTANGLES_A_RETIRER)
        if fond_supprime:
            nb_fonds_blancs += 1
        cles_vues.add(cle)
        retires, ajoutes = completer_fonds_blancs(root, cle, args.en_place)
        nb_rectangles += retires
        nb_complements += ajoutes
        cadre_elargi = corriger_cadre(root, cle)
        nb_cadres += cadre_elargi
        variation = corrections_signaux.appliquer(root, cle)
        corrections_signaux.mettre_a_l_echelle(root, cle)
        apres = compter_primitives_visibles(root)

        attendu = dict(avant)
        for balise, n in variation.items():
            attendu[balise] = attendu.get(balise, 0) + n
            if attendu[balise] == 0:
                del attendu[balise]
        delta = ajoutes - retires - int(fond_supprime)
        if delta:
            attendu["path"] = attendu.get("path", 0) + delta
            if attendu["path"] == 0:
                del attendu["path"]
        if apres != attendu:
            raise RuntimeError(
                f"Divergence de primitives pour {source_cerema} : "
                f"attendu={attendu}, apres={apres} (fond_supprime={fond_supprime}, retirés={retires}, ajoutés={ajoutes})"
            )

        propre = normaliser_xml(root)
        octets_apres += len(propre)
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_bytes(propre)

        texte_propre = propre.decode("utf-8")
        sous_dossier_cible = cible.parent.relative_to(dossier_sortie).as_posix()
        parties_cat = sous_dossier_cible.split("/", 1)
        categorie = parties_cat[0]
        sous_categorie = parties_cat[1] if len(parties_cat) > 1 else None

        largeur_mm = extraire_mm(root.attrib.get("width"))
        hauteur_mm = extraire_mm(root.attrib.get("height"))
        couleurs = extraire_couleurs(texte_propre)
        contient_texte = apres.get("text", 0) > 0
        contient_image = apres.get("image", 0) > 0

        complete, corrige = cle in CLES_COMPLETEES, cle in CLES_CORRIGEES
        note = note_corrections(cle) or None

        entree: dict = {
            "code": cible.stem,
            "categorie": categorie,
            "sous_categorie": sous_categorie,
            "chemin": cible.as_posix(),
            "source_cerema": source_cerema,
            "largeur_mm_svg": largeur_mm,
            "hauteur_mm_svg": hauteur_mm,
            "viewbox": root.attrib.get("viewBox"),
            "couleurs": couleurs,
            "contient_texte": contient_texte,
            "contient_image_matricielle": contient_image,
            "taille_octets": len(propre),
            "sha256": hashlib.sha256(propre).hexdigest(),
        }
        if note:
            entree["note"] = note
        if complete:
            entree["complete_hors_cerema"] = True
            nb_completes += 1
        if corrige:
            entree["corrige_hors_cerema"] = True
            nb_corriges += 1
        entrees_catalogue.append(entree)

    inconnues = (CLES_COMPLETEES | CLES_CORRIGEES | set(RECTANGLES_A_RETIRER)) - cles_vues
    if inconnues:
        raise RuntimeError(f"Fichier(s) à compléter introuvable(s) : {sorted(inconnues)}")

    entrees_catalogue.sort(key=lambda e: e["chemin"])
    taille_brute_finale = taille_brute_totale if args.en_place and taille_brute_totale else octets_avant
    catalogue = {
        "source": source_meta,
        "nombre_signaux": len(entrees_catalogue),
        "taille_brute_octets": taille_brute_finale,
        "taille_nettoyee_octets": octets_apres,
        "signaux": entrees_catalogue,
    }
    chemin_catalogue.parent.mkdir(parents=True, exist_ok=True)
    chemin_catalogue.write_text(
        json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    gain = (1.0 - octets_apres / taille_brute_finale) * 100.0 if taille_brute_finale else 0.0
    print(
        f"Nettoyage réussi : {len(entrees_catalogue)} signaux SVG, "
        f"{nb_fonds_blancs} fond(s) blanc(s) parasite(s) retiré(s), "
        f"{nb_rectangles} rectangle(s) de fond déclaré(s) retiré(s), "
        f"{nb_complements} fond(s) blanc(s) ajouté(s), {nb_completes} fichier(s) complété(s), "
        f"{nb_cadres} cadre(s) corrigé(s), {nb_corriges} dessin(s) corrigé(s), "
        f"{taille_brute_finale / 1e6:.2f} Mo → {octets_apres / 1e6:.2f} Mo (−{gain:.1f} %)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
