# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Panneaux de localisation d'une œuvre d'art (E37a, E37b) et d'un État membre (E39).

Arrêté du 24/11/1967, art. 5-7 § A ; IISR-5, art. 99-1, 99-3 et annexe 23.

E37 : le texte réglementaire ne fixe pas la police ; la L5 (droite, avec minuscules) est celle qui
reproduit les modèles. L'exception Hc = Hb de l'art. 99-1 ne vise que les E31 et E32 : sur le fond noir
d'un E37, Hc est la gamme supérieure à Hb, comme sur un panneau D. Cotes en multiples de Hc, relevées sur
`E37a_cd.svg` et `E37b_cd.svg` (Hc = 50 mm, soit Hb = 40 mm, valeur par défaut).
"""

from __future__ import annotations

import xml.etree.ElementTree as ET

from .constantes import BLANC, BLEU, CONTOUR, DOSSIER_SIGNAUX, JAUNE, NOIR, UNITES_PAR_MM_REEL
from .dimensions import dimensions_panneaux, gamme_inferieure, hc_pour_fond, normaliser_panneaux
from .texte import vectoriser_ligne
from .trace import assembler_svg, chemin_rect_arrondi

HB_E37 = 40.0
# Hauteurs de capitale du nom de l'œuvre, du métier et de l'auteur.
CAP_OEUVRE, CAP_METIER, CAP_AUTEUR = 0.96, 0.84, 1.04
ECART_REGISTRES = 0.17


def _ligne(police: str, texte: str, cap: float) -> tuple[str, float, float]:
    """(tracé, abscisse minimale, largeur) d'une ligne."""
    d, (xmin, _, xmax, _), _ = vectoriser_ligne(police, texte, cap)
    return d, xmin, xmax - xmin


def _poser(ligne: tuple[str, float, float], x: float, base: float) -> str:
    d, xmin, _ = ligne
    return f'  <path fill="{BLANC}" stroke="none" transform="translate({x - xmin:.1f},{base:.1f})" d="{d}" />'


