# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Ligne de commande du générateur de panneaux directionnels."""

from __future__ import annotations

import argparse
from pathlib import Path

from .cartouches import generer_cartouche
from .constantes import ORDRE_COULEURS
from .d21 import LameD21, generer_d21_ensemble
from .d31 import TYPES_D31, generer_d31
from .d32 import TYPES_D32, generer_d32
from .d41 import TYPES_D41, generer_d41
from .d42 import BlocD42, BrancheD42, generer_d42
from .d43 import RegistreD43, generer_d43
from .d44 import (
    OUVRAGES_D47A,
    TYPES_D46,
    TYPES_D47,
    generer_d44,
    generer_d45,
    generer_d46,
    generer_d47,
)
from .d48 import TYPES_D48, LigneD48, generer_d48
from .d50 import TYPES_D51, TYPES_D52, DirectionD52, generer_d51, generer_d52
from .d60 import TYPES_D60, RegistreD60, generer_d60
from .da30 import TYPES_DA31, TYPES_DA32, TYPES_DA41, generer_da31, generer_da32, generer_da41
from .eb import generer_eb
from .localisation import TYPES_E34, generer_e30, generer_e33, generer_e34, generer_e36
from .lot import produire_lot_defaut
from .trace import ecrire_svg


def _parser_lame_cli(spec: str) -> LameD21:
    if ":" not in spec:
        raise ValueError(f"Format lame invalide (attendu fond:mentions) : {spec!r}")
    fond, reste = spec.split(":", 1)
    fond = fond.strip().lower()
    if fond not in ORDRE_COULEURS:
        raise ValueError(f"Fond inconnu : {fond!r}")
    mentions = [m.strip() for m in reste.replace("\\n", "\n").splitlines() if m.strip()]
    return LameD21(fond=fond, mentions=mentions)


def _parser_registre_d60_cli(spec: str) -> RegistreD60:
    lame = _parser_lame_cli(spec)
    return RegistreD60(fond=lame.fond, mentions=lame.mentions)


def _parser_registre_cli(spec: str) -> RegistreD43:
    parts = spec.split(":", 2)
    if len(parts) != 3:
        raise ValueError(f"Format registre invalide (attendu fond:direction:mentions) : {spec!r}")
    fond, direction, reste = parts[0].strip().lower(), parts[1].strip().lower(), parts[2]
    if fond not in ORDRE_COULEURS:
        raise ValueError(f"Fond inconnu : {fond!r}")
    mentions = [m.strip() for m in reste.replace("\\n", "\n").splitlines() if m.strip()]
    return RegistreD43(fond=fond, direction=direction, mentions=mentions)


def _parser_branches_cli(specs: list[str]) -> list[BrancheD42]:
    par_angle: dict[float, BrancheD42] = {}
    for spec in specs:
        parts = spec.split(":", 2)
        if len(parts) != 3:
            raise ValueError(f"Format branche invalide (attendu angle:fond:lignes) : {spec!r}")
        angle = float(parts[0].strip())
        fond = parts[1].strip().lower()
        if fond not in ORDRE_COULEURS:
            raise ValueError(f"Fond inconnu : {fond!r}")
        lignes = [l.strip() for l in parts[2].replace("\\n", "\n").splitlines() if l.strip()]
        br = par_angle.setdefault(angle, BrancheD42(angle_deg=angle))
        br.blocs.append(BlocD42(fond=fond, lignes=lignes))
    return sorted(par_angle.values(), key=lambda b: b.angle_deg)


def _parser_ligne_d48_cli(spec: str) -> LigneD48:
    champs = [c.strip() for c in spec.split("|")]
    if len(champs) not in (3, 4) or not champs[1].isdigit() or not champs[2].isdigit():
        raise ValueError(f"Ligne D48 invalide {spec!r} (attendu : « 2 km|1|2 » ou « 30 km|1|2|A 6 »).")
    route = champs[3] if len(champs) == 4 and champs[3] else None
    return LigneD48(champs[0], int(champs[1]), int(champs[2]), route)


