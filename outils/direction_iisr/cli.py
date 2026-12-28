# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Ligne de commande du générateur de panneaux directionnels."""

from __future__ import annotations

import argparse
from pathlib import Path

from .cartouches import generer_cartouche
from .constantes import ORDRE_COULEURS
from .d21 import LameD21, generer_d21_ensemble
from .d29 import generer_d29, lire_panneau_d29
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
from .d50 import SIGNAUX_INCORPORES, TYPES_D51, TYPES_D52, DirectionD52, generer_d51, generer_d52
from .d60 import TYPES_D60, RegistreD60, generer_d60
from .d63 import TYPES_D63, generer_d63
from .d70 import (
    TYPES_D70,
    generer_d69a,
    generer_d69b,
    generer_d71,
    generer_d72,
    generer_d73,
    generer_d74,
    generer_d79a,
    generer_d79b,
)
from .da30 import TYPES_DA31, TYPES_DA32, TYPES_DA41, generer_da31, generer_da32, generer_da41
from .dc import TYPES_LOCAUX, generer_local, lire_panneau
from .dp import TYPES_DP, generer_dp
from .dv import (
    DIRECTIONS,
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
from .e37 import HB_E37, generer_e37, generer_e39
from .e50 import ROCADE_SENS, TYPES_E50, generer_e50, generer_e51
from .eb import generer_eb
from .h import (
    ANGLE_H11,
    DIRECTIONS_H,
    HB_H10,
    HB_H20_H30,
    PanneauH20,
    generer_h11,
    generer_h12,
    generer_h13,
    generer_h20,
    generer_h30,
)
from .localisation import TYPES_E34, generer_e30, generer_e33, generer_e34, generer_e36, generer_e38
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
        if fond not in ORDRE_COULEURS and fond != "velo":
            raise ValueError(f"Fond inconnu : {fond!r}")
        lignes = [l.strip() for l in parts[2].replace("\\n", "\n").splitlines() if l.strip()]
        br = par_angle.setdefault(angle, BrancheD42(angle_deg=angle))
        br.blocs.append(BlocD42(fond=fond, lignes=lignes))
    return sorted(par_angle.values(), key=lambda b: b.angle_deg)


def _parser_ligne_d48_cli(spec: str) -> LigneD48:
    champs = [c.strip() for c in spec.split("|")]
    if not 3 <= len(champs) <= 6 or not champs[1].isdigit() or not champs[2].isdigit():
        raise ValueError(
            f"Ligne D48 invalide {spec!r} (attendu : « distance|carburant|restauration|cartouche|direction|logos », "
            "les trois derniers champs facultatifs)."
        )
    route, direction, logos = (champs[3:] + ["", "", ""])[:3]
    fichiers = tuple(Path(c.strip()) for c in logos.split(",") if c.strip())
    return LigneD48(champs[0], int(champs[1]), int(champs[2]), route or None, direction or None, fichiers)


def _parser_bis_cli(texte: str | None) -> list[str] | None:
    """Mentions d'un registre « Bis », séparées par \\n ; None si l'option est absente."""
    if texte is None:
        return None
    return [m.strip() for m in texte.replace("\\n", "\n").splitlines() if m.strip()]


def _parser_panneaux_dv(args) -> list[PanneauDv]:
    """Un panneau depuis `--mention` et `--direction`, ou un ensemble depuis les `--panneau`."""
    if not args.panneau:
        return [PanneauDv(args.mention or [], args.direction or "droite")]
    if args.mention or args.direction:
        raise ValueError("Utiliser soit --mention et --direction, soit --panneau.")
    panneaux = []
    for spec in args.panneau:
        direction, sep, reste = spec.partition(":")
        if not sep:
            raise ValueError(f"Format panneau invalide (attendu direction:mention|distance) : {spec!r}")
        mentions = [m.strip() for m in reste.replace("\\n", "\n").splitlines() if m.strip()]
        panneaux.append(PanneauDv(mentions, direction.strip().lower()))
    return panneaux


def _parser_branches_dv(specs: list[str]) -> list[BrancheD42]:
    branches = []
    for spec in specs:
        angle, sep, reste = spec.partition(":")
        if not sep:
            raise ValueError(f"Format branche invalide (attendu angle:ligne1\\nligne2) : {spec!r}")
        lignes = [l.strip() for l in reste.replace("\\n", "\n").splitlines() if l.strip()]
        branches.append(BrancheD42(float(angle), [BlocD42("velo", lignes)]))
    return sorted(branches, key=lambda b: b.angle_deg)


def _ajouter_commandes_dv(sub) -> None:
    aides = {
        "Dv11": "Cartouche d'itinéraire cyclable Dv11.",
        "Dv12": "Dénomination d'un itinéraire cyclable Dv12.",
        "Dv21a": "Position cyclable avec distances Dv21a (panneau ou ensemble).",
        "Dv21b": "Position cyclable sans distance Dv21b (panneau ou ensemble).",
        "Dv21c": "Jalonnement directionnel cyclable Dv21c.",
        "Dv42a": "Présignalisation cyclable diagrammatique d'un carrefour Dv42a.",
        "Dv42b": "Présignalisation cyclable diagrammatique d'un giratoire Dv42b.",
        "Dv43a": "Présignalisation cyclable avec distances Dv43a.",
        "Dv43b": "Présignalisation cyclable sans distance Dv43b.",
        "Dv43c": "Flèche et SC2, horizontal Dv43c.",
        "Dv43d": "Flèche et SC2, vertical Dv43d.",
        "Dv44": "Encart cyclable pour panneau D42 Dv44.",
        "Dv61": "Confirmation cyclable Dv61.",
    }
    for type_dv, aide in aides.items():
        p = sub.add_parser(type_dv.lower(), help=aide)
        p.set_defaults(type_dv=type_dv)
        groupe = type_dv[:4]
        if type_dv == "Dv12":
            p.add_argument("nom", help="Nom de l'itinéraire, une ou deux lignes séparées par \\n.")
        if groupe == "Dv21" and type_dv != "Dv21c":
            p.add_argument("--mention", action="append", help="« BEAUNE|12 » (« BEAUNE » sur Dv21b), « ~ » en italique.")
            p.add_argument("--direction", choices=("droite", "gauche"), help="Défaut : droite.")
            p.add_argument("--panneau", action="append", help="Ensemble : « droite:mention|12\\nmention|3 », répétable.")
        if type_dv in ("Dv43a", "Dv43b", "Dv44", "Dv61"):
            p.add_argument("--mention", action="append", required=True, help="« BEAUNE|12 » ou « BEAUNE », « ~ » en italique.")
        if type_dv in ("Dv21c", "Dv43a", "Dv43b", "Dv43c", "Dv43d"):
            choix = ("droite", "gauche") if type_dv == "Dv21c" else DIRECTIONS
            p.add_argument("--direction", choices=choix, required=True)
        if type_dv == "Dv44":
            p.add_argument("--cote", choices=("droite", "gauche"), default="droite", help="Côté du symbole SC2.")
        if type_dv in ("Dv21a", "Dv21b", "Dv43a", "Dv43b", "Dv61"):
            p.add_argument("--symbole", action="store_true", help="Ajoute le symbole SC2.")
        if type_dv in ("Dv21a", "Dv21b", "Dv61"):
            p.add_argument("--cartouche", action="append", default=[], help="Cartouche au-dessus (« D 974 »).")
        if type_dv in ("Dv21a", "Dv21b", "Dv42a", "Dv42b", "Dv43a", "Dv43b", "Dv61"):
            p.add_argument("--dv11", action="store_true", help="Surmonte d'un panneau Dv11.")
            p.add_argument("--itineraire", help="Surmonte d'un panneau Dv12 portant ce nom.")
        if groupe == "Dv42":
            p.add_argument("--branche", action="append", required=True, help="Format 'angle:ligne1\\nligne2'.")
            p.add_argument("--distance", default="50 m")
        if type_dv != "Dv11":
            p.add_argument("--hc", type=float, default=40.0, help="40 ; 50 en présignalisation ; 30 en position.")
        if type_dv in ("Dv12", "Dv21a", "Dv21b", "Dv42a", "Dv42b", "Dv43a", "Dv43b", "Dv61"):
            p.add_argument("--ajuste", action="store_true", help="Dimensions du contenu, hors tableau de l'IISR.")
        p.add_argument("-o", "--sortie", type=Path, required=True)


def _generer_dv(args) -> tuple[str, dict]:
    type_dv = args.type_dv
    if type_dv == "Dv11":
        return generer_dv11()
    if type_dv == "Dv12":
        return generer_dv12(args.nom, args.hc, args.ajuste)
    if type_dv in ("Dv21a", "Dv21b"):
        return generer_dv21(
            type_dv, _parser_panneaux_dv(args), args.hc, args.symbole, args.cartouche, args.dv11,
            args.itineraire, args.ajuste,
        )  # fmt: skip
    if type_dv == "Dv21c":
        return generer_dv21c(args.direction, args.hc)
    if type_dv in ("Dv42a", "Dv42b"):
        branches = _parser_branches_dv(args.branche)
        return generer_dv42(type_dv, branches, args.hc, args.distance, args.dv11, args.itineraire, args.ajuste)
    if type_dv in ("Dv43a", "Dv43b"):
        return generer_dv43(
            type_dv, args.mention, args.direction, args.hc, args.symbole, args.dv11, args.itineraire, args.ajuste
        )
    if type_dv in ("Dv43c", "Dv43d"):
        return generer_dv43_fleche(type_dv, args.direction, args.hc)
    if type_dv == "Dv44":
        return generer_dv44(args.mention, args.cote, args.hc)
    return generer_dv61(args.mention, args.hc, args.symbole, args.cartouche, args.dv11, args.itineraire, args.ajuste)


def _ajouter_commandes_h(sub) -> None:
    aides = {
        "H11": "Animation touristique, message littéral H11.",
        "H12": "Animation touristique, message graphique H12.",
        "H13": "Animation touristique, message graphique et littéral H13.",
        "H21": "Localisation d'un itinéraire touristique H21.",
        "H22": "Présignalisation d'un itinéraire touristique H22 (1 à 4 panneaux).",
        "H23": "Présignalisation d'un itinéraire touristique sans nom H23.",
        "H24": "Fin d'un itinéraire touristique H24.",
        "H31": "Patrimoine culturel et direction H31.",
        "H32": "Patrimoine culturel, dessin et direction H32.",
        "H33": "Patrimoine culturel et dessin H33.",
    }
    for type_h, aide in aides.items():
        p = sub.add_parser(type_h.lower(), help=aide)
        p.set_defaults(type_h=type_h)
        groupe = type_h[:2]
        if type_h in ("H11", "H13", "H21", "H24"):
            p.add_argument("nom", help="Lignes séparées par \\n.")
        if type_h == "H12":
            p.add_argument("nom", nargs="?", help="Nom du lieu (registre facultatif), lignes séparées par \\n.")
        if type_h == "H23":
            p.add_argument("nom", nargs="?", help="Refusé : un H23 ne porte pas de nom.")
        if type_h == "H11":
            p.add_argument(
                "--fleche", type=float, nargs="?", const=ANGLE_H11,
                help="Flèche, orientée en degrés (0 à droite, 90 en haut ; 154, celui du modèle, par défaut).",
            )  # fmt: skip
        if type_h in ("H12", "H13"):
            p.add_argument("--dimensions", required=type_h == "H12", help="LONGUEURxHAUTEUR en mm (4000x2800).")
        if type_h in ("H12", "H13", "H32", "H33"):
            p.add_argument("--image", type=Path, help="Dessin SVG (tracés seulement) ; couleurs non contrôlées.")
        if type_h == "H22":
            p.add_argument("--panneau", action="append", required=True, help="« direction:nom », répétable (1 à 4).")
        if type_h == "H23":
            p.add_argument("--direction", choices=DIRECTIONS_H, required=True)
        if groupe == "H2":
            p.add_argument(
                "--logo", type=Path, action="append", default=[],
                help="Logotype SVG ; sur un H22, un seul pour tous les panneaux ou un par --panneau.",
            )  # fmt: skip
            p.add_argument("--dv11", action="store_true", help="Surmonte d'un panneau Dv11 (circuit cycliste).")
        if groupe == "H3":
            p.add_argument("nom", help="Nom, lignes séparées par \\n ; « ~ » en italique.")
            p.add_argument("--ideogramme", help="ID16a, ID16b, ID16c, ID16d, ID16e ou autre ID*.")
            p.add_argument("--distance", help="Distance en kilomètres.")
            p.add_argument("--suivre", help="Compose « suivre NOM ».")
            p.add_argument("--direction", help="Texte libre (« ~1ère à droite »).")
        if type_h in ("H32", "H33"):
            p.add_argument("--hauteur-dessin", type=float, help="Hauteur du registre graphique en mm.")
        p.add_argument("--hb", type=float, default=HB_H10 if groupe == "H1" else HB_H20_H30)
        if groupe != "H1":
            p.add_argument("--ajuste", action="store_true", help="Dimensions du contenu, hors tableau de l'IISR.")
        p.add_argument("-o", "--sortie", type=Path, required=True)


def _generer_h(args) -> tuple[str, dict]:
    type_h = args.type_h
    if type_h == "H11":
        return generer_h11(args.nom, args.fleche, args.hb)
    if type_h == "H12":
        return generer_h12(args.dimensions, args.nom, args.image, args.hb)
    if type_h == "H13":
        return generer_h13(args.nom, args.image, args.dimensions, args.hb)
    if type_h.startswith("H3"):
        return generer_h30(
            type_h, args.nom, args.ideogramme, args.distance, args.suivre, args.direction,
            getattr(args, "image", None), getattr(args, "hauteur_dessin", None), args.hb, args.ajuste,
        )  # fmt: skip
    if type_h == "H22":
        panneaux = []
        for spec in args.panneau:
            direction, sep, nom = spec.partition(":")
            if not sep or direction.strip() not in DIRECTIONS_H:
                raise ValueError(f"H22 : direction obligatoire, format « direction:nom » : {spec!r}.")
            panneaux.append(PanneauH20(nom, direction.strip()))
    else:
        panneaux = [PanneauH20(args.nom, getattr(args, "direction", None))]
    if args.logo and len(args.logo) not in (1, len(panneaux)):
        raise ValueError(f"{type_h} : un logotype pour tous les panneaux, ou un par panneau.")
    for i, panneau in enumerate(panneaux):
        if args.logo:
            panneau.logo = args.logo[i % len(args.logo)]
    return generer_h20(type_h, panneaux, args.hb, args.dv11, args.ajuste)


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

    for type_d29, aide in (("D29a", "Lieux-dits et fermes avec distance D29a."), ("D29b", "Lieux-dits et fermes D29b.")):
        p_d29 = sub.add_parser(type_d29.lower(), help=aide)
        p_d29.set_defaults(type_d29=type_d29)
        p_d29.add_argument(
            "--panneau",
            action="append",
            required=True,
            help="« droite:Changey|2,5 » (D29a) ou « gauche:les Avots » (D29b), répétable (1 à 4).",
        )
        p_d29.add_argument("--hb", type=float, default=62.5, help="62,5, 100 ou 125.")
        p_d29.add_argument("--capitales", action="store_true", help="Capitales L1 au lieu de l'italique (sauf « ~ »).")
        p_d29.add_argument("--ajuste", action="store_true", help="Longueur du contenu, hors tableau de l'IISR.")
        p_d29.add_argument("-o", "--sortie", type=Path, required=True)

    p_e38 = sub.add_parser("e38", help="Limite de gestion d'un réseau autoroutier E38.")
    p_e38.add_argument("texte", help="Premier registre : 1 à 3 lignes séparées par \\n.")
    p_e38.add_argument("message", help="Second registre (« bonne route »).")
    p_e38.add_argument("--logo", type=Path, help="Logotype SVG du gestionnaire ; sans lui, la case reste blanche.")
    p_e38.add_argument("--sans-case", action="store_true", help="Pas de case pour le logotype.")
    p_e38.add_argument("--hb", type=float, default=100.0)
    p_e38.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
    p_e38.add_argument("-o", "--sortie", type=Path, required=True)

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
        p_d42.add_argument(
            "--branche",
            action="append",
            required=True,
            help="Format 'angle:fond:ligne1\\nligne2' ; fond « velo » : encart cyclable Dv44 (1 ou 2 mentions), "
            "sous les autres blocs du même angle.",
        )
        p_d42.add_argument("--hc-velo", type=float, help="Hc des encarts vélo en mm (40 par défaut, 50 au plus).")
        p_d42.add_argument("--listel-velo", action="store_true", help="Listel vert fin autour des encarts vélo.")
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
        p_d31.add_argument("--itineraire-s", help="Registre jaune d'itinéraire « S » : numéro seul (« 1 »).")
        p_d31.add_argument("--bis", help="Registre jaune « Bis » : 1 à 4 mentions séparées par \\n, sans distance.")
        p_d31.add_argument("--aire", help="Texte complet de l'aire (« aire de … »), lignes séparées par \\n.")
        p_d31.add_argument("--cote", choices=("droite", "gauche"), default="droite", help="Côté de la sortie.")
        p_d31.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_d31.add_argument("-o", "--sortie", type=Path, required=True)

    for type_d32, regles in TYPES_D32.items():
        p_d32 = sub.add_parser(type_d32.lower(), help=f"Signalisation avancée d'aire {type_d32}.")
        p_d32.set_defaults(type_d32=type_d32)
        p_d32.add_argument("texte", help="Texte complet de l'aire (« aire de … »), lignes séparées par \\n.")
        p_d32.add_argument("--hb", type=float, default=regles["hb"])
        p_d32.add_argument("--cote", choices=("droite", "gauche"), default="droite", help="Côté de la sortie.")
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
        p_d41.add_argument("--itineraire-s", help="Registre jaune d'itinéraire « S » : numéro seul (« 1 »).")
        p_d41.add_argument("--bis", help="Registre jaune « Bis » : 1 à 4 mentions séparées par \\n, sans distance.")
        p_d41.add_argument("--aire", help="Texte complet de l'aire (« aire de … »), lignes séparées par \\n.")
        p_d41.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_d41.add_argument("-o", "--sortie", type=Path, required=True)

    for type_da31, regles in {**TYPES_DA31, **TYPES_DA41}.items():
        p_da31 = sub.add_parser(type_da31.lower(), help=f"Affectation de voie {type_da31}.")
        p_da31.set_defaults(type_da31=type_da31)
        p_da31.add_argument("--hb", type=float, default=regles["hb"])
        if type_da31 in TYPES_DA41:
            p_da31.add_argument("--distance", required=True, help="Distance (« 600 m », « 1,5 km »).")
            p_da31.add_argument("--aire", help="Texte complet de l'aire (« aire de … »), lignes séparées par \\n.")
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
        p_d52.add_argument("--signal", choices=tuple(SIGNAUX_INCORPORES), help="Signal dynamique sous la branche (IISR-9, art. 180).")
        p_d52.add_argument("--cote", choices=("droite", "gauche"), default="droite", help="Côté de la sortie.")
        p_d52.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_d52.add_argument("-o", "--sortie", type=Path, required=True)

    p_d44 = sub.add_parser("d44", help="Signalisation avancée d'un village étape D44.")
    p_d44.add_argument("nom", help="Nom du village étape.")
    p_d44.add_argument("--sortie-numero", help="Numéro de la sortie (« 19 », « 40b »).")
    p_d44.add_argument("--encart", action="append", default=[], help="Route bidirectionnelle (« N 81 »), sans sortie.")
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
            help="« distance|carburant|restauration|cartouche|direction|logos » (« 30 km|1|2|A 6|LYON|a.svg,b.svg »), "
            "les trois derniers champs facultatifs ; logotypes SVG placés carburant d'abord. Répétable.",
        )  # fmt: skip
        p_d48.add_argument("--hb", type=float, default=regles["hb"])
    for nom in ("d44", "d45", *(t.lower() for t in (*TYPES_D46, *TYPES_D47, *TYPES_D48))):
        p_lot = sub.choices[nom]
        p_lot.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_lot.add_argument("-o", "--sortie", type=Path, required=True)

    for type_d63, regles in TYPES_D63.items():
        p_d63 = sub.add_parser(type_d63.lower(), help=f"Confirmation {type_d63}.")
        p_d63.set_defaults(type_d63=type_d63)
        if regles["numero"]:
            p_d63.add_argument("--sortie-numero", required=True, help="Numéro de la sortie (« 19 », « 40b »).")
            p_d63.add_argument("--cote", choices=("droite", "gauche"), default="droite", help="Côté de la sortie.")
        else:
            p_d63.add_argument("--encart", action="append", required=True, help="Autoroute (« A 31 ») ; E41 en plus admis.")
        p_d63.add_argument("--distance", required=True, help="Nombre de km sans unité (« 25 », « 2,5 »).")
        p_d63.add_argument("--registre", action="append", required=True, help="Format 'fond:mention1\\nmention2'.")

    p_d69a = sub.add_parser("d69a", help="Fin d'itinéraire « S » D69a.")
    p_d69a.add_argument("--numero", required=True, help="Numéro de l'itinéraire « S » (1 à 3 chiffres).")
    p_d69b = sub.add_parser("d69b", help="Fin d'itinéraire « Bis » D69b.")
    p_d69b.add_argument("--registre", help="Confirmation facultative, format 'fond:NOM:17' (ou 'fond:NOM|17').")
    p_d71 = sub.add_parser("d71", help="Signalisation complémentaire de sortie D71.")
    p_d71.add_argument("--mention", action="append", required=True, help="Mention (« ~gendarmerie » en italique), 1 à 3.")
    p_d72 = sub.add_parser("d72", help="Sorties desservant une agglomération D72.")
    p_d72.add_argument("nom", help="Nom de l'agglomération.")
    p_d72.add_argument("--sortie-numero", action="append", required=True, help="Numéro de sortie, au moins deux fois.")
    p_d73 = sub.add_parser("d73", help="Présignalisation complémentaire de sortie D73.")
    p_d73.add_argument("--sortie-numero", required=True, help="Numéro de la sortie (« 19 », « 40b »).")
    for p_cote in (p_d72, p_d73):
        p_cote.add_argument("--cote", choices=("droite", "gauche"), default="droite", help="Côté de la sortie.")
    p_d74a = sub.add_parser("d74a", help="Présignalisation complémentaire de bifurcation D74a.")
    p_d74a.add_argument("--encart", action="append", required=True, help="Autoroute (« A 6 »), une ou deux fois.")
    p_d74b = sub.add_parser("d74b", help="Présignalisation complémentaire de bifurcation D74b.")
    for p_dist in (p_d73, p_d74a, p_d74b):
        p_dist.add_argument("--distance", required=True, help="Distance (« 2000 m »).")
    p_d79a = sub.add_parser("d79a", help="Signalisation complémentaire d'itinéraire « S » D79a.")
    p_d79a.add_argument("--registre", action="append", required=True, help="Format 'fond:mention1\\nmention2'.")
    p_d79a.add_argument("--numero", required=True, help="Numéro de l'itinéraire « S » (1 à 3 chiffres).")
    p_d79b = sub.add_parser("d79b", help="Signalisation complémentaire d'itinéraire « Bis » D79b.")
    p_d79b.add_argument("--bis", required=True, help="Mentions de l'itinéraire « Bis », séparées par \\n.")
    p_d79b.add_argument("--suivre", required=True, help="Mention à suivre, format 'fond:NOM' (bleu, vert ou blanc).")
    for nom in (t.lower() for t in (*TYPES_D63, *TYPES_D70)):
        p_lot = sub.choices[nom]
        regles = {t.lower(): r for t, r in {**TYPES_D63, **TYPES_D70}.items()}[nom]
        p_lot.add_argument("--hb", type=float, default=regles["hb"])
        p_lot.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_lot.add_argument("-o", "--sortie", type=Path, required=True)

    for type_e30, aide in (("E31", "Localisation d'un lieu traversé E31."), ("E32", "Localisation d'un cours d'eau E32.")):
        p_e30 = sub.add_parser(type_e30.lower(), help=aide)
        p_e30.set_defaults(type_e30=type_e30)
        p_e30.add_argument("texte", help="Lignes séparées par \\n ; préfixe ~~ pour une ligne secondaire.")
        p_e30.add_argument("--hb", type=float, default=100.0)
        if type_e30 == "E31":
            p_e30.add_argument("--symbole", help="SU4 (rocade), ID16a, ID16b, ID16c, ID16d ou ID16e.")
        p_e30.add_argument("--alignement", choices=("gauche", "centre"))
        p_e30.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_e30.add_argument("-o", "--sortie", type=Path, required=True)

    for type_e33, aide in (("E33a", "Parc ou espace protégé E33a."), ("E33b", "Commune d'un parc ou espace protégé E33b.")):
        p_e33 = sub.add_parser(type_e33.lower(), help=aide)
        p_e33.set_defaults(type_e33=type_e33)
        p_e33.add_argument("texte", help="Lignes séparées par \\n ; petit mot de liaison entre soulignés (« _DU_ MORVAN »).")
        p_e33.add_argument("--ideogramme", required=True, help="ID15a1 à ID15a48, ID15b, ID15c, ID15d ou ID15f.")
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

    for type_local, regles in TYPES_LOCAUX.items():
        aide = "Information locale" if type_local.startswith("Dc") else "Jalonnement piétonnier"
        p_loc = sub.add_parser(type_local.lower(), help=f"{aide} {type_local} (ensemble de 1 à 6 panneaux).")
        p_loc.set_defaults(type_local=type_local)
        p_loc.add_argument(
            "--panneau",
            action="append",
            required=True,
            help=f"Format 'direction:mention|ID1a|fond=violet|etoiles=3|temps=10 min|non-accessible' ; directions : "
            f"{', '.join(regles['directions'])}. Étoiles sur les Dc ; temps (ou distance=) et non-accessible sur les Dp.",
        )
        p_loc.add_argument("--hb", type=float, default=regles["hb"], help=f"{', '.join(f'{v:g}' for v in regles['hbs'])}.")
        p_loc.add_argument("--fond", help="Fond des panneaux sans « fond= » : nom (« violet ») ou #rrggbb.")
        p_loc.add_argument("--ajuste", action="store_true", help="Longueur du contenu, hors tableau de l'IISR.")
        p_loc.add_argument("-o", "--sortie", type=Path, required=True)

    for type_dp in TYPES_DP:
        p_dp = sub.add_parser(type_dp.lower(), help=f"Jalonnement piétonnier {type_dp}.")
        p_dp.set_defaults(type_dp=type_dp)
        p_dp.add_argument("--distance", required=True, help="Distance en mètres, sans unité (« 400 »).")
        p_dp.add_argument("-o", "--sortie", type=Path, required=True)

    p_e51 = sub.add_parser("e51", help="Plaquette de repérage E51 (point de repère seul).")
    p_e51.add_argument("--pr", required=True, help="Point de repère (« 58,5 »).")
    p_e51.add_argument("--largeur", type=float, help="Largeur en mm réels (défaut : 300).")
    p_e51.add_argument("-o", "--sortie", type=Path, required=True)

    for type_e50 in TYPES_E50:
        aide = "Plaquette" if type_e50.endswith("c") else "Borne"
        p_e50 = sub.add_parser(type_e50.lower(), help=f"{aide} de repérage {type_e50}.")
        p_e50.set_defaults(type_e50=type_e50)
        p_e50.add_argument("--route", required=True, help="Numéro de la route (« A 38 », « D974 »…).")
        p_e50.add_argument("--pr", required=True, help="Point de repère (« 12 » ou « 14,200 »).")
        p_e50.add_argument("--sens", help="Sens de la chaussée : D ou G.")
        p_e50.add_argument("--rocade-sens", choices=tuple(ROCADE_SENS), help="INTÉRIEUR ou EXTÉRIEUR.")
        p_e50.add_argument("--altitude", help="Altitude en mètres (variantes b, obligatoire).")
        p_e50.add_argument("--cote", action="store_true", help="Ajoute la vue de côté (bornes), qui porte alors le PR.")
        p_e50.add_argument("--fleche", choices=("gauche", "droite"), help="Sens des PR croissants.")
        p_e50.add_argument("--localite", help="Localité et distance sur la face d'une borne (« GAP 5,3 »).")
        p_e50.add_argument("--rocade", action="store_true", help="Ajoute l'élément SU4 au-dessous.")
        p_e50.add_argument("--autoroute", action="store_true", help="Borne d'autoroute de 500 × 650 mm (E52a, E52b).")
        p_e50.add_argument("--largeur", type=float, help="Largeur de la face en mm réels (défaut : 350, ou 250 pour une plaquette carrée).")
        p_e50.add_argument("-o", "--sortie", type=Path, required=True)

    for type_e37, aide in (("E37a", "Œuvre d'art et auteur E37a."), ("E37b", "Auteur d'une œuvre d'art E37b.")):
        p_e37 = sub.add_parser(type_e37.lower(), help=aide)
        p_e37.set_defaults(type_e37=type_e37)
        if type_e37 == "E37a":
            p_e37.add_argument("oeuvre", help="Nom de l'œuvre.")
        p_e37.add_argument("--metier", required=True, help="Métier de l'auteur (« sculpteur »).")
        p_e37.add_argument("--auteur", required=True, help="Nom de l'auteur.")
        p_e37.add_argument("--hb", type=float, default=HB_E37)
        p_e37.add_argument("--ajuste", action="store_true", help="Dimensions exactes, hors tableau de l'IISR.")
        p_e37.add_argument("-o", "--sortie", type=Path, required=True)

    p_e39 = sub.add_parser("e39", help="Entrée dans un État membre de la Communauté européenne E39.")
    p_e39.add_argument("pays", nargs="?", default="FRANCE")
    p_e39.add_argument("-o", "--sortie", type=Path, required=True)

    _ajouter_commandes_dv(sub)
    _ajouter_commandes_h(sub)

    sub.add_parser("lot", help="Génère les 163 fichiers du lot directionnel par défaut dans direction/.")

    args = parser.parse_args()
    if args.commande == "lot":
        produire_lot_defaut()
        return 0
    if args.commande == "cartouche":
        svg, _ = generer_cartouche(args.numero, args.hc, args.type_cart)
    elif hasattr(args, "type_local"):
        panneaux = [lire_panneau(s) for s in args.panneau]
        svg, _ = generer_local(args.type_local, panneaux, args.hb, args.fond, args.ajuste)
    elif hasattr(args, "type_dv"):
        svg, _ = _generer_dv(args)
    elif hasattr(args, "type_h"):
        svg, _ = _generer_h(args)
    elif hasattr(args, "type_dp"):
        svg, _ = generer_dp(args.type_dp, args.distance)
    elif args.commande == "e51":
        svg, _ = generer_e51(args.pr, args.largeur)
    elif hasattr(args, "type_e50"):
        svg, _ = generer_e50(
            args.type_e50, args.route, args.pr, args.sens, args.rocade_sens, args.altitude, args.cote,
            args.fleche, args.localite, args.rocade, args.largeur, args.autoroute,
        )
    elif hasattr(args, "type_e37"):
        svg, _ = generer_e37(args.type_e37, getattr(args, "oeuvre", None), args.metier, args.auteur, args.hb, args.ajuste)
    elif args.commande == "e39":
        svg, _ = generer_e39(args.pays)
    elif hasattr(args, "type_d29"):
        panneaux = [lire_panneau_d29(s) for s in args.panneau]
        svg, _ = generer_d29(args.type_d29, panneaux, args.hb, args.capitales, args.ajuste)
    elif args.commande == "e38":
        textes = [t.strip() for t in args.texte.replace("\\n", "\n").splitlines() if t.strip()]
        svg, _ = generer_e38(textes, args.message, args.hb, args.logo, not args.sans_case, args.ajuste)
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
            args.itineraire_s,
            _parser_bis_cli(args.bis),
        )
    elif hasattr(args, "type_d32"):
        svg, _ = generer_d32(args.type_d32, args.texte, args.hb, args.ajuste, args.cote)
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
            args.itineraire_s,
            _parser_bis_cli(args.bis),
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
            **({"aire": args.aire} if distance else {}),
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
            args.signal,
        )
    elif args.commande == "d44":
        svg, _ = generer_d44(args.nom, args.distance, args.ce, args.sortie_numero, args.hb, args.ajuste, args.encart)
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
    elif hasattr(args, "type_d63"):
        svg, _ = generer_d63(
            args.type_d63,
            [_parser_registre_d60_cli(s) for s in args.registre],
            args.distance,
            args.hb,
            getattr(args, "sortie_numero", None),
            getattr(args, "encart", None),
            getattr(args, "cote", "droite"),
            args.ajuste,
        )
    elif args.commande == "d69a":
        svg, _ = generer_d69a(args.numero, args.hb, args.ajuste)
    elif args.commande == "d69b":
        registre = _parser_registre_d60_cli(args.registre.replace("|", ":")) if args.registre else None
        svg, _ = generer_d69b(registre, args.hb, args.ajuste)
    elif args.commande == "d71":
        svg, _ = generer_d71(args.mention, args.hb, args.ajuste)
    elif args.commande == "d72":
        svg, _ = generer_d72(args.nom, args.sortie_numero, args.hb, args.cote, args.ajuste)
    elif args.commande == "d73":
        svg, _ = generer_d73(args.sortie_numero, args.distance, args.hb, args.cote, args.ajuste)
    elif args.commande in ("d74a", "d74b"):
        type_d74 = "D74" + args.commande[-1]
        svg, _ = generer_d74(type_d74, args.distance, getattr(args, "encart", None), args.hb, args.ajuste)
    elif args.commande == "d79a":
        svg, _ = generer_d79a([_parser_registre_d60_cli(s) for s in args.registre], args.numero, args.hb, args.ajuste)
    elif args.commande == "d79b":
        mentions = [m.strip() for m in args.bis.replace("\\n", "\n").splitlines() if m.strip()]
        svg, _ = generer_d79b(mentions, _parser_registre_d60_cli(args.suivre), args.hb, args.ajuste)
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
        svg, _ = generer_d42(
            branches, args.commande == "d42b", args.hb, args.distance, args.ajuste,
            hc_velo_mm=args.hc_velo, listel_velo=args.listel_velo,
        )  # fmt: skip
    else:
        return 2

    ecrire_svg(args.sortie, svg)
    print(f"Généré : {args.sortie}")
    return 0
