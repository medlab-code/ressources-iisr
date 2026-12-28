# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Symboles et idéogrammes insérés dans les panneaux : lecture, cache et dessin."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
import re
import xml.etree.ElementTree as ET

from .constantes import BLEU, CONTOUR, DOSSIER_SIGNAUX, JAUNE
from .texte import composer_ligne, ecrire_ligne
from .trace import chemin_rect_arrondi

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
    "ID16C": "../signaux-generes/ideogrammes/ID16c.svg",
    "ID16D": "ideogrammes/ID16d.svg",
    "ID16E": "ideogrammes/ID16e.svg",
}

NUMERO_SU1_RE = re.compile(r"[0-9]{1,3}")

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
            for nom in ("fill", "stroke", "stroke-width", "stroke-linejoin", "stroke-linecap", "d"):
                if nom in elem.attrib:
                    valeur = COULEURS_SYMBOLES.get(elem.attrib[nom].lower(), elem.attrib[nom])
                    attributs.append(f'{nom}="{valeur}"')
            traces.append(f"    <path {' '.join(attributs)} />")
        else:
            raise ValueError(f"Élément <{balise}> non pris en charge dans {chemin.name}.")
    return larg, haut, " ".join(translations), traces


def fichier_ideogramme(code: str) -> str:
    """Chemin, relatif à `signaux/`, d'un idéogramme `ID*` du Cerema ou, à défaut, de `signaux-generes/` (ID15f)."""
    for dossier in ("ideogrammes", "../signaux-generes/ideogrammes"):
        for chemin in (DOSSIER_SIGNAUX / dossier).glob("ID*.svg"):
            if chemin.stem.lower() == code.lower():
                return f"{dossier}/{chemin.name}"
    raise ValueError(f"Idéogramme inconnu : {code!r} (voir signaux/ideogrammes/ et signaux-generes/ideogrammes/).")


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


def composer_su1(
    type_iisr: str, numero: str, h: float, polices: set[str]
) -> tuple[float, Callable[[float, float], list[str]]]:
    """Symbole SU1 de hauteur `h` : largeur et fonction de dessin depuis le coin haut-gauche."""
    if not NUMERO_SU1_RE.fullmatch(numero.strip()):
        raise ValueError(f"{type_iisr} : numéro d'itinéraire « S » invalide {numero!r} (1 à 3 chiffres).")
    # Composé sans espace : les approches de L2 donnent le blanc du modèle entre « S » et le numéro.
    ligne = composer_ligne("L2", f"S{numero.strip()}", 0.72 * h)
    polices.add("L2")
    w = ligne[2] + 0.62 * h

    def dessiner(x: float, y: float) -> list[str]:
        boite = f'  <path fill="{CONTOUR}" stroke="none" d="{chemin_rect_arrondi(x, y, w, h, 0.0)}" />'
        return [boite, ecrire_ligne(ligne, x + 0.31 * h, y + 0.86 * h, JAUNE)]

    return w, dessiner


def composer_su2(hb_u: float) -> tuple[float, Callable[[float, float], list[str]]]:
    """Symbole SU2 « Bis » de 2,5 Hb de haut."""
    larg, haut, _, _ = charger_symbole("SU2")
    h = 2.5 * hb_u
    return larg * h / haut, lambda x, y: dessiner_symbole("SU2", x, y, h)
