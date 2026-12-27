# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Symboles et idéogrammes insérés dans les panneaux : lecture, cache et dessin."""

from __future__ import annotations

from pathlib import Path
import xml.etree.ElementTree as ET

from .constantes import BLEU, DOSSIER_SIGNAUX, JAUNE

# Symboles insérables dans une mention, et recoloration aux teintes du générateur.
SYMBOLES: dict[str, str] = {
    "SC17": "symboles/sc/SC17.svg",
    "SU2": "symboles/su-se/SU2.svg",
    "SU4": "symboles/su-se/SU4.svg",
    "SU5": "symboles/su-se/SU5.svg",
}
# Symboles d'un panneau E31 : rocade, et patrimoine (arrêté du 24/11/1967, idéogrammes ID16).
SYMBOLES_E31: dict[str, str] = {
    "SU4": SYMBOLES["SU4"],
    "ID16A": "ideogrammes/ID16a.svg",
    "ID16B": "ideogrammes/ID16b.svg",
    "ID16D": "ideogrammes/ID16d.svg",
    "ID16E": "ideogrammes/ID16e.svg",
}

COULEURS_SYMBOLES = {"#0000ff": BLEU, "#ffff00": JAUNE}

_CACHE_SYMBOLES: dict[str, tuple[float, float, str, list[str]]] = {}


def lire_symbole(chemin: Path) -> tuple[float, float, str, list[str]]:
    """Lit (largeur, hauteur, translation du groupe, balises <path>) d'un symbole SVG du dépôt."""
    racine = ET.parse(chemin).getroot()
    xmin, ymin, larg, haut = (float(v) for v in racine.attrib["viewBox"].split())
    # Une origine de `viewBox` non nulle (CE29) est ramenée en (0, 0).
    translations: list[str] = [f"translate({-xmin:g},{-ymin:g})"] if xmin or ymin else []
    traces: list[str] = []
    for elem in list(racine.iter())[1:]:
        balise = elem.tag.rsplit("}", 1)[-1]
        if balise == "g":
            if "transform" in elem.attrib:
                translations.append(elem.attrib["transform"])
        elif balise == "path":
            attributs = []
            for nom in ("fill", "stroke", "stroke-width", "stroke-linejoin", "d"):
                if nom in elem.attrib:
                    valeur = COULEURS_SYMBOLES.get(elem.attrib[nom].lower(), elem.attrib[nom])
                    attributs.append(f'{nom}="{valeur}"')
            traces.append(f"    <path {' '.join(attributs)} />")
        else:
            raise ValueError(f"Élément <{balise}> non pris en charge dans {chemin.name}.")
    return larg, haut, " ".join(translations), traces


def charger_fichier(chemin: str) -> tuple[float, float, str, list[str]]:
    """Fichier SVG de `signaux/` désigné par son chemin relatif, avec cache."""
    if chemin not in _CACHE_SYMBOLES:
        _CACHE_SYMBOLES[chemin] = lire_symbole(DOSSIER_SIGNAUX / chemin)
    return _CACHE_SYMBOLES[chemin]


def dessiner_fichier(chemin: str, x: float, y: float, largeur_u: float) -> list[str]:
    """Dessine un fichier de `signaux/` de largeur `largeur_u` dont le coin haut-gauche est en (x, y)."""
    larg, _, translation, chemins = charger_fichier(chemin)
    transformation = f"translate({x:.1f},{y:.1f}) scale({largeur_u / larg:.6f}) {translation}"
    return [f'  <g transform="{transformation}" stroke-width="28.222">', *chemins, "  </g>"]


def charger_symbole(code: str) -> tuple[float, float, str, list[str]]:
    """Symbole insérable dans une mention ou sur un panneau E31, avec cache."""
    if code not in _CACHE_SYMBOLES:
        _CACHE_SYMBOLES[code] = lire_symbole(DOSSIER_SIGNAUX / {**SYMBOLES, **SYMBOLES_E31}[code])
    return _CACHE_SYMBOLES[code]


def dessiner_symbole(code: str, x: float, y: float, hauteur_u: float) -> list[str]:
    """Dessine un symbole de hauteur `hauteur_u` dont le coin haut-gauche est en (x, y)."""
    _, haut, translation, chemins = charger_symbole(code)
    transformation = f"translate({x:.1f},{y:.1f}) scale({hauteur_u / haut:.6f}) {translation}"
    return [f'  <g transform="{transformation}" stroke-width="28.222">', *chemins, "  </g>"]