def main() -> int:
    parser = argparse.ArgumentParser(description="Génère des panneaux directionnels IISR (5e partie) en SVG pur.")
    sub = parser.add_subparsers(dest="commande", required=True)

    p_cart = sub.add_parser("cartouche", help="Cartouche E41–E47.")
    p_cart.add_argument("numero", help="Identifiant de route (ex. 'D 974', 'A 31', '{SU4} rocade').")
    p_cart.add_argument("--type", dest="type_cart", help="Forcer le type (E41 à E47).")
    p_cart.add_argument("--hc", type=float, default=100.0, help="Hauteur de composition Hc en mm réels.")
    p_cart.add_argument("-o", "--sortie", type=Path, required=True)

    p_d21 = sub.add_parser("d21", help="Lame D21a/D21b ou ensemble vertical de lames.")
    p_d21.add_argument("--sens", choices=("droite", "gauche"), default="droite")
    p_d21.add_argument("--hb", type=float, default=100.0)
    p_d21.add_argument("--cartouche", action="append", default=[])
    p_d21.add_argument("--lame", action="append", required=True, help="Format 'fond:mention1\\nmention2'.")
    p_d21.add_argument("--conserver-ordre", action="store_true")
    p_d21.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
    p_d21.add_argument("-o", "--sortie", type=Path, required=True)

    p_d43 = sub.add_parser("d43", help="Panneau de présignalisation courante D43.")
    p_d43.add_argument("--hb", type=float, default=100.0)
    p_d43.add_argument("--cartouche", action="append", default=[])
    p_d43.add_argument("--registre", action="append", required=True, help="Format 'fond:direction:mention1\\nmention2'.")
    p_d43.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
    p_d43.add_argument("-o", "--sortie", type=Path, required=True)

    for cmd_nom, aide in (("d42b", "Giratoire diagrammatique D42b."), ("d42a", "Carrefour plan diagrammatique D42a.")):
        p_d42 = sub.add_parser(cmd_nom, help=aide)
        p_d42.add_argument("--hb", type=float, default=100.0)
        p_d42.add_argument("--distance", default="150 m")
        p_d42.add_argument("--branche", action="append", required=True, help="Format 'angle:fond:ligne1\\nligne2'.")
        p_d42.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_d42.add_argument("-o", "--sortie", type=Path, required=True)

    for type_d60, regles in TYPES_D60.items():
        p_d60 = sub.add_parser(type_d60.lower(), help=f"Panneau de confirmation {type_d60}.")
        p_d60.set_defaults(type_d60=type_d60)
        p_d60.add_argument("--hb", type=float, default=regles["hb"])
        p_d60.add_argument("--cartouche", action="append", default=[])
        p_d60.add_argument("--registre", action="append", required=True, help="Format 'fond:mention1\\nmention2'.")
        if regles["fleches"]:
            p_d60.add_argument("--fleches", type=int, default=2, help="Nombre de flèches (une par voie).")
            p_d60.add_argument("--entraxe", type=float, help="Entraxe des flèches en mm réels (défaut : 8,7 × Hc).")
        if regles["fleches"] == "coudee":
            p_d60.add_argument("--sens-fleches", choices=("droite", "gauche"), default="droite")
        p_d60.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_d60.add_argument("-o", "--sortie", type=Path, required=True)

    for type_d31, regles in TYPES_D31.items():
        p_d31 = sub.add_parser(type_d31.lower(), help=f"Signalisation avancée {type_d31}.")
        p_d31.set_defaults(type_d31=type_d31)
        p_d31.add_argument("--hb", type=float, default=regles["hb"])
        if regles["numero"]:
            p_d31.add_argument("--sortie-numero", required=True, help="Numéro de la sortie (« 19 », « 40b »).")
        p_d31.add_argument("--encart", action="append", default=[], help="Route en encart (E41 à E44, E47).")
        if regles["cartouches"]:
            p_d31.add_argument("--cartouche", action="append", default=[])
        p_d31.add_argument("--registre", action="append", required=True, help="Format 'fond:mention1\\nmention2'.")
        if regles["denomination"]:
            p_d31.add_argument("--denomination", help="Dénomination de la sortie, en italique sur fond blanc.")
        p_d31.add_argument("--aire", help="Texte complet de l'aire (« aire de … »), lignes séparées par \\n.")
        p_d31.add_argument("--cote", choices=("droite", "gauche"), default="droite", help="Côté de la sortie.")
        p_d31.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_d31.add_argument("-o", "--sortie", type=Path, required=True)

    for type_d32, regles in TYPES_D32.items():
        p_d32 = sub.add_parser(type_d32.lower(), help=f"Signalisation avancée d'aire {type_d32}.")
        p_d32.set_defaults(type_d32=type_d32)
        p_d32.add_argument("texte", help="Texte complet de l'aire (« aire de … »), lignes séparées par \\n.")
        p_d32.add_argument("--hb", type=float, default=regles["hb"])
        p_d32.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_d32.add_argument("-o", "--sortie", type=Path, required=True)

    for type_d41, regles in TYPES_D41.items():
        p_d41 = sub.add_parser(type_d41.lower(), help=f"Présignalisation {type_d41}.")
        p_d41.set_defaults(type_d41=type_d41)
        p_d41.add_argument("--hb", type=float, default=regles["hb"])
        p_d41.add_argument("--distance", help="Distance (« 1000 m », « 1,5 km »).")
        if regles["numero"]:
            p_d41.add_argument("--sortie-numero", required=True, help="Numéro de la sortie (« 19 », « 40b »).")
            p_d41.add_argument("--cote", choices=("droite", "gauche"), default="droite", help="Côté de la sortie.")
        if regles["encarts"]:
            p_d41.add_argument("--encart", action="append", default=[], help="Route en encart (E41 à E44, E47).")
        p_d41.add_argument("--registre", action="append", required=True, help="Format 'fond:mention1\\nmention2'.")
        if regles["denomination"]:
            p_d41.add_argument("--denomination", help="Dénomination de la sortie, en italique sur fond blanc.")
        p_d41.add_argument("--aire", help="Texte complet de l'aire (« aire de … »), lignes séparées par \\n.")
        p_d41.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_d41.add_argument("-o", "--sortie", type=Path, required=True)

    for type_da31, regles in {**TYPES_DA31, **TYPES_DA41}.items():
        p_da31 = sub.add_parser(type_da31.lower(), help=f"Affectation de voie {type_da31}.")
        p_da31.set_defaults(type_da31=type_da31)
        p_da31.add_argument("--hb", type=float, default=regles["hb"])
        if type_da31 in TYPES_DA41:
            p_da31.add_argument("--distance", required=True, help="Distance (« 600 m », « 1,5 km »).")
        if regles["numero"]:
            p_da31.add_argument("--sortie-numero", required=True, help="Numéro de la sortie (« 19 », « 40b »).")
        p_da31.add_argument("--cartouche", action="append", default=[])
        p_da31.add_argument("--registre", action="append", required=True, help="Format 'fond:mention1\\nmention2'.")
        if regles["denomination"]:
            p_da31.add_argument("--denomination", help="Dénomination de la sortie, en italique sur fond blanc.")
        p_da31.add_argument("--fleches", type=int, default=1, help="Nombre de flèches (une par voie).")
        p_da31.add_argument("--entraxe", type=float, help="Entraxe des flèches en mm réels (défaut : 7,5 × Hc).")
        if regles["numero"] or regles["fleche"] == "coudee":
            p_da31.add_argument("--cote", choices=("droite", "gauche"), default="droite", help="Côté de la sortie.")
        p_da31.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_da31.add_argument("-o", "--sortie", type=Path, required=True)

    for type_da32, regles in TYPES_DA32.items():
        p_da32 = sub.add_parser(type_da32.lower(), help=f"Affectation de voie vers une aire {type_da32}.")
        p_da32.set_defaults(type_da32=type_da32)
        p_da32.add_argument("texte", help="Texte complet de l'aire (« aire de … »), lignes séparées par \\n.")
        p_da32.add_argument("--hb", type=float, default=regles["hb"])
        p_da32.add_argument("--fleches", type=int, default=1, help="Nombre de flèches (une par voie).")
        p_da32.add_argument("--entraxe", type=float, help="Entraxe des flèches en mm réels (défaut : 7,5 × Hc).")
        p_da32.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_da32.add_argument("-o", "--sortie", type=Path, required=True)

    for type_d51, regles in TYPES_D51.items():
        p_d51 = sub.add_parser(type_d51.lower(), help=f"Avertissement {type_d51}.")
        p_d51.set_defaults(type_d51=type_d51)
        p_d51.add_argument("--hb", type=float, default=regles["hb"])
        p_d51.add_argument("--distance", required=True, help="Distance (« 2000 m », « 1,5 km »).")
        p_d51.add_argument(
            "--sortie-numero", action="append", required=True,
            help="Numéro de sortie (« 19 », « 40b ») ; deux fois, de haut en bas, pour des sorties rapprochées.",
        )  # fmt: skip
        if regles["aire"]:
            p_d51.add_argument("--aire", required=True, help="Texte complet de l'aire (« aire de … »), lignes séparées par \\n.")
        if regles["aire"] and regles["sorties"] == 2:
            p_d51.add_argument("--aire-sortie", type=int, choices=(1, 2), default=2, help="Sortie qui porte l'aire.")
        if regles["extra"]:
            p_d51.add_argument("--denomination", help="Dénomination de la sortie, en italique sur fond blanc.")
            p_d51.add_argument("--avant-peage", action="store_true", help="Registre « dernière sortie avant péage ».")
        p_d51.add_argument("--cote", choices=("droite", "gauche"), default="droite", help="Côté de la sortie.")
        p_d51.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_d51.add_argument("-o", "--sortie", type=Path, required=True)

    for type_d52, regles in TYPES_D52.items():
        p_d52 = sub.add_parser(type_d52.lower(), help=f"Avertissement de bifurcation {type_d52}.")
        p_d52.set_defaults(type_d52=type_d52)
        p_d52.add_argument("--hb", type=float, default=regles["hb"])
        p_d52.add_argument("--distance", required=True, help="Distance (« 2000 m », « 1,5 km »).")
        for nom in ("principale", "branche"):
            p_d52.add_argument(f"--{nom}-route", action="append", default=[], help="Route en cartouche (« A 6 »).")
            p_d52.add_argument(f"--{nom}", action="append", required=True, help="Format 'fond:mention1\\nmention2'.")
        if regles["numero"]:
            p_d52.add_argument("--sortie-numero", required=True, help="Numéro de la sortie (« 19 », « 40b »).")
        p_d52.add_argument("--cote", choices=("droite", "gauche"), default="droite", help="Côté de la sortie.")
        p_d52.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_d52.add_argument("-o", "--sortie", type=Path, required=True)

    p_d44 = sub.add_parser("d44", help="Signalisation avancée d'un village étape D44.")
    p_d44.add_argument("nom", help="Nom du village étape.")
    p_d44.add_argument("--sortie-numero", help="Numéro de la sortie (« 19 », « 40b »).")
    p_d45 = sub.add_parser("d45", help="Présignalisation d'un village étape D45.")
    p_d45.add_argument("nom", help="Nom du village étape.")
    p_d45.add_argument("--cartouche", action="append", required=True, help="Autoroute (« A 6 ») ; E41 en plus admis.")
    for p_village in (p_d44, p_d45):
        p_village.add_argument("--distance", required=True, help="Distance (« 1500 m », « 20 km »).")
        p_village.add_argument("--ce", action="append", required=True, help="Panneau CE (« CE16 »), répétable.")
        p_village.add_argument("--hb", type=float, default=250.0)
    for type_d46, regles in TYPES_D46.items():
        p_d46 = sub.add_parser(type_d46.lower(), help=f"Présignalisation d'une aire annexe {type_d46}.")
        p_d46.set_defaults(type_d46=type_d46)
        p_d46.add_argument("texte", help="Texte complet de l'aire (« aire de … »), lignes séparées par \\n.")
        p_d46.add_argument("--distance", required=True, help="Distance (« 2000 m »).")
        p_d46.add_argument("--ce", action="append", default=[], help="Panneau CE (« CE16 »), répétable.")
        p_d46.add_argument("--hb", type=float, default=regles["hb"])
    for type_d47, regles in TYPES_D47.items():
        p_d47 = sub.add_parser(type_d47.lower(), help=f"Signalisation du péage {type_d47}.")
        p_d47.set_defaults(type_d47=type_d47)
        if type_d47 == "D47a":
            p_d47.add_argument("--ouvrage", choices=OUVRAGES_D47A, default="section")
            p_d47.add_argument("--mode", help="Mode de péage, en deuxième ligne (« en flux libre »).")
        if type_d47 == "D47b":
            p_d47.add_argument("--nom", help="Nom de la gare, en deuxième ligne (« de Lussat »).")
        if type_d47 != "D47d":
            p_d47.add_argument("--distance", required=True, help="Distance (« 2000 m »).")
        p_d47.add_argument(
            "--fond", choices=("bleu", "blanc"), default="bleu", help="Blanc : hors voiries à statut autoroutier."
        )
        p_d47.add_argument("--hb", type=float, default=regles["hb"])
    for type_d48, regles in TYPES_D48.items():
        p_d48 = sub.add_parser(type_d48.lower(), help=f"Présignalisation des aires de service {type_d48}.")
        p_d48.set_defaults(type_d48=type_d48)
        p_d48.add_argument(
            "--ligne", action="append", required=True,
            help="« distance|logos carburant|logos restauration|route » (« 30 km|1|2|A 6 »), répétable.",
        )  # fmt: skip
        p_d48.add_argument("--hb", type=float, default=regles["hb"])
    for nom in ("d44", "d45", *(t.lower() for t in (*TYPES_D46, *TYPES_D47, *TYPES_D48))):
        p_lot = sub.choices[nom]
        p_lot.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_lot.add_argument("-o", "--sortie", type=Path, required=True)

    for type_e30, aide in (("E31", "Localisation d'un lieu traversé E31."), ("E32", "Localisation d'un cours d'eau E32.")):
        p_e30 = sub.add_parser(type_e30.lower(), help=aide)
        p_e30.set_defaults(type_e30=type_e30)
        p_e30.add_argument("texte", help="Lignes séparées par \\n ; préfixe ~~ pour une ligne secondaire.")
        p_e30.add_argument("--hb", type=float, default=100.0)
        if type_e30 == "E31":
            p_e30.add_argument("--symbole", help="SU4 (rocade), ID16a, ID16b, ID16d ou ID16e.")
        p_e30.add_argument("--alignement", choices=("gauche", "centre"))
        p_e30.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_e30.add_argument("-o", "--sortie", type=Path, required=True)

    for type_e33, aide in (("E33a", "Parc ou espace protégé E33a."), ("E33b", "Commune d'un parc ou espace protégé E33b.")):
        p_e33 = sub.add_parser(type_e33.lower(), help=aide)
        p_e33.set_defaults(type_e33=type_e33)
        p_e33.add_argument("texte", help="Lignes séparées par \\n ; petit mot de liaison entre soulignés (« _DU_ MORVAN »).")
        p_e33.add_argument("--ideogramme", required=True, help="ID15a1 à ID15a47, ID15b, ID15c ou ID15d.")
        p_e33.add_argument("--hb", type=float, default=100.0)
        p_e33.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_e33.add_argument("-o", "--sortie", type=Path, required=True)

    for type_e34, aide in (
        ("E34a", "Entrée d'une aire sur route E34a."),
        ("E34b", "Sortie d'une aire sur route E34b."),
        ("E34c", "Entrée d'une aire sur autoroute E34c."),
        ("E34d", "Sortie d'une aire sur autoroute E34d."),
    ):
        p_e34 = sub.add_parser(type_e34.lower(), help=aide)
        p_e34.set_defaults(type_e34=type_e34)
        p_e34.add_argument("texte", help="Lignes séparées par \\n.")
        if TYPES_E34[type_e34][1]:
            p_e34.add_argument("--cartouche", help=f"Obligatoire : {' ou '.join(TYPES_E34[type_e34][1])}.")
        p_e34.add_argument("--hb", type=float, default=100.0)
        p_e34.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_e34.add_argument("-o", "--sortie", type=Path, required=True)

    for type_e36, aide in (("E36a", "Département E36a."), ("E36b", "Région E36b.")):
        p_e36 = sub.add_parser(type_e36.lower(), help=aide)
        p_e36.set_defaults(type_e36=type_e36)
        p_e36.add_argument("texte", help="Lignes séparées par \\n.")
        p_e36.add_argument("--logo", type=Path, help="Logotype SVG facultatif, placé dans une case blanche à gauche.")
        p_e36.add_argument("--hb", type=float, default=100.0)
        p_e36.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_e36.add_argument("-o", "--sortie", type=Path, required=True)

    for type_eb, aide in (("EB10", "Entrée d'agglomération EB10."), ("EB20", "Sortie d'agglomération EB20.")):
        p_eb = sub.add_parser(type_eb.lower(), help=aide)
        p_eb.set_defaults(type_eb=type_eb)
        p_eb.add_argument("nom", help="Nom officiel de l'agglomération, traits d'union compris.")
        p_eb.add_argument("--cartouche", help="Numéro de la route (E42, E43, E44 ou E47).")
        p_eb.add_argument("--commune", help="Commune de rattachement avec sa préposition (« de SAINT-AUBIN »).")
        p_eb.add_argument("--abrege", action="store_true", help="Écrit « cne de » sur la même ligne que la commune.")
        p_eb.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_eb.add_argument("--hb", type=float, default=100.0)
        p_eb.add_argument("-o", "--sortie", type=Path, required=True)

    sub.add_parser("lot", help="Génère les 90 fichiers du lot directionnel par défaut dans direction/.")

    args = parser.parse_args()
    if args.commande == "lot":
        produire_lot_defaut()
        return 0
    if args.commande == "cartouche":
        svg, _ = generer_cartouche(args.numero, args.hc, args.type_cart)
    elif args.commande == "d21":
        lames = [_parser_lame_cli(s) for s in args.lame]
        svg, _ = generer_d21_ensemble(lames, args.sens, args.hb, args.cartouche, args.conserver_ordre, args.ajuste)
    elif args.commande == "d43":
        regs = [_parser_registre_cli(s) for s in args.registre]
        svg, _ = generer_d43(regs, args.hb, args.cartouche, args.ajuste)
    elif hasattr(args, "type_d31"):
        svg, _ = generer_d31(
            args.type_d31,
            [_parser_registre_d60_cli(s) for s in args.registre],
            args.hb,
            getattr(args, "sortie_numero", None),
            args.encart,
            getattr(args, "cartouche", None),
            getattr(args, "denomination", None),
            args.aire,
            args.cote,
            args.ajuste,
        )
    elif hasattr(args, "type_d32"):
        svg, _ = generer_d32(args.type_d32, args.texte, args.hb, args.ajuste)
    elif hasattr(args, "type_d41"):
        svg, _ = generer_d41(
            args.type_d41,
            [_parser_registre_d60_cli(s) for s in args.registre],
            args.hb,
            args.distance,
            getattr(args, "sortie_numero", None),
            getattr(args, "encart", None),
            getattr(args, "denomination", None),
            args.aire,
            getattr(args, "cote", "droite"),
            args.ajuste,
        )
    elif hasattr(args, "type_da31"):
        distance = [args.distance] if args.type_da31 in TYPES_DA41 else []
        generer = generer_da41 if distance else generer_da31
        svg, _ = generer(
            args.type_da31,
            [_parser_registre_d60_cli(s) for s in args.registre],
            args.hb,
            *distance,
            getattr(args, "sortie_numero", None),
            args.cartouche,
            getattr(args, "denomination", None),
            args.fleches,
            args.entraxe,
            getattr(args, "cote", "droite"),
            args.ajuste,
        )
    elif hasattr(args, "type_da32"):
        svg, _ = generer_da32(args.type_da32, args.texte, args.hb, args.fleches, args.entraxe, args.ajuste)
    elif hasattr(args, "type_d51"):
        svg, _ = generer_d51(
            args.type_d51,
            args.sortie_numero,
            args.distance,
            args.hb,
            getattr(args, "aire", None),
            getattr(args, "aire_sortie", 2),
            getattr(args, "denomination", None),
            getattr(args, "avant_peage", False),
            args.cote,
            args.ajuste,
        )
    elif hasattr(args, "type_d52"):
        principale, branche = (
            DirectionD52(routes, [_parser_registre_d60_cli(s) for s in specs])
            for routes, specs in ((args.principale_route, args.principale), (args.branche_route, args.branche))
        )
        svg, _ = generer_d52(
            args.type_d52,
            principale,
            branche,
            args.distance,
            getattr(args, "sortie_numero", None),
            args.hb,
            args.cote,
            args.ajuste,
        )
    elif args.commande == "d44":
        svg, _ = generer_d44(args.nom, args.distance, args.ce, args.sortie_numero, args.hb, args.ajuste)
    elif args.commande == "d45":
        svg, _ = generer_d45(args.nom, args.cartouche, args.distance, args.ce, args.hb, args.ajuste)
    elif hasattr(args, "type_d46"):
        svg, _ = generer_d46(args.type_d46, args.texte, args.distance, args.ce, args.hb, args.ajuste)
    elif hasattr(args, "type_d47"):
        svg, _ = generer_d47(
            args.type_d47,
            getattr(args, "distance", None),
            args.fond,
            getattr(args, "ouvrage", "section"),
            getattr(args, "mode", None) or getattr(args, "nom", None),
            args.hb,
            args.ajuste,
        )
    elif hasattr(args, "type_d48"):
        svg, _ = generer_d48(args.type_d48, [_parser_ligne_d48_cli(s) for s in args.ligne], args.hb, args.ajuste)
    elif hasattr(args, "type_eb"):
        svg, _ = generer_eb(args.type_eb, args.nom, args.hb, args.cartouche, args.commune, args.abrege, args.ajuste)
    elif hasattr(args, "type_e34"):
        textes = [t.strip() for t in args.texte.replace("\\n", "\n").splitlines() if t.strip()]
        svg, _ = generer_e34(args.type_e34, textes, args.hb, getattr(args, "cartouche", None), args.ajuste)
    elif hasattr(args, "type_e36"):
        textes = [t.strip() for t in args.texte.replace("\\n", "\n").splitlines() if t.strip()]
        svg, _ = generer_e36(args.type_e36, textes, args.hb, args.logo, args.ajuste)
    elif hasattr(args, "type_e33"):
        textes = [t.strip() for t in args.texte.replace("\\n", "\n").splitlines() if t.strip()]
        svg, _ = generer_e33(args.type_e33, textes, args.ideogramme, args.hb, args.ajuste)
    elif hasattr(args, "type_e30"):
        textes = [t.strip() for t in args.texte.replace("\\n", "\n").splitlines() if t.strip()]
        svg, _ = generer_e30(
            args.type_e30, textes, args.hb, getattr(args, "symbole", None), args.alignement, args.ajuste
        )
    elif hasattr(args, "type_d60"):
        svg, _ = generer_d60(
            args.type_d60,
            [_parser_registre_d60_cli(s) for s in args.registre],
            args.hb,
            args.cartouche,
            getattr(args, "fleches", 2),
            getattr(args, "sens_fleches", "droite"),
            getattr(args, "entraxe", None),
            args.ajuste,
        )
    elif args.commande in ("d42b", "d42a"):
        branches = _parser_branches_cli(args.branche)
        svg, _ = generer_d42(branches, args.commande == "d42b", args.hb, args.distance, args.ajuste)
    else:
        return 2

    ecrire_svg(args.sortie, svg)
    print(f"Généré : {args.sortie}")
    return 0
