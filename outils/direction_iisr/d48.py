# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Panneaux D48a, D48b et D48c de présignalisation des aires de service autoroutières.

Arrêté du 24/11/1967, art. 5-3 ; IISR-5, art. 84-2, annexe 11 (p. 99).

Un seul registre à fond bleu : en tête les idéogrammes ID14a (carburant) et ID26a (restauration), puis une
ligne par aire avec sa distance et ses logotypes. Les logotypes des marques ne sont pas fournis : sans
fichier SVG de l'utilisateur, ce sont des carrés blancs vides. Une mention de direction peut compléter un
cartouche, à sa droite. Il n'y a pas de modèle officiel en SVG ; les proportions suivent la page 99 de l'annexe 11.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .cartouches import construire_cartouche_elements, detecter_type_cartouche
from .constantes import BLANC, STYLES_FOND, UNITES_PAR_MM_REEL
from .d41 import dessiner_distance, mesurer_distance
from .d60 import dessiner_cadre
from .dimensions import dimensions_panneaux, gamme_inferieure, hc_pour_fond, normaliser_panneaux
from .localisation import inserer_logo
from .symboles import dessiner_fichier
from .texte import composer_ligne, ecrire_ligne
from .trace import assembler_svg, chemin_rect_arrondi

REFERENCE = "arrêté du 24/11/1967, art. 5-3 ; IISR-5, art. 84-2, annexe 11 (p. 99)"
# `lignes` : nombres de lignes admis ; `cartouches` : rang de la première ligne qui porte un cartouche.
TYPES_D48: dict[str, dict] = {
    "D48a": {"lignes": (2,), "cartouches": None, "hb": 250.0},
    "D48b": {"lignes": (3,), "cartouches": 1, "hb": 250.0},
    "D48c": {"lignes": (1, 2), "cartouches": 0, "hb": 250.0},
}
IDEOGRAMMES_D48 = ("ideogrammes/ID14a.svg", "ideogrammes/ID26a.svg")


@dataclass
class LigneD48:
    distance: str
    carburant: int
    restauration: int
    route: str | None = None
    direction: str | None = None  # mention à droite du cartouche (« LYON »)
    logos: tuple[Path, ...] = ()  # SVG des logotypes, carburant d'abord


def _controler(type_iisr: str, lignes: list[LigneD48]) -> None:
    regles = TYPES_D48[type_iisr]
    if len(lignes) not in regles["lignes"]:
        attendu = " ou ".join(str(n) for n in regles["lignes"])
        raise ValueError(f"{type_iisr} : il faut {attendu} ligne(s), pas {len(lignes)} ({REFERENCE}).")
    premiere = regles["cartouches"]
    for rang, ligne in enumerate(lignes):
        if not ligne.distance.strip().endswith("km"):
            raise ValueError(f"{type_iisr} : distance en kilomètres attendue, pas {ligne.distance!r} ({REFERENCE}).")
        if ligne.carburant < 0 or ligne.restauration < 0 or not 1 <= ligne.carburant + ligne.restauration <= 3:
            raise ValueError(f"{type_iisr} : de 1 à 3 logotypes par ligne ({REFERENCE}).")
        if len(ligne.logos) > ligne.carburant + ligne.restauration:
            raise ValueError(f"{type_iisr} : plus de fichiers de logotypes que de carrés sur la ligne {rang + 1}.")
        if ligne.direction is not None and (ligne.route is None or not ligne.direction.strip()):
            raise ValueError(f"{type_iisr} : mention de direction sans cartouche ou vide, ligne {rang + 1} ({REFERENCE}).")
        attendu_cartouche = premiere is not None and rang >= premiere
        if attendu_cartouche and (ligne.route is None or detecter_type_cartouche(ligne.route) != "E42"):
            raise ValueError(f"{type_iisr} : cartouche E42 obligatoire sur la ligne {rang + 1} ({REFERENCE}).")
        if not attendu_cartouche and ligne.route is not None:
            raise ValueError(f"{type_iisr} : pas de cartouche sur la ligne {rang + 1} ({REFERENCE}).")