def generer_e37(
    type_iisr: str,
    oeuvre: str | None,
    metier: str,
    auteur: str,
    hb_mm: float = HB_E37,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un E37a (nom de l'œuvre, puis métier et auteur) ou un E37b (métier et auteur)."""
    metier = (metier or "").strip().rstrip(":").strip()
    auteur = (auteur or "").strip()
    oeuvre = (oeuvre or "").strip()
    if not metier or not auteur:
        raise ValueError(f"Un {type_iisr} porte un métier (« sculpteur ») et le nom de l'auteur.")
    if (type_iisr == "E37a") != bool(oeuvre):
        raise ValueError(f"{type_iisr} : le nom de l'œuvre est {'obligatoire' if type_iisr == 'E37a' else 'absent'}.")

    hc_mm = hc_pour_fond(hb_mm, "noir")
    hc = hc_mm * UNITES_PAR_MM_REEL
    l_metier = _ligne("L5", f"{metier} :", CAP_METIER * hc)
    l_auteur = _ligne("L5", auteur, CAP_AUTEUR * hc)
    l_oeuvre = _ligne("L5", oeuvre, CAP_OEUVRE * hc) if oeuvre else None

    # Registre du métier et de l'auteur : sa hauteur, celle du nom de l'œuvre en tête sur un E37a.
    if l_oeuvre:
        hauteurs = [2.04 * hc, 4.08 * hc]
        base_metier, base_auteur = 1.53 * hc, 3.36 * hc
        w = max(l_oeuvre[2] + 1.88 * hc, l_metier[2] + 1.30 * hc, l_auteur[2] + 1.88 * hc)
    else:
        hauteurs = [4.72 * hc]
        base_metier, base_auteur = 1.55 * hc, 3.84 * hc
        w = max(l_metier[2] + 1.59 * hc, l_auteur[2] + 1.88 * hc)
    naturelles = list(hauteurs)
    if not ajuste:
        longueur, normales = normaliser_panneaux(
            [h / UNITES_PAR_MM_REEL for h in hauteurs], lambda _: w / UNITES_PAR_MM_REEL
        )
        w, hauteurs = longueur * UNITES_PAR_MM_REEL, [h * UNITES_PAR_MM_REEL for h in normales]

    balises: list[str] = []
    y = 0.0
    for h in hauteurs:
        balises.append(
            f'  <path fill="{NOIR}" stroke="{CONTOUR}" stroke-width="10" '
            f'd="{chemin_rect_arrondi(0.0, y, w, h, 0.08 * hc)}" />'
        )
        y += h + ECART_REGISTRES * hc
    haut = y - ECART_REGISTRES * hc

    y = 0.0
    if l_oeuvre:
        balises.append(_poser(l_oeuvre, (w - l_oeuvre[2]) / 2.0, (hauteurs[0] - naturelles[0]) / 2.0 + 1.505 * hc))
        y = hauteurs[0] + ECART_REGISTRES * hc
    # Le métier reste à gauche ; l'ensemble est centré en hauteur dans le registre normalisé.
    y += (hauteurs[-1] - naturelles[-1]) / 2.0
    balises.append(_poser(l_metier, 0.65 * hc, y + base_metier))
    balises.append(_poser(l_auteur, (w - l_auteur[2]) / 2.0, y + base_auteur))

    larg_mm, haut_mm = w / UNITES_PAR_MM_REEL, haut / UNITES_PAR_MM_REEL
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": ["L5"],
        "hb_mm": hb_mm,
        "hc_mm": [hc_mm],
        "dimensions_panneaux_mm": dimensions_panneaux([(w, h) for h in hauteurs]),
    }
    return assembler_svg(larg_mm, haut_mm, balises), meta


# E39 : carré de 700 mm. Le modèle mesure 14 009 unités ; son nom de pays (`path16`) est recomposé.
COTE_E39 = 14000.0
COULEURS_E39 = {"#fefefe": BLANC, "#0000ff": BLEU, "#ffff00": JAUNE, "#1b1918": CONTOUR}
HC_E39 = 50.0
# Place entre les étoiles de gauche et de droite, à la hauteur du nom.
ETOILES_E39 = (3049.0, 10950.0)


def generer_e39(pays: str = "FRANCE") -> tuple[str, dict]:
    """Génère le panneau E39 d'entrée dans un État membre de la Communauté européenne."""
    pays = " ".join((pays or "").split())
    if not pays:
        raise ValueError("Un E39 porte le nom du pays.")
    hc_mm = HC_E39
    while True:
        cap = hc_mm * UNITES_PAR_MM_REEL
        pieces: list[tuple[str, float]] = []
        x = 0.0
        for caractere in pays.upper():
            if caractere.isspace():
                x += 0.5 * cap
                continue
            d, (xmin, _, xmax, _), avance = vectoriser_ligne("L2", caractere, cap)
            pieces.append((d, x - xmin))
            largeur = x + xmax - xmin
            x += avance + 0.13 * cap
        if largeur <= ETOILES_E39[1] - ETOILES_E39[0] - cap:
            break
        if gamme_inferieure(hc_mm) == hc_mm:
            raise ValueError(f"E39 : « {pays} » ne tient pas entre les étoiles.")
        hc_mm = gamme_inferieure(hc_mm)

    racine = ET.parse(DOSSIER_SIGNAUX / "localisation" / "e" / "E39.svg").getroot()
    groupe = next(e for e in racine.iter() if e.tag.endswith("}g"))
    balises = [f'  <g transform="scale({COTE_E39 / 14009.0:.6f}) {groupe.attrib["transform"]}">']
    for element in groupe:
        if element.attrib.get("id") == "path16":
            continue
        a = element.attrib
        trait = f' stroke="{CONTOUR}" stroke-width="10"' if a.get("stroke", "none") != "none" else ' stroke="none"'
        fond = COULEURS_E39.get(a["fill"], a["fill"])
        balises.append(f'    <path fill="{fond}"{trait} d="{a["d"]}" />')
    balises.append("  </g>")
    gauche = (COTE_E39 - largeur) / 2.0
    for d, dx in pieces:
        balises.append(
            f'  <path fill="{BLANC}" stroke="none" '
            f'transform="translate({gauche + dx:.1f},{(COTE_E39 + cap) / 2.0:.1f})" d="{d}" />'
        )
    cote_mm = COTE_E39 / UNITES_PAR_MM_REEL
    return assembler_svg(cote_mm, cote_mm, balises), {
        "type_iisr": "E39",
        "dimensions_reelles_mm": [cote_mm, cote_mm],
        "polices": ["L2"],
        "hc_mm": [hc_mm],
    }
