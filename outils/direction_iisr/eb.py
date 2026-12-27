# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Panneaux d'entrée et de sortie d'agglomération EB10 et EB20."""

from __future__ import annotations

import re

from .cartouches import dessiner_rangee_cartouches, detecter_type_cartouche
from .constantes import BLANC, CONTOUR, NOIR, ROUGE, UNITES_PAR_MM_REEL
from .dimensions import dimensions_panneaux, gamme_inferieure, hc_pour_fond, normaliser_panneaux
from .texte import vectoriser_ligne
from .trace import assembler_svg, barre_de_sortie, chemin_rect_arrondi

CARTOUCHES_EB = ("E42", "E43", "E44", "E47")
COMMUNE_EB_RE = re.compile(r"(de la |de l['’]|des |du |de |d['’])(\S.*)")


class TailleInsuffisante(ValueError):
    """La composition d'un panneau ne tient pas dans la taille imposée."""


def generer_eb(
    type_iisr: str,
    nom: str,
    hb_mm: float = 100.0,
    cartouche: str | None = None,
    commune: str | None = None,
    abrege: bool = False,
    ajuste: bool = False,
    taille_mm: tuple[float, float] | None = None,
) -> tuple[str, dict]:
    """Génère un panneau d'entrée EB10 ou de sortie EB20 d'agglomération.

    `commune` s'écrit avec sa préposition en minuscules (« de SAINT-AUBIN »). `abrege` met « c^ne de » sur la
    même ligne que le nom. `ajuste` garde les dimensions exactes de la composition, hors tableau de l'IISR.
    `taille_mm` (longueur, hauteur) impose les dimensions du panneau et l'emporte sur `ajuste`.
    """
    if not nom.strip():
        raise ValueError(f"Un {type_iisr} porte le nom de l'agglomération.")
    if cartouche is not None and detecter_type_cartouche(cartouche) not in CARTOUCHES_EB:
        raise ValueError(f"Cartouche {cartouche!r} non admis sur un {type_iisr} ({', '.join(CARTOUCHES_EB)} ; IISR-5, art. 99-2).")
    if abrege and commune is None:
        raise ValueError("L'abréviation « c^ne » suppose une commune (--commune).")

    hc_mm = hc_pour_fond(hb_mm, "blanc")
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    petit_u = gamme_inferieure(gamme_inferieure(hc_mm)) * UNITES_PAR_MM_REEL
    polices = {"L1"}

    # Lignes : (écart au-dessus, hauteur, [(police, texte)]) ; proportions relevées sur `EB10.svg`.
    lignes: list[tuple[float, float, list[tuple[str, str]]]] = [(0.0, hc_u, [("L1", nom.strip())])]
    if commune is not None:
        trouve = COMMUNE_EB_RE.fullmatch(commune.strip())
        if trouve is None:
            raise ValueError("La commune s'écrit avec sa préposition en minuscules : « de SAINT-AUBIN », « d'ARCEAU »…")
        preposition, nom_commune = trouve[1].strip(), trouve[2]
        polices.add("L4-clair")
        if abrege:
            lignes.append((0.48 * hc_u, petit_u, [("L4-clair", f"c^ne {preposition}"), ("L1", nom_commune)]))
        else:
            lignes.append((0.36 * hc_u, petit_u, [("L4-clair", f"commune {preposition}")]))
            lignes.append((0.31 * hc_u, petit_u, [("L1", nom_commune)]))
    composees = []
    for ecart, hauteur, morceaux in lignes:
        traces, x = [], 0.0
        for cle, texte in morceaux:
            d, (xmin, _, xmax, _), _ = vectoriser_ligne(cle, texte, hauteur)
            if traces:
                x += (0.20 if morceaux[0][1][-1] in "'’" else 0.75) * hauteur
            traces.append((d, x - xmin))
            x += xmax - xmin
        composees.append((ecart, hauteur, x, traces))

    # Cadre : liseré blanc et bordure rouge (EB10) ou listel noir jusqu'au bord (EB20).
    entree = type_iisr == "EB10"
    lisere, bord = (0.126 * hc_u, 0.333 * hc_u) if entree else (0.0, 0.16 * hc_u)
    marge_v, marge_l = (0.48 * hc_u, 0.48 * hc_u) if entree else (0.42 * hc_u, 0.80 * hc_u)
    cadre = lisere + bord
    h_texte = sum(c[0] + c[1] for c in composees)
    w = max(c[2] for c in composees) + 2.0 * (marge_l + cadre)
    h = h_texte + 2.0 * (marge_v + cadre)
    if taille_mm is not None:
        larg_t, haut_t = taille_mm
        if w / UNITES_PAR_MM_REEL > larg_t + 0.01 or h / UNITES_PAR_MM_REEL > haut_t + 0.01:
            raise TailleInsuffisante(
                f"Taille {larg_t:g} x {haut_t:g} mm trop petite pour ce {type_iisr} : il faut au moins "
                f"{w / UNITES_PAR_MM_REEL:.0f} x {h / UNITES_PAR_MM_REEL:.0f} mm avec Hb = {hb_mm:g} mm."
            )
        w, h = larg_t * UNITES_PAR_MM_REEL, haut_t * UNITES_PAR_MM_REEL
    elif not ajuste:
        longueur, hauteurs = normaliser_panneaux([h / UNITES_PAR_MM_REEL], lambda _: w / UNITES_PAR_MM_REEL)
        w, h = longueur * UNITES_PAR_MM_REEL, hauteurs[0] * UNITES_PAR_MM_REEL

    balises: list[str] = []
    x_p, y_p, w_total = 0.0, 0.0, w
    if cartouche is not None:
        _, w_cart, _, _ = dessiner_rangee_cartouches([cartouche], hc_mm, 0.0, 0.0)
        w_total = max(w, w_cart)
        x_p = (w_total - w) / 2.0
        balises, _, h_cart, p_cart = dessiner_rangee_cartouches([cartouche], hc_mm, w_total / 2.0, 0.0)
        polices |= p_cart
        y_p = h_cart + 0.02 * hc_u

    def cadre_plein(retrait: float, rayon: float, couleur: str, contour: str = 'stroke="none"') -> str:
        d = chemin_rect_arrondi(x_p + retrait, y_p + retrait, w - 2.0 * retrait, h - 2.0 * retrait, rayon)
        return f'  <path fill="{couleur}" {contour} d="{d}" />'

    filet = f'stroke="{CONTOUR}" stroke-width="10"'
    if entree:
        balises.append(cadre_plein(0.0, 0.40 * hc_u, BLANC, filet))
        balises.append(cadre_plein(lisere, 0.28 * hc_u, ROUGE))
        balises.append(cadre_plein(cadre, 0.0, BLANC))
    else:
        balises.append(cadre_plein(0.0, 0.44 * hc_u, NOIR, filet))
        balises.append(cadre_plein(cadre, 0.28 * hc_u, BLANC))
    y = y_p + (h - h_texte) / 2.0
    for ecart, hauteur, largeur, traces in composees:
        y += ecart + hauteur
        x0 = x_p + (w - largeur) / 2.0
        for d, dx in traces:
            balises.append(f'  <path fill="{NOIR}" stroke="none" transform="translate({x0 + dx:.1f},{y:.1f})" d="{d}" />')
    if not entree:
        balises.append(
            barre_de_sortie(x_p + cadre, y_p + cadre, w - 2.0 * cadre, h - 2.0 * cadre, 0.28 * hc_u, 0.28 * hc_u)
        )

    larg_mm = w_total / UNITES_PAR_MM_REEL
    haut_mm = (y_p + h) / UNITES_PAR_MM_REEL
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": sorted(polices),
        "hb_mm": hb_mm,
        "hc_mm": [hc_mm],
        "dimensions_panneaux_mm": dimensions_panneaux([(w, h)]),
    }
    return assembler_svg(larg_mm, haut_mm, balises), meta
