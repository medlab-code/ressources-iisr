# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Lot de panneaux de démonstration et catalogue `donnees/catalogue-direction.json`."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import xml.etree.ElementTree as ET

from .cartouches import generer_cartouche
from .constantes import MM_REEL_PAR_MM_SVG, RACINE
from .d21 import LameD21, generer_d21_ensemble
from .d29 import PanneauD29, generer_d29
from .d31 import generer_d31
from .d32 import generer_d32
from .d41 import generer_d41
from .d42 import BlocD42, BrancheD42, generer_d42
from .d43 import RegistreD43, generer_d43
from .d44 import generer_d44, generer_d45, generer_d46, generer_d47
from .d48 import LigneD48, generer_d48
from .d50 import DirectionD52, generer_d51, generer_d52
from .d60 import RegistreD60, generer_d60
from .d63 import generer_d63
from .d70 import (
    generer_d69a,
    generer_d69b,
    generer_d71,
    generer_d72,
    generer_d73,
    generer_d74,
    generer_d79a,
    generer_d79b,
)
from .da30 import generer_da31, generer_da32, generer_da41
from .dc import generer_local, lire_panneau
from .dp import generer_dp
from .dv import (
    PanneauDv,
    generer_dv11,
    generer_dv12,
    generer_dv21,
    generer_dv21c,
    generer_dv42,
    generer_dv43,
    generer_dv43_fleche,
    generer_dv44,
    generer_dv61,
)
from .e37 import generer_e37, generer_e39
from .e50 import generer_e50, generer_e51
from .eb import generer_eb
from .h import PanneauH20, generer_h11, generer_h12, generer_h13, generer_h20, generer_h30
from .localisation import generer_e30, generer_e33, generer_e34, generer_e36, generer_e38
from .trace import ecrire_svg

COULEUR_RE = re.compile(r"#[0-9a-fA-F]{6}")