def generer_d48(
    type_iisr: str, lignes: list[LigneD48], hb_mm: float | None = None, ajuste: bool = False
) -> tuple[str, dict]:
    """Génère un panneau D48a, D48b ou D48c ; `lignes` : une par aire, de haut en bas."""
    _controler(type_iisr, lignes)
    hb_mm = TYPES_D48[type_iisr]["hb"] if hb_mm is None else hb_mm
    hc_mm = hc_pour_fond(hb_mm, "bleu")
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    ep, r_ext = 0.10 * hc_u, 0.20 * hc_u
    hc_cart_mm = gamme_inferieure(gamme_inferieure(hc_mm))
    polices: set[str] = set()

    distances = [mesurer_distance(type_iisr, l.distance, "bleu", hc_mm, unite_reduite=True) for l in lignes]
    if type_iisr == "D48a":
        valeurs = [float(l.distance.strip()[:-2].replace(",", ".")) for l in lignes]
        if valeurs[0] >= valeurs[1]:
            raise ValueError(f"D48a : les distances doivent être croissantes ({REFERENCE}).")
    cartouches: list[tuple[float, float] | None] = []
    mentions: list[tuple[float, float, float] | None] = []  # (ligne composée, largeur ajoutée)
    hc_cart_u = hc_cart_mm * UNITES_PAR_MM_REEL
    for ligne, mesure in zip(lignes, distances):
        mentions.append(None)
        polices.update(mesure["polices"])
        if ligne.route is None:
            cartouches.append(None)
            continue
        _, w_c, h_c, _, police = construire_cartouche_elements(ligne.route, hc_cart_mm, mode="registre")
        polices.add(police)
        if ligne.direction is not None:
            mentions[-1] = composer_ligne("L2", ligne.direction.strip().upper(), hc_cart_u)
            polices.add("L2")
            w_c += 0.5 * hc_cart_u + mentions[-1][2]
        cartouches.append((w_c, h_c))  # largeur de l'ensemble cartouche et mention

    # Colonne des distances, alignées à droite ; un cartouche et sa mention, centrés sur la distance, peuvent déborder.
    debords = [(c[0] - d["w"]) / 2.0 if c else 0.0 for c, d in zip(cartouches, distances)]
    blanc_droit = max(0.5 * hc_u, max(debords) + (0.5 if any(mentions) else 0.25) * hc_u)
    w_colonne = max(d["w"] + max(e, 0.0) for d, e in zip(distances, debords))

    cote, blanc = 2.0 * hc_u, 0.5 * hc_u
    colonnes = [max(l.carburant for l in lignes), max(l.restauration for l in lignes)]
    nb = sum(colonnes)
    w_carres = nb * cote + (nb - 1) * blanc
    w_contenu = w_colonne + blanc_droit + w_carres
    ecarts = [blanc] + [0.75 * hc_u if c else blanc for c in cartouches[1:]]
    h_contenu = cote + sum(ecarts) + cote * len(lignes)

    w_total = 2.0 * ep + 2.0 * blanc + w_contenu
    h_reg = 2.0 * ep + 2.0 * blanc + h_contenu
    ajout = 0.0
    if not ajuste:
        longueur, hauteurs = normaliser_panneaux(
            [h_reg / UNITES_PAR_MM_REEL], lambda _: w_total / UNITES_PAR_MM_REEL
        )
        w_total = longueur * UNITES_PAR_MM_REEL
        ajout = hauteurs[0] * UNITES_PAR_MM_REEL - h_reg
        h_reg = hauteurs[0] * UNITES_PAR_MM_REEL

    balises = dessiner_cadre("bleu", 0.0, w_total, h_reg, ep, r_ext)
    x_droite = (w_total - w_contenu) / 2.0 + w_colonne
    x_carres = x_droite + blanc_droit
    y = ep + blanc + ajout / 2.0

    x = x_carres
    for chemin, n in zip(IDEOGRAMMES_D48, colonnes):
        if n:
            w_groupe = n * cote + (n - 1) * blanc
            balises.extend(dessiner_fichier(chemin, x + (w_groupe - cote) / 2.0, y, cote))
            x += w_groupe + blanc
    y += cote

    for ligne, mesure, cartouche, mention, ecart in zip(lignes, distances, cartouches, mentions, ecarts):
        y += ecart
        x_dist = x_droite - mesure["w"]
        base = y + cote if cartouche else y + (cote + mesure["h"]) / 2.0
        balises.append(dessiner_distance(mesure, "bleu", x_dist, base))
        if cartouche:
            w_c, h_c = cartouche
            b, *_ = construire_cartouche_elements(
                ligne.route, hc_cart_mm, x0=x_dist + (mesure["w"] - w_c) / 2.0,
                y0=base - mesure["h"] - 0.25 * hc_u - h_c, mode="registre",
            )  # fmt: skip
            balises.extend(b)
            if mention:
                base_m = base - mesure["h"] - 0.25 * hc_u - (h_c - hc_cart_u) / 2.0
                x_m = x_dist + (mesure["w"] + w_c) / 2.0 - mention[2]
                balises.append(ecrire_ligne(mention, x_m, base_m, STYLES_FOND["bleu"]["texte"]))
        # Carburant dans les colonnes de gauche, restauration ensuite.
        rangs = [*range(ligne.carburant), *range(colonnes[0], colonnes[0] + ligne.restauration)]
        for rang in rangs:
            x = x_carres + rang * (cote + blanc)
            balises.append(f'  <path fill="{BLANC}" stroke="none" d="{chemin_rect_arrondi(x, y, cote, cote, 0.0)}" />')
        for rang, logo in zip(rangs, ligne.logos):
            x = x_carres + rang * (cote + blanc) + 0.06 * cote
            balises.append(inserer_logo(logo, x, y + 0.06 * cote, 0.88 * cote))
        y += cote

    larg_mm = w_total / UNITES_PAR_MM_REEL
    haut_mm = h_reg / UNITES_PAR_MM_REEL
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": sorted(polices - {""}),
        "hb_mm": hb_mm,
        "hc_mm": [hc_mm],
        "dimensions_panneaux_mm": dimensions_panneaux([(w_total, h_reg)]),
    }
    return assembler_svg(larg_mm, haut_mm, balises), meta