def produire_lot_defaut() -> None:
    """Génère les 168 panneaux directionnels de démonstration et `donnees/catalogue-direction.json`."""
    dossier = RACINE / "direction"
    catalogue_path = RACINE / "donnees" / "catalogue-direction.json"

    taches: list[tuple[str, str, str, str, tuple[str, dict]]] = [
        # Cartouches E41–E47 (10)
        ("E41_E15", "cartouche", "direction/cartouches/E41_E15.svg", 'cartouche "E 15" --hc 100', generer_cartouche("E 15", 100.0)),
        ("E42_A31", "cartouche", "direction/cartouches/E42_A31.svg", 'cartouche "A 31" --hc 100', generer_cartouche("A 31", 100.0)),
        ("E42_N74", "cartouche", "direction/cartouches/E42_N74.svg", 'cartouche "N 74" --hc 100', generer_cartouche("N 74", 100.0)),
        ("E43_D974", "cartouche", "direction/cartouches/E43_D974.svg", 'cartouche "D 974" --hc 100', generer_cartouche("D 974", 100.0)),
        ("E44_C4", "cartouche", "direction/cartouches/E44_C4.svg", 'cartouche "C 4" --hc 100', generer_cartouche("C 4", 100.0)),
        ("E44_R2", "cartouche", "direction/cartouches/E44_R2.svg", 'cartouche "R 2" --hc 100', generer_cartouche("R 2", 100.0)),
        ("E45_F7", "cartouche", "direction/cartouches/E45_F7.svg", 'cartouche "F 7" --hc 100', generer_cartouche("F 7", 100.0)),
        ("E47_M974", "cartouche", "direction/cartouches/E47_M974.svg", 'cartouche "M 974" --hc 100', generer_cartouche("M 974", 100.0)),
        ("E46_rocade", "cartouche", "direction/cartouches/E46_rocade.svg", 'cartouche "{SU4}" --hc 100', generer_cartouche("{SU4}", 100.0)),
        ("E46_rocade_de_Dijon", "cartouche", "direction/cartouches/E46_rocade_de_Dijon.svg", 'cartouche "{SU4} rocade de Dijon" --hc 100', generer_cartouche("{SU4} rocade de Dijon", 100.0)),
        # Panneaux D21a / D21b et ensembles (6)
        (
            "D21a_vert_droite_BEAUNE",
            "d21",
            "direction/d21/D21a_vert_droite_BEAUNE.svg",
            'd21 --sens droite --hb 100 --lame "vert:CHALON S/ SAÔNE:48\\nBEAUNE:18"',
            generer_d21_ensemble([LameD21("vert", ["CHALON S/ SAÔNE:48", "BEAUNE:18"])], "droite", 100.0),
        ),
        (
            "D21a_blanc_gauche_NUITS",
            "d21",
            "direction/d21/D21a_blanc_gauche_NUITS.svg",
            'd21 --sens gauche --hb 100 --lame "blanc:NUITS S^T GEORGES:6\\n~zone d\'activités:1,5"',
            generer_d21_ensemble([LameD21("blanc", ["NUITS S^T GEORGES:6", "~zone d'activités:1,5"])], "gauche", 100.0),
        ),
        (
            "D21b_bleu_droite_A31",
            "d21",
            "direction/d21/D21b_bleu_droite_A31.svg",
            'd21 --sens droite --hb 100 --cartouche "D 974" --lame "bleu:~A 31 {SC17}"',
            generer_d21_ensemble([LameD21("bleu", ["~A 31 {SC17}"])], "droite", 100.0, ["D 974"]),
        ),
        (
            "D21b_jaune_droite_BIS",
            "d21",
            "direction/d21/D21b_jaune_droite_BIS.svg",
            'd21 --sens droite --hb 100 --lame "jaune:{SU2} AUTUN"',
            generer_d21_ensemble([LameD21("jaune", ["{SU2} AUTUN"])], "droite", 100.0),
        ),
        (
            "D21a_ensemble_D974_droite",
            "d21",
            "direction/d21/D21a_ensemble_D974_droite.svg",
            'd21 --sens droite --hb 100 --cartouche "D 974" --lame "vert:CHALON S/ SAÔNE:52\\nBEAUNE:22" --lame "blanc:NUITS S^T GEORGES:6\\nVOSNE-ROMANÉE:3"',
            generer_d21_ensemble(
                [
                    LameD21("vert", ["CHALON S/ SAÔNE:52", "BEAUNE:22"]),
                    LameD21("blanc", ["NUITS S^T GEORGES:6", "VOSNE-ROMANÉE:3"]),
                ],
                "droite",
                100.0,
                ["D 974"],
            ),
        ),
        (
            "D21b_ensemble_E23_N57_gauche",
            "d21",
            "direction/d21/D21b_ensemble_E23_N57_gauche.svg",
            'd21 --sens gauche --hb 100 --cartouche "E 23" --cartouche "N 57" --lame "bleu:~A 36 {SC17}" --lame "vert:BESANÇON"',
            generer_d21_ensemble(
                [
                    LameD21("bleu", ["~A 36 {SC17}"]),
                    LameD21("vert", ["BESANÇON"]),
                ],
                "gauche",
                100.0,
                ["E 23", "N 57"],
            ),
        ),
        # Présignalisation courante D43 (2)
        (
            "D43_carrefour",
            "d43",
            "direction/d43/D43_carrefour.svg",
            'd43 --hb 100 --registre "vert:haut:DIJON" --registre "blanc:droite:NUITS S^T GEORGES\\n~zone artisanale" --registre "blanc:gauche:CHAMBŒUF"',
            generer_d43(
                [
                    RegistreD43("vert", "haut", ["DIJON"]),
                    RegistreD43("blanc", "droite", ["NUITS S^T GEORGES", "~zone artisanale"]),
                    RegistreD43("blanc", "gauche", ["CHAMBŒUF"]),
                ],
                100.0,
            ),
        ),
        (
            "D43_rabattement_A31",
            "d43",
            "direction/d43/D43_rabattement_A31.svg",
            'd43 --hb 100 --registre "bleu:haut-droite:~A 31 {SC17}" --registre "vert:haut:BEAUNE"',
            generer_d43(
                [
                    RegistreD43("bleu", "haut-droite", ["~A 31 {SC17}"]),
                    RegistreD43("vert", "haut", ["BEAUNE"]),
                ],
                100.0,
            ),
        ),
        # Diagrammatiques D42b / D42a (3)
        (
            "D42b_giratoire_3branches",
            "d42",
            "direction/d42/D42b_giratoire_3branches.svg",
            'd42b --hb 100 --distance "150 m" --branche="-90:blanc:AUTUN" --branche "0:vert:DIJON" --branche "90:bleu:~A 31 {SC17}" --branche "90:blanc:GEVREY-CHAMBERTIN"',
            generer_d42(
                [
                    BrancheD42(-90.0, [BlocD42("blanc", ["AUTUN"])]),
                    BrancheD42(0.0, [BlocD42("vert", ["DIJON"])]),
                    BrancheD42(90.0, [BlocD42("bleu", ["~A 31 {SC17}"]), BlocD42("blanc", ["GEVREY-CHAMBERTIN"])]),
                ],
                True,
                100.0,
                "150 m",
            ),
        ),
        (
            "D42b_giratoire_4branches",
            "d42",
            "direction/d42/D42b_giratoire_4branches.svg",
            'd42b --hb 100 --distance "100 m" --branche="-90:blanc:NOLAY" --branche="-35:vert:BEAUNE" --branche "35:vert:DIJON" --branche "90:blanc:SEURRE\\n~zone industrielle"',
            generer_d42(
                [
                    BrancheD42(-90.0, [BlocD42("blanc", ["NOLAY"])]),
                    BrancheD42(-35.0, [BlocD42("vert", ["BEAUNE"])]),
                    BrancheD42(35.0, [BlocD42("vert", ["DIJON"])]),
                    BrancheD42(90.0, [BlocD42("blanc", ["SEURRE", "~zone industrielle"])]),
                ],
                True,
                100.0,
                "100 m",
            ),
        ),
        (
            "D42a_carrefour_croix",
            "d42",
            "direction/d42/D42a_carrefour_croix.svg",
            'd42a --hb 100 --distance "150 m" --branche="-90:blanc:NOLAY\\n~hôpital" --branche "0:vert:BEAUNE" --branche "90:blanc:SEURRE"',
            generer_d42(
                [
                    BrancheD42(-90.0, [BlocD42("blanc", ["NOLAY", "~hôpital"])]),
                    BrancheD42(0.0, [BlocD42("vert", ["BEAUNE"])]),
                    BrancheD42(90.0, [BlocD42("blanc", ["SEURRE"])]),
                ],
                False,
                100.0,
                "150 m",
            ),
        ),
    ]

    # Panneaux de confirmation D61 / D62 (6)
    exemples_d60: list[tuple[str, str, float, list[str], list[RegistreD60], dict]] = [
        ("D61a_D974", "D61a", 100.0, ["D 974"],
         [RegistreD60("vert", ["BEAUNE:38"]), RegistreD60("blanc", ["NUITS S^T GEORGES:22", "GEVREY-CHAMBERTIN:12"])], {}),
        ("D61b_A31", "D61b", 200.0, ["E 17", "A 31"],
         [RegistreD60("bleu", ["BEAUNE:38"]), RegistreD60("bleu", ["NUITS S^T GEORGES:22"])], {}),
        ("D62a_M274", "D62a", 100.0, ["M 274", "{SU4}"],
         [RegistreD60("vert", ["BEAUNE"]), RegistreD60("blanc", ["CHENÔVE", "LONGVIC"])], {}),
        ("D62b_A38", "D62b", 250.0, ["A 38"],
         [RegistreD60("bleu", ["DIJON"]), RegistreD60("bleu", ["SOMBERNON"])], {}),
        ("D62c_A31", "D62c", 250.0, ["E 17", "A 31"],
         [RegistreD60("bleu", ["DIJON"]), RegistreD60("bleu", ["NUITS S^T GEORGES"])], {"nb_fleches": 2}),
        ("D62d_A6", "D62d", 250.0, ["E 15", "A 6"],
         [RegistreD60("bleu", ["BEAUNE"])], {"nb_fleches": 2, "sens_fleches": "gauche"}),
    ]  # fmt: skip
    for code, type_d60, hb, carts, regs, options in exemples_d60:
        cmd = f"{type_d60.lower()} --hb {hb:g}"
        cmd += "".join(f' --cartouche "{c}"' for c in carts)
        cmd += "".join(f' --registre "{r.fond}:' + "\\n".join(r.mentions) + '"' for r in regs)
        if options:
            cmd += f" --fleches {options['nb_fleches']}"
        if "sens_fleches" in options:
            cmd += f" --sens-fleches {options['sens_fleches']}"
        taches.append((code, "d60", f"direction/d60/{code}.svg", cmd, generer_d60(type_d60, regs, hb, carts, **options)))

    # Signalisation avancée D31d à D31f (3)
    exemples_d31: list[tuple[str, str, float, str | None, list[str], list[RegistreD60]]] = [
        ("D31d_Nuits", "D31d", 250.0, "1", [], [RegistreD60("blanc", ["NUITS S^T GEORGES"])]),
        ("D31e_D974", "D31e", 100.0, None, ["D 974"],
         [RegistreD60("vert", ["LANGRES"]), RegistreD60("blanc", ["NORGES LA VILLE"])]),
        ("D31f_A31", "D31f", 250.0, None, ["E 17", "A 31"], [RegistreD60("bleu", ["NANCY", "DIJON"])]),
    ]  # fmt: skip
    for code, type_d31, hb, numero, encarts, regs in exemples_d31:
        cmd = f"{type_d31.lower()} --hb {hb:g}" + (f" --sortie-numero {numero}" if numero else "")
        cmd += "".join(f' --encart "{e}"' for e in encarts)
        cmd += "".join(f' --registre "{r.fond}:' + "\\n".join(r.mentions) + '"' for r in regs)
        svg_meta = generer_d31(type_d31, regs, hb, numero, encarts)
        taches.append((code, "d31", f"direction/d31/{code}.svg", cmd, svg_meta))

    # Signalisation avancée d'aire D32a et D32b (2)
    exemples_d32: list[tuple[str, str, float, str]] = [
        ("D32a_aire_du_Val_Suzon", "D32a", 100.0, "aire du\nVal Suzon"),
        ("D32b_aire_de_Gevrey_Chambertin", "D32b", 250.0, "aire de\nGevrey Chambertin"),
    ]
    for code, type_d32, hb, texte in exemples_d32:
        cmd = f'{type_d32.lower()} "' + texte.replace("\n", "\\n") + f'" --hb {hb:g}'
        taches.append((code, "d32", f"direction/d32/{code}.svg", cmd, generer_d32(type_d32, texte, hb)))

    # Affectation de voie Da31a à Da31f (6)
    exemples_da31: list[tuple[str, str, float, str | None, list[str], list[RegistreD60], int]] = [
        ("Da31a_Nuits", "Da31a", 250.0, "1", [], [RegistreD60("blanc", ["NUITS S^T GEORGES"])], 1),
        ("Da31b_D974", "Da31b", 100.0, None, ["D 974"],
         [RegistreD60("vert", ["LANGRES"]), RegistreD60("blanc", ["NORGES LA VILLE"])], 2),
        ("Da31c_A31", "Da31c", 250.0, None, ["E 17", "A 31"], [RegistreD60("bleu", ["NANCY", "DIJON"])], 2),
        ("Da31d_Nuits", "Da31d", 250.0, "1", [], [RegistreD60("blanc", ["NUITS S^T GEORGES"])], 1),
        ("Da31e_D974", "Da31e", 100.0, None, ["D 974"],
         [RegistreD60("vert", ["BEAUNE"]), RegistreD60("blanc", ["SAVIGNY LES BEAUNE"])], 1),
        ("Da31f_A6", "Da31f", 250.0, None, ["A 6"],
         [RegistreD60("bleu", ["PARIS"]), RegistreD60("bleu", ["AUXERRE"])], 1),
    ]  # fmt: skip
    for code, type_da31, hb, numero, carts, regs, nb in exemples_da31:
        cmd = f"{type_da31.lower()} --hb {hb:g}" + (f" --sortie-numero {numero}" if numero else "")
        cmd += "".join(f' --cartouche "{c}"' for c in carts)
        cmd += "".join(f' --registre "{r.fond}:' + "\\n".join(r.mentions) + '"' for r in regs)
        cmd += f" --fleches {nb}"
        svg_meta = generer_da31(type_da31, regs, hb, numero, carts, nb_fleches=nb)
        taches.append((code, "da30", f"direction/da30/{code}.svg", cmd, svg_meta))

    # Affectation de voie vers une aire Da32a et Da32b (2)
    exemples_da32: list[tuple[str, str, float, str]] = [
        ("Da32a_aire_du_Val_Suzon", "Da32a", 100.0, "aire du\nVal Suzon"),
        ("Da32b_aire_de_Gevrey_Chambertin", "Da32b", 250.0, "aire de\nGevrey Chambertin"),
    ]
    for code, type_da32, hb, texte in exemples_da32:
        cmd = f'{type_da32.lower()} "' + texte.replace("\n", "\\n") + f'" --hb {hb:g}'
        taches.append((code, "da30", f"direction/da30/{code}.svg", cmd, generer_da32(type_da32, texte, hb)))

    # Présignalisation D41a à D41c (3)
    exemples_d41: list[tuple[str, str, float, str, str | None, list[str], list[RegistreD60]]] = [
        ("D41a_Nuits", "D41a", 250.0, "1000 m", "1", [], [RegistreD60("blanc", ["NUITS S^T GEORGES"])]),
        ("D41b_D974", "D41b", 100.0, "800 m", None, ["D 974"],
         [RegistreD60("vert", ["LANGRES"]), RegistreD60("blanc", ["NORGES LA VILLE"])]),
        ("D41c_A6", "D41c", 250.0, "1000 m", None, ["A 6"],
         [RegistreD60("bleu", ["PARIS"]), RegistreD60("bleu", ["AUXERRE"])]),
    ]  # fmt: skip
    for code, type_d41, hb, distance, numero, encarts, regs in exemples_d41:
        cmd = f'{type_d41.lower()} --hb {hb:g} --distance "{distance}"' + (f" --sortie-numero {numero}" if numero else "")
        cmd += "".join(f' --encart "{e}"' for e in encarts)
        cmd += "".join(f' --registre "{r.fond}:' + "\\n".join(r.mentions) + '"' for r in regs)
        svg_meta = generer_d41(type_d41, regs, hb, distance, numero, encarts)
        taches.append((code, "d41", f"direction/d41/{code}.svg", cmd, svg_meta))

    # Registres jaunes d'itinéraire « S » et « Bis » (2)
    nuits = [RegistreD60("blanc", ["NUITS S^T GEORGES"])]
    taches.append((
        "D31d_Nuits_S1", "d31", "direction/d31/D31d_Nuits_S1.svg",
        'd31d --hb 250 --sortie-numero 1 --registre "blanc:NUITS S^T GEORGES" --itineraire-s 1',
        generer_d31("D31d", nuits, 250.0, "1", itineraire_s="1"),
    ))  # fmt: skip
    taches.append((
        "D41a_Nuits_Bis", "d41", "direction/d41/D41a_Nuits_Bis.svg",
        'd41a --hb 250 --distance "1000 m" --sortie-numero 1 --registre "blanc:NUITS S^T GEORGES" --bis "CHALON"',
        generer_d41("D41a", nuits, 250.0, "1000 m", "1", bis=["CHALON"]),
    ))  # fmt: skip

    # D42b avec encart cyclable Dv44 (1)
    taches.append((
        "D42b_Beaune_velo", "d42", "direction/d42/D42b_Beaune_velo.svg",
        'd42b --hb 100 --distance "150 m" --branche="-90:blanc:SAVIGNY LES BEAUNE" --branche "0:vert:BEAUNE" '
        '--branche "0:velo:~Voie des Vignes" --branche "90:blanc:POMMARD"',
        generer_d42(
            [
                BrancheD42(-90.0, [BlocD42("blanc", ["SAVIGNY LES BEAUNE"])]),
                BrancheD42(0.0, [BlocD42("vert", ["BEAUNE"]), BlocD42("velo", ["~Voie des Vignes"])]),
                BrancheD42(90.0, [BlocD42("blanc", ["POMMARD"])]),
            ],
            True,
            100.0,
            "150 m",
        ),
    ))  # fmt: skip

    # D48b avec mentions de direction (1)
    lignes_dir = [
        LigneD48("2 km", 1, 2),
        LigneD48("27 km", 1, 2, "A 6", "PARIS"),
        LigneD48("35 km", 1, 2, "A 31", "DIJON"),
    ]
    taches.append((
        "D48b_direction", "d48", "direction/d48/D48b_direction.svg",
        'd48b --hb 250 --ligne "2 km|1|2" --ligne "27 km|1|2|A 6|PARIS" --ligne "35 km|1|2|A 31|DIJON"',
        generer_d48("D48b", lignes_dir, 250.0),
    ))  # fmt: skip

    # Présignalisation d'affectation de voie Da41a à Da41f (6) : contenus des Da31 ci-dessus.
    distances_da41 = ("600 m", "300 m", "500 m", "200 m", "200 m", "250 m")
    for (code_da31, type_da31, hb, numero, carts, regs, nb), distance in zip(exemples_da31, distances_da41):
        code, type_da41 = code_da31.replace("Da3", "Da4"), type_da31.replace("Da3", "Da4")
        cmd = f'{type_da41.lower()} --hb {hb:g} --distance "{distance}"' + (f" --sortie-numero {numero}" if numero else "")
        cmd += "".join(f' --cartouche "{c}"' for c in carts)
        cmd += "".join(f' --registre "{r.fond}:' + "\\n".join(r.mentions) + '"' for r in regs)
        cmd += f" --fleches {nb}"
        svg_meta = generer_da41(type_da41, regs, hb, distance, numero, carts, nb_fleches=nb)
        taches.append((code, "da41", f"direction/da41/{code}.svg", cmd, svg_meta))
    regs_aire = [RegistreD60("vert", ["DIJON"]), RegistreD60("blanc", ["NUITS S^T GEORGES"])]
    taches.append((
        "Da41a_Gevrey_aire", "da41", "direction/da41/Da41a_Gevrey_aire.svg",
        'da41a --hb 250 --distance "600 m" --sortie-numero 1 --cartouche "D 974" --registre "vert:DIJON" '
        '--registre "blanc:NUITS S^T GEORGES" --aire "aire de Gevrey" --fleches 2',
        generer_da41("Da41a", regs_aire, 250.0, "600 m", "1", ["D 974"], nb_fleches=2, aire="aire de Gevrey"),
    ))  # fmt: skip

    # Panneaux d'avertissement D51 / Da51 (6) et D52 / Da52 (5)
    aire = "aire de\nGevrey Chambertin"
    exemples_d51: list[tuple[str, str, list[str], str, str | None]] = [
        ("D51c_Nuits", "D51c", ["1"], "2000 m", None),
        ("D51cr_Gevrey", "D51cr", ["1"], "2000 m", aire),
        ("D51d_Nuits", "D51d", ["2", "1"], "2000 m", None),
        ("D51dr_Gevrey", "D51dr", ["2", "1"], "2000 m", aire),
        ("Da51b_Nuits", "Da51b", ["1"], "1000 m", None),
        ("Da51br_Gevrey", "Da51br", ["1"], "1000 m", aire),
    ]
    for code, type_d51, numeros, distance, texte_aire in exemples_d51:
        cmd = f'{type_d51.lower()} --hb 250 --distance "{distance}"' + "".join(f" --sortie-numero {n}" for n in numeros)
        if texte_aire:
            cmd += ' --aire "' + texte_aire.replace("\n", "\\n") + '"'
        svg_meta = generer_d51(type_d51, numeros, distance, 250.0, aire=texte_aire)
        taches.append((code, "d50", f"direction/d50/{code}.svg", cmd, svg_meta))

    a6 = (["A 6"], "bleu", "PARIS"), (["E 17", "A 31"], "bleu", "DIJON")
    d974 = (["D 974"], "vert", "LANGRES"), (["A 31"], "bleu", "NANCY")
    exemples_d52: list[tuple[str, str, tuple, str, str | None]] = [
        ("D52a_A6", "D52a", a6, "2000 m", None),
        ("D52b_D974", "D52b", d974, "2000 m", None),
        ("D52c_A6", "D52c", a6, "2000 m", "24"),
        ("Da52a_A6", "Da52a", a6, "1000 m", None),
        ("Da52b_D974", "Da52b", d974, "1000 m", None),
    ]
    for code, type_d52, directions, distance, numero in exemples_d52:
        cmd = f'{type_d52.lower()} --hb 250 --distance "{distance}"' + (f" --sortie-numero {numero}" if numero else "")
        for nom, (routes, fond, mention) in zip(("principale", "branche"), directions):
            cmd += "".join(f' --{nom}-route "{r}"' for r in routes) + f' --{nom} "{fond}:{mention}"'
        principale, branche = (DirectionD52(routes, [RegistreD60(fond, [m])]) for routes, fond, m in directions)
        svg_meta = generer_d52(type_d52, principale, branche, distance, numero, 250.0)
        taches.append((code, "d50", f"direction/d50/{code}.svg", cmd, svg_meta))

    # Signal dynamique incorporé (arrêté du 4 septembre 2025 ; IISR-9, annexe 2)
    cmd = 'd52a --hb 250 --distance "2000 m" --signal XB13'
    for nom, (routes, fond, mention) in zip(("principale", "branche"), a6):
        cmd += "".join(f' --{nom}-route "{r}"' for r in routes) + f' --{nom} "{fond}:{mention}"'
    principale, branche = (DirectionD52(routes, [RegistreD60(fond, [m])]) for routes, fond, m in a6)
    svg_meta = generer_d52("D52a", principale, branche, "2000 m", None, 250.0, signal="XB13")
    taches.append(("D52a_A6_XB13", "d50", "direction/d50/D52a_A6_XB13.svg", cmd, svg_meta))

    # Village étape D44 et D45 (4), aires D46 (2) et péage D47 (4)
    services = ["CE16", "CE17", "CE3a", "CE23", "CE25", "CE24"]
    cmd_ce = [f" --ce {c}" for c in services]
    taches.append((
        "D44_Pouilly", "d44", "direction/d44/D44_Pouilly.svg",
        'd44 "POUILLY EN AUXOIS" --hb 250 --sortie-numero 24 --distance "1500 m"' + "".join(cmd_ce),
        generer_d44("POUILLY EN AUXOIS", "1500 m", services, "24", 250.0),
    ))  # fmt: skip
    taches.append((
        "D45_Pouilly", "d44", "direction/d44/D45_Pouilly.svg",
        'd45 "POUILLY EN AUXOIS" --hb 250 --cartouche "A 6" --distance "20 km"' + "".join(cmd_ce[:3]),
        generer_d45("POUILLY EN AUXOIS", ["A 6"], "20 km", services[:3], 250.0),
    ))  # fmt: skip
    # Village étape sur route bidirectionnelle (arrêté du 4 septembre 2025)
    services = ["CE16", "CE17", "CE3a", "CE23", "CE15a", "CE24"]
    cmd_ce = [f" --ce {c}" for c in services]
    taches.append((
        "D44_Arnay", "d44", "direction/d44/D44_Arnay.svg",
        'd44 "ARNAY LE DUC" --hb 160 --encart "N 81" --distance "500 m"' + "".join(cmd_ce),
        generer_d44("ARNAY LE DUC", "500 m", services, None, 160.0, encarts=["N 81"]),
    ))  # fmt: skip
    taches.append((
        "D45_Arnay", "d44", "direction/d44/D45_Arnay.svg",
        'd45 "ARNAY LE DUC" --hb 160 --cartouche "N 81" --distance "10 km"' + "".join(cmd_ce[:3]),
        generer_d45("ARNAY LE DUC", ["N 81"], "10 km", services[:3], 160.0),
    ))  # fmt: skip
    for code, type_d46, texte, distance, hb in (
        ("D46a_Gevrey", "D46a", "aire de\nGevrey Chambertin", "2000 m", 250.0),
        ("D46b_Val_Suzon", "D46b", "aire du\nVal Suzon", "1500 m", 100.0),
    ):
        cmd = f'{type_d46.lower()} "' + texte.replace("\n", "\\n") + f'" --hb {hb:g} --distance "{distance}"'
        svg_meta = generer_d46(type_d46, texte, distance, hb_mm=hb)
        taches.append((code, "d44", f"direction/d44/{code}.svg", cmd, svg_meta))
    exemples_d47: list[tuple[str, str, str | None, str | None, str]] = [
        ("D47a_flux_libre", "D47a", "2500 m", "en flux libre", "mode"),
        ("D47b_Dijon", "D47b", "2000 m", "de Dijon sud", "nom"),
        ("D47c", "D47c", "1000 m", None, ""),
        ("D47d", "D47d", None, None, ""),
    ]
    for code, type_d47, distance, complement, option in exemples_d47:
        cmd = f"{type_d47.lower()} --hb 250" + (f' --{option} "{complement}"' if complement else "")
        cmd += f' --distance "{distance}"' if distance else ""
        svg_meta = generer_d47(type_d47, distance, complement=complement, hb_mm=250.0)
        taches.append((code, "d44", f"direction/d44/{code}.svg", cmd, svg_meta))

    # Aires de service D48a à D48c (3)
    exemples_d48: list[tuple[str, str, list[LigneD48]]] = [
        ("D48a", "D48a", [LigneD48("2 km", 1, 2), LigneD48("30 km", 1, 2)]),
        ("D48b_A6", "D48b",
         [LigneD48("2 km", 1, 2), LigneD48("30 km", 1, 2, "A 6"), LigneD48("33 km", 1, 2, "A 31")]),
        ("D48c_A31", "D48c", [LigneD48("49 km", 1, 2, "A 31")]),
    ]  # fmt: skip
    for code, type_d48, lignes in exemples_d48:
        cmd = f"{type_d48.lower()} --hb 250" + "".join(
            f' --ligne "{l.distance}|{l.carburant}|{l.restauration}' + (f"|{l.route}" if l.route else "") + '"'
            for l in lignes
        )
        svg_meta = generer_d48(type_d48, lignes, 250.0)
        taches.append((code, "d48", f"direction/d48/{code}.svg", cmd, svg_meta))

    # Panneaux de localisation E31 / E32 (6)
    exemples_e30: list[tuple[str, str, list[str], str | None]] = [
        ("E31_combe_Lavaux", "E31", ["combe Lavaux"], None),
        ("E31_foret_de_Citeaux", "E31", ["forêt", "de Cîteaux"], None),
        ("E31_mont_Afrique", "E31", ["mont Afrique", "~~altitude 600 m"], None),
        ("E31_Clos_de_Vougeot", "E31", ["Clos", "de Vougeot"], "ID16a"),
        ("E31_rocade_de_Dijon", "E31", ["rocade", "de Dijon"], "SU4"),
        ("E32_La_Saone", "E32", ["La Saône"], None),
    ]
    for code, type_e30, textes, symbole in exemples_e30:
        cmd = f'{type_e30.lower()} "' + "\\n".join(textes) + '" --hb 100' + (f" --symbole {symbole}" if symbole else "")
        taches.append((code, "e30", f"direction/e30/{code}.svg", cmd, generer_e30(type_e30, textes, 100.0, symbole)))

    # Espaces protégés E33a / E33b (5)
    exemples_e33: list[tuple[str, str, list[str], str]] = [
        ("E33a_PNR_Morvan", "E33a", ["PARC NATUREL RÉGIONAL", "_DU_ MORVAN"], "ID15a22"),
        ("E33a_Parc_national_de_forets", "E33a", ["PARC NATIONAL", "_DE_ FORÊTS"], "ID15b"),
        ("E33a_reserve_combe_Lavaux", "E33a", ["RÉSERVE NATURELLE", "_DE LA_ COMBE LAVAUX"], "ID15c"),
        ("E33a_Marais_poitevin", "E33a", ["MARAIS POITEVIN", "Grand Site de France"], "ID15f"),
        ("E33b_commune_PNR_Morvan", "E33b", ["Commune du", "PARC NATUREL RÉGIONAL", "_DU_ MORVAN"], "ID15a22"),
    ]
    for code, type_e33, textes, ideo in exemples_e33:
        cmd = f'{type_e33.lower()} "' + "\\n".join(textes) + f'" --hb 100 --ideogramme {ideo}'
        taches.append((code, "e30", f"direction/e30/{code}.svg", cmd, generer_e33(type_e33, textes, ideo, 100.0)))

    # Aires E34 (4), département et région E36 (2)
    exemples_e34: list[tuple[str, str, list[str], str | None]] = [
        ("E34a_aire_du_Val_Suzon", "E34a", ["aire du Val Suzon"], None),
        ("E34b_aire_du_Val_Suzon", "E34b", ["aire du Val Suzon"], "D 971"),
        ("E34c_aire_de_Gevrey_Chambertin", "E34c", ["aire de", "Gevrey-Chambertin"], None),
        ("E34d_aire_de_Gevrey_Chambertin", "E34d", ["aire de", "Gevrey-Chambertin"], "A 31"),
    ]
    for code, type_e34, textes, cart in exemples_e34:
        cmd = f'{type_e34.lower()} "' + "\\n".join(textes) + '" --hb 100' + (f' --cartouche "{cart}"' if cart else "")
        taches.append((code, "e30", f"direction/e30/{code}.svg", cmd, generer_e34(type_e34, textes, 100.0, cart)))
    exemples_e36: list[tuple[str, str, list[str]]] = [
        ("E36a_Cote_d_Or", "E36a", ["département", "de la Côte d'Or"]),
        ("E36b_Bourgogne_Franche_Comte", "E36b", ["région", "Bourgogne-Franche-Comté"]),
    ]
    for code, type_e36, textes in exemples_e36:
        cmd = f'{type_e36.lower()} "' + "\\n".join(textes) + '" --hb 100'
        taches.append((code, "e30", f"direction/e30/{code}.svg", cmd, generer_e36(type_e36, textes, 100.0)))

    # Lieux-dits et fermes D29 (2), limite de gestion d'une autoroute E38 (1)
    taches.append((
        "D29a_Changey", "d29", "direction/d29/D29a_Changey.svg",
        'd29a --panneau "droite:Changey|2,5"',
        generer_d29("D29a", [PanneauD29(["Changey|2,5"])]),
    ))  # fmt: skip
    taches.append((
        "D29b_ensemble", "d29", "direction/d29/D29b_ensemble.svg",
        'd29b --panneau "droite:ferme de la Combe" --panneau "gauche:les Avots"',
        generer_d29("D29b", [PanneauD29(["ferme de la Combe"]), PanneauD29(["les Avots"], "gauche")]),
    ))  # fmt: skip
    taches.append((
        "E38_A38", "e30", "direction/e30/E38_A38.svg",
        'e38 "vous entrez sur\\nA 38" "bonne route"',
        generer_e38(["vous entrez sur", "A 38"], "bonne route"),
    ))  # fmt: skip

    # Entrée et sortie d'agglomération EB10 / EB20 (4)
    exemples_eb: list[tuple[str, str, str, dict]] = [
        ("EB10_Beaune", "EB10", "BEAUNE", {"cartouche": "D 974"}),
        ("EB10_Gamay", "EB10", "GAMAY", {"cartouche": "D 906", "commune": "de SAINT-AUBIN"}),
        ("EB10_Orches", "EB10", "ORCHES", {"commune": "de BAUBIGNY", "abrege": True}),
        ("EB20_Nuits_Saint_Georges", "EB20", "NUITS-SAINT-GEORGES", {"cartouche": "D 974"}),
    ]
    for code, type_eb, nom, options in exemples_eb:
        cmd = f'{type_eb.lower()} "{nom}" --hb 100' + "".join(
            f" --{cle}" if valeur is True else f' --{cle} "{valeur}"' for cle, valeur in options.items()
        )
        taches.append((code, "eb", f"direction/eb/{code}.svg", cmd, generer_eb(type_eb, nom, 100.0, **options)))

    # Confirmation D63 (2)
    taches.append((
        "D63c_Nuits", "d63", "direction/d63/D63c_Nuits.svg",
        'd63c --hb 250 --sortie-numero 1 --distance "12" --registre "blanc:NUITS S^T GEORGES"',
        generer_d63("D63c", [RegistreD60("blanc", ["NUITS S^T GEORGES"])], "12", 250.0, "1"),
    ))  # fmt: skip
    taches.append((
        "D63d_A31", "d63", "direction/d63/D63d_A31.svg",
        'd63d --hb 250 --encart "E 17" --encart "A 31" --distance "8" --registre "bleu:NANCY" --registre "bleu:DIJON"',
        generer_d63("D63d", [RegistreD60("bleu", ["NANCY"]), RegistreD60("bleu", ["DIJON"])], "8", 250.0,
                    encarts=["E 17", "A 31"]),
    ))  # fmt: skip

    # Fins d'itinéraire D69 et signalisation complémentaire D71 à D79b (9)
    exemples_d70: list[tuple[str, str, tuple[str, dict]]] = [
        ("D69a_S1", 'd69a --hb 100 --numero 1', generer_d69a("1", 100.0)),
        ("D69b_Dijon", 'd69b --hb 100 --registre "vert:DIJON:17"',
         generer_d69b(RegistreD60("vert", ["DIJON:17"]), 100.0)),
        ("D71_Nuits", 'd71 --hb 250 --mention "NUITS S^T GEORGES" --mention "~gendarmerie"',
         generer_d71(["NUITS S^T GEORGES", "~gendarmerie"], 250.0)),
        ("D72_Dijon", 'd72 "DIJON" --hb 250 --sortie-numero 2 --sortie-numero 3 --sortie-numero 4',
         generer_d72("DIJON", ["2", "3", "4"], 250.0)),
        ("D73_1", 'd73 --hb 250 --sortie-numero 1 --distance "2000 m"', generer_d73("1", "2000 m", 250.0)),
        ("D74a_A6_A31", 'd74a --hb 250 --encart "A 6" --encart "A 31" --distance "3000 m"',
         generer_d74("D74a", "3000 m", ["A 6", "A 31"], 250.0)),
        ("D74b", 'd74b --hb 250 --distance "3000 m"', generer_d74("D74b", "3000 m", hb_mm=250.0)),
        ("D79a_S1", 'd79a --hb 250 --registre "vert:LANGRES" --numero 1',
         generer_d79a([RegistreD60("vert", ["LANGRES"])], "1", 250.0)),
        ("D79b_Troyes", 'd79b --hb 100 --bis "TROYES\\nPARIS" --suivre "vert:MONTBARD"',
         generer_d79b(["TROYES", "PARIS"], RegistreD60("vert", ["MONTBARD"]), 100.0)),
    ]  # fmt: skip
    for code, cmd, svg_meta in exemples_d70:
        taches.append((code, "d70", f"direction/d70/{code}.svg", cmd, svg_meta))

    # Information locale Dc29 et Dc43, piétons Dp29 et Dp43 (4)
    exemples_locaux: list[tuple[str, str, float, list[str]]] = [
        ("Dc29_Beaune", "Dc29", 80.0, [
            "droite:mairie", "droite:Hôtel-Dieu", "gauche:gîte des Vignes|ID18",
        ]),
        ("Dc43_Beaune", "Dc43", 62.5, [
            "haut:office de tourisme|ID6", "gauche:camping municipal|ID8|etoiles=3", "haut-droite:piscine|ID20c",
        ]),
        ("Dp29_Dijon", "Dp29", 50.0, [
            "droite:palais des Ducs|temps=5 min", "droite:gare|temps=18 min", "gauche:les Halles",
        ]),
        ("Dp43_Dijon", "Dp43", 50.0, [
            "droite:palais des Ducs|temps=5 min|fond=brun foncé", "droite:gare|temps=18 min|fond=brun foncé",
            "gauche:les Halles|fond=brun foncé",
        ]),
    ]  # fmt: skip
    for code, type_local, hb, specs in exemples_locaux:
        famille = type_local[:2].lower()
        cmd = f"{type_local.lower()} --hb {hb:g}" + "".join(f' --panneau "{s}"' for s in specs)
        svg_meta = generer_local(type_local, [lire_panneau(s) for s in specs], hb)
        taches.append((code, famille, f"direction/{famille}/{code}.svg", cmd, svg_meta))

    # Jalonnement piétonnier des postes d'appel d'urgence et des issues de secours (4)
    for type_dp, distance in (("Dp1a", "400"), ("Dp1b", "400"), ("Dp2a", "100"), ("Dp2b", "200")):
        code = f"{type_dp}_{distance}"
        cmd = f"{type_dp.lower()} --distance {distance}"
        taches.append((code, "dp", f"direction/dp/{code}.svg", cmd, generer_dp(type_dp, distance)))

    # Œuvres d'art E37 et entrée sur le territoire E39 (3)
    taches.append((
        "E37a_Dijon", "e30", "direction/e30/E37a_Dijon.svg",
        'e37a "L\'Ours blanc" --metier sculpteur --auteur "François Pompon"',
        generer_e37("E37a", "L'Ours blanc", "sculpteur", "François Pompon"),
    ))  # fmt: skip
    taches.append((
        "E37b_Dijon", "e30", "direction/e30/E37b_Dijon.svg",
        'e37b --metier sculpteur --auteur "François Pompon"',
        generer_e37("E37b", None, "sculpteur", "François Pompon"),
    ))  # fmt: skip
    taches.append(("E39_France", "e30", "direction/e30/E39_France.svg", 'e39 "FRANCE"', generer_e39("FRANCE")))

    # Bornes et plaquettes de repérage E50 (18)
    taches.append(("E51_58_5", "e50", "direction/e50/E51_58_5.svg", 'e51 --pr "58,5"', generer_e51("58,5")))
    exemples_e50: list[tuple[str, str, str, str, dict]] = [
        ("E52a_A38", "E52a", "A38", "12", {"sens": "D"}),
        ("E52a_A31_autoroute", "E52a", "A31", "14", {"autoroute": True}),
        ("E52b_A38", "E52b", "A38", "10", {"altitude": "555"}),
        ("E52c_A31", "E52c", "A31", "14,200", {"sens": "G"}),
        ("E53a_D974", "E53a", "D974", "22", {}),
        ("E53b_D971", "E53b", "D971", "13", {"altitude": "512", "cote": True}),
        ("E53c_D974", "E53c", "D974", "24", {"fleche": "gauche"}),
        ("E54a_C6", "E54a", "C6", "13", {}),
        ("E54b_C6", "E54b", "C6", "13", {"altitude": "450"}),
        ("E54c_C8", "E54c", "C8", "5", {"fleche": "gauche"}),
        ("E57a_M974", "E57a", "M974", "46", {}),
        ("E57a_M974_cote", "E57a", "M974", "46", {"cote": True}),
        ("E57a_M274_rocade", "E57a", "M274", "6", {"rocade_sens": "exterieur", "rocade": True}),
        ("E57b_M971", "E57b", "M971", "9", {"altitude": "467"}),
        ("E57b_M971_cote", "E57b", "M971", "9", {"altitude": "467", "cote": True}),
        ("E57c_M974", "E57c", "M974", "48", {"fleche": "gauche"}),
        ("E57c_M274", "E57c", "M274", "6,800", {"rocade_sens": "interieur", "sens": "D"}),
    ]
    for code, type_e50, route, pr, options in exemples_e50:
        cmd = f'{type_e50.lower()} --route "{route}" --pr "{pr}"' + "".join(
            f" --{cle.replace('_', '-')}" if valeur is True else f" --{cle.replace('_', '-')} {valeur}"
            for cle, valeur in options.items()
        )
        taches.append((code, "e50", f"direction/e50/{code}.svg", cmd, generer_e50(type_e50, route, pr, **options)))

    # Signalisation des itinéraires cyclables Dv (15)
    deux = ["BEAUNE|6,5", "~Pommard|2,5"]
    cmd_deux = '--mention "BEAUNE|6,5" --mention "~Pommard|2,5"'
    branches_dv = [
        BrancheD42(-60.0, [BlocD42("velo", ["~Pommard"])]),
        BrancheD42(20.0, [BlocD42("velo", ["BEAUNE", "~Hospices"])]),
        BrancheD42(65.0, [BlocD42("velo", ["~La Gare"])]),
    ]
    cmd_branches = '--branche="-60:~Pommard" --branche "20:BEAUNE\\n~Hospices" --branche "65:~La Gare"'
    exemples_dv: list[tuple[str, str, tuple[str, dict]]] = [
        ("Dv11", "dv11", generer_dv11()),
        ("Dv12_Voie_des_Vignes", 'dv12 "Voie\\ndes Vignes"', generer_dv12("Voie\ndes Vignes")),
        ("Dv21a_Beaune", f"dv21a {cmd_deux} --symbole", generer_dv21("Dv21a", [PanneauDv(deux)], symbole=True)),
        (
            "Dv21a_ensemble",
            'dv21a --panneau "droite:~Meursault|2" --panneau "gauche:~Volnay|1"',
            generer_dv21("Dv21a", [PanneauDv(["~Meursault|2"]), PanneauDv(["~Volnay|1"], "gauche")]),
        ),
        (
            "Dv21b_Dijon",
            'dv21b --mention "DIJON" --mention "~Lac Kir" --symbole',
            generer_dv21("Dv21b", [PanneauDv(["DIJON", "~Lac Kir"])], symbole=True),
        ),
        ("Dv21c_gauche", "dv21c --direction gauche", generer_dv21c("gauche")),
        ("Dv21c_droite", "dv21c --direction droite", generer_dv21c("droite")),
        ("Dv42a_Beaune", f"dv42a {cmd_branches}", generer_dv42("Dv42a", branches_dv)),
        ("Dv42b_Beaune", f"dv42b {cmd_branches}", generer_dv42("Dv42b", branches_dv)),
        (
            "Dv43a_Dijon",
            'dv43a --direction gauche --mention "DIJON|7,5" --mention "~Lac Kir|2,5" --symbole',
            generer_dv43("Dv43a", ["DIJON|7,5", "~Lac Kir|2,5"], "gauche", symbole=True),
        ),
        (
            "Dv43b_Dijon",
            'dv43b --direction droite --mention "DIJON" --mention "~Lac Kir" --symbole',
            generer_dv43("Dv43b", ["DIJON", "~Lac Kir"], "droite", symbole=True),
        ),
        ("Dv43c_gauche", "dv43c --direction gauche", generer_dv43_fleche("Dv43c", "gauche")),
        ("Dv43d_haut", "dv43d --direction haut", generer_dv43_fleche("Dv43d", "haut")),
        ("Dv44_Dijon", 'dv44 --mention "DIJON" --mention "~Lac Kir"', generer_dv44(["DIJON", "~Lac Kir"])),
        (
            "Dv61_Beaune",
            f'dv61 {cmd_deux} --symbole --cartouche "D 974"',
            generer_dv61(deux, symbole=True, cartouches=["D 974"]),
        ),
    ]
    taches.extend((code, "dv", f"direction/dv/{code}.svg", cmd, resultat) for code, cmd, resultat in exemples_dv)

    # Panneaux touristiques H (10) : dessins et logotypes non fournis, cadres vides.
    nom_fontenay = "~abbaye\n~de Fontenay"
    route = "route des\nGrands Crus"
    exemples_h: list[tuple[str, str, tuple[str, dict]]] = [
        ("H11_Cote_de_Nuits", 'h11 "Côte\\nde Nuits" --fleche', generer_h11("Côte\nde Nuits", 154.0)),
        (
            "H12_Fontenay",
            'h12 "abbaye de Fontenay" --dimensions 4000x2800',
            generer_h12("4000x2800", "abbaye de Fontenay"),
        ),
        ("H13_Chateauneuf", 'h13 "château\\nde Châteauneuf"', generer_h13("château\nde Châteauneuf")),
        ("H21_Grands_Crus", 'h21 "route des\\nGrands Crus"', generer_h20("H21", [PanneauH20(route)])),
        (
            "H22_Grands_Crus",
            'h22 --panneau "gauche:route des\\nGrands Crus" --panneau "haut-droite:route des\\nGrands Crus"',
            generer_h20("H22", [PanneauH20(route, "gauche"), PanneauH20(route, "haut-droite")]),
        ),
        ("H23_gauche", "h23 --direction gauche", generer_h20("H23", [PanneauH20(direction="gauche")])),
        ("H24_Grands_Crus", 'h24 "route des\\nGrands Crus"', generer_h20("H24", [PanneauH20(route)])),
        (
            "H31_Fontenay",
            'h31 "~abbaye\\n~de Fontenay" --ideogramme ID16a --suivre MONTBARD',
            generer_h30("H31", nom_fontenay, "ID16a", suivre="MONTBARD"),
        ),
        (
            "H32_Fontenay",
            'h32 "~abbaye\\n~de Fontenay" --ideogramme ID16a --distance 6 --direction "~1ère à droite"',
            generer_h30("H32", nom_fontenay, "ID16a", distance="6", direction="~1ère à droite"),
        ),
        (
            "H33_Chateauneuf",
            'h33 "CHÂTEAUNEUF" --ideogramme ID16b',
            generer_h30("H33", "CHÂTEAUNEUF", "ID16b"),
        ),
    ]
    taches.extend((code, "h", f"direction/h/{code}.svg", cmd, resultat) for code, cmd, resultat in exemples_h)

    if dossier.exists():
        shutil.rmtree(dossier)

    entrees: list[dict] = []
    for code, famille, rel, cmd, (svg, meta) in taches:
        cible = RACINE / rel
        ecrire_svg(cible, svg)
        octets = cible.read_bytes()
        root = ET.fromstring(octets)
        larg_reel, haut_reel = meta["dimensions_reelles_mm"]
        couleurs = sorted({c.lower() for c in COULEUR_RE.findall(svg)})
        entree = {
            "code": code,
            "famille": famille,
            "type_iisr": meta["type_iisr"],
            "chemin": rel,
            "largeur_mm_svg": round(larg_reel / MM_REEL_PAR_MM_SVG, 3),
            "hauteur_mm_svg": round(haut_reel / MM_REEL_PAR_MM_SVG, 3),
            "dimensions_reelles_mm": [larg_reel, haut_reel],
            "viewbox": root.attrib.get("viewBox"),
            "polices": meta["polices"],
            "couleurs": couleurs,
            "commande_generation": cmd,
            "taille_octets": len(octets),
            "sha256": hashlib.sha256(octets).hexdigest(),
        }
        if "hb_mm" in meta:
            entree["hb_mm"] = meta["hb_mm"]
        if "hc_mm" in meta:
            entree["hc_mm"] = meta["hc_mm"]
        if "dimensions_panneaux_mm" in meta:
            entree["dimensions_panneaux_mm"] = meta["dimensions_panneaux_mm"]
        entrees.append(entree)

    entrees.sort(key=lambda e: e["chemin"])
    catalogue = {
        "description": "Panneaux directionnels SVG vectoriels (IISR 5e partie : cartouches E41–E47, D21, D29, D42, D31, D32, Da31, Da32, D41, Da41, D43, D44 à D48, D51, D52, Da51, Da52, D61, D62, D63, D69, D71 à D74, D79, localisation E31 à E34, E36, E37, E38 et E39, bornes et plaquettes E51 à E57, EB10 et EB20, information locale Dc29 et Dc43, piétons Dp1, Dp2, Dp29 et Dp43, itinéraires cyclables Dv11 à Dv61, panneaux touristiques H11 à H13, H21 à H24 et H31 à H33) à l'échelle 1:5 Cerema, textes entièrement vectorisés.",
        "references": "donnees/signalisation-directionnelle-iisr.json",
        "polices_sources": [
            "polices/typoroute/ttf/Typoroute2002-L1_100.ttf (SIL OFL 1.1)",
            "polices/provisoires-iisr/IISR2002-L2-provisoire.ttf (Etalab-2.0)",
            "polices/provisoires-iisr/IISR2002-L4-clair-provisoire.ttf (Etalab-2.0)",
            "polices/provisoires-iisr/IISR2002-L4-fonce-provisoire.ttf (Etalab-2.0)",
            "polices/provisoires-iisr/IISR2002-L5-provisoire.ttf (Etalab-2.0)",
        ],
        "generateur": "outils/generer-direction.py (GPL-2.0-or-later)",
        "nombre_panneaux": len(entrees),
        "panneaux": entrees,
    }
    catalogue_path.write_text(json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Lot directionnel généré : {len(entrees)} fichiers dans direction/.")
