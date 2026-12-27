# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Panneaux de position à pointe de flèche D21a et D21b."""

from __future__ import annotations

from dataclasses import dataclass
import math
import re

from .cartouches import dessiner_rangee_cartouches, refuser_cartouche_rocade
from .constantes import CONTOUR, ORDRE_COULEURS, STYLES_FOND, UNITES_PAR_MM_REEL
from .dimensions import dimensions_panneaux, hc_pour_fond, normaliser_panneaux
from .mentions import dessiner_ligne_mention, mesurer_mention, parser_mention
from .trace import assembler_svg

# Lame D21 à pointe pleine : ratios relevés sur `signaux/temporaire/kd/KD21a.svg` (H = hauteur de lame).
EPAULE_D21 = 0.55  # recul de l'épaule par rapport à l'extrémité de la lame
SOMMET_EXT_D21 = 0.70  # avancée du sommet virtuel extérieur depuis l'épaule
SOMMET_INT_D21 = 0.35  # avancée du sommet vif intérieur depuis l'épaule


def chemins_lame_d21(
    x0: float,
    y0: float,
    w: float,
    h: float,
    sens: str,
    r_talon: float,
    ep: float,
) -> tuple[str, str]:
    """Contour extérieur (listel) et fond intérieur d'une lame D21 à pointe pleine (cf. KD21a)."""
    cy = y0 + h / 2.0
    y_b = y0 + h
    x_sh = x0 + w - EPAULE_D21 * h  # épaule, commune aux deux contours

    # Direction du bord oblique extérieur, de l'épaule vers le sommet virtuel.
    lg = math.hypot(SOMMET_EXT_D21, 0.50)
    ux, uy = SOMMET_EXT_D21 / lg, 0.50 / lg
    x_som = x_sh + SOMMET_EXT_D21 * h
    theta = math.atan2(0.50, SOMMET_EXT_D21)  # inclinaison du bord sur l'horizontale
    r_p = 0.208 * h
    d_p = r_p / math.tan(theta)  # longueur de tangence depuis le sommet
    r_sh = 0.08 * h
    d_sh = r_sh * math.tan(theta / 2.0)

    def mx(x: float) -> str:
        return f"{x if sens == 'droite' else 2.0 * x0 + w - x:.1f}"

    sweep = "1" if sens == "droite" else "0"

    def arc(r: float, ex: float, ey: float) -> str:
        if r <= 0.1:
            return f"L {mx(ex)},{ey:.1f}"
        return f"A {r:.1f},{r:.1f} 0 0 {sweep} {mx(ex)},{ey:.1f}"

    def talon(x_g: float, y_h: float, y_bas: float, r: float) -> list[str]:
        return [
            f"L {mx(x_g + r)},{y_bas:.1f}",
            arc(r, x_g, y_bas - r),
            f"L {mx(x_g)},{y_h + r:.1f}",
            arc(r, x_g + r, y_h),
            "Z",
        ]

    exterieur = [
        f"M {mx(x0 + r_talon)},{y0:.1f}",
        f"L {mx(x_sh - d_sh)},{y0:.1f}",
        arc(r_sh, x_sh + d_sh * ux, y0 + d_sh * uy),
        f"L {mx(x_som - d_p * ux)},{cy - d_p * uy:.1f}",
        arc(r_p, x_som - d_p * ux, cy + d_p * uy),
        f"L {mx(x_sh + d_sh * ux)},{y_b - d_sh * uy:.1f}",
        arc(r_sh, x_sh - d_sh, y_b),
        *talon(x0, y0, y_b, r_talon),
    ]
    r_int = max(r_talon - ep, 0.0)
    interieur = [
        f"M {mx(x0 + ep + r_int)},{y0 + ep:.1f}",
        f"L {mx(x_sh)},{y0 + ep:.1f}",
        f"L {mx(x_sh + SOMMET_INT_D21 * h)},{cy:.1f}",
        f"L {mx(x_sh)},{y_b - ep:.1f}",
        *talon(x0 + ep, y0 + ep, y_b - ep, r_int),
    ]
    return " ".join(exterieur), " ".join(interieur)


@dataclass
class LameD21:
    fond: str
    mentions: list[str]


def verifier_ordre_distances(lame: LameD21) -> None:
    """Refuse des distances qui ne décroissent pas de haut en bas (IISR-5, art. 81-1 § C, p. 44)."""
    precedente: tuple[float, str] | None = None
    for brut in lame.mentions:
        distance = parser_mention(brut).distance
        if distance is None:
            continue
        m = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*(km|m)?", distance, re.I)
        km = float(m.group(1).replace(",", ".")) / (1000.0 if (m.group(2) or "").lower() == "m" else 1.0)
        if precedente is not None and km > precedente[0]:
            raise ValueError(
                f"Fond {lame.fond} : distances non décroissantes de haut en bas "
                f"({precedente[1]} puis {distance}) ; IISR-5, art. 81-1 § C."
            )
        precedente = (km, distance)


def generer_d21_ensemble(
    lames: list[LameD21],
    sens: str = "droite",
    hb_mm: float = 100.0,
    cartouches: list[str] | None = None,
    conserver_ordre: bool = False,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère une lame D21a/D21b ou un ensemble vertical de lames alignées."""
    if not lames:
        raise ValueError("Au moins une lame D21 est requise.")
    if sens not in ("droite", "gauche"):
        raise ValueError(f"Sens invalide : {sens!r}")

    lames_triees = list(lames) if conserver_ordre else sorted(lames, key=lambda l: ORDRE_COULEURS[l.fond])
    cartouches = cartouches or []
    refuser_cartouche_rocade("D21", cartouches)

    # Préparation et mesure de chaque lame (avec son Hc propre selon son fond).
    infos_lames: list[dict] = []
    polices: set[str] = set()
    a_distance = False
    hc_max_mm = max(hc_pour_fond(hb_mm, l.fond) for l in lames_triees)
    hc_ref_u = hc_max_mm * UNITES_PAR_MM_REEL

    for lame in lames_triees:
        hc_mm = hc_pour_fond(hb_mm, lame.fond)
        hc_u = hc_mm * UNITES_PAR_MM_REEL
        ep_listel = 0.125 * hc_u
        marge_h = 0.50 * hc_u
        marge_v = 0.55 * hc_u
        interligne = 0.50 * hc_u
        verifier_ordre_distances(lame)

        lignes_data = []
        w_gauche_max = 0.0
        w_dist_max = 0.0
        h_bloc = 0.0
        for i, m_brut in enumerate(lame.mentions):
            spec = parser_mention(m_brut)
            wg, hv, _, data = mesurer_mention(spec, lame.fond, hc_mm)
            lignes_data.append((wg, hv, data))
            w_gauche_max = max(w_gauche_max, wg)
            polices.update(data["polices"])
            if data["info_dist"]:
                a_distance = True
                w_dist_max = max(w_dist_max, float(data["info_dist"][2]))
            h_bloc += hv + (interligne if i > 0 else 0.0)

        h_lame = 2.0 * ep_listel + 2.0 * marge_v + h_bloc
        gap_dist = 2.00 * hc_u if w_dist_max > 0 else 0.0
        contenu = w_gauche_max + gap_dist + w_dist_max
        w_sans_pointe = ep_listel + 2.0 * marge_h + contenu
        w_min = w_sans_pointe + EPAULE_D21 * h_lame
        infos_lames.append(
            {
                "lame": lame,
                "hc_mm": hc_mm,
                "hc_u": hc_u,
                "ep_listel": ep_listel,
                "marge_h": marge_h,
                "interligne": interligne,
                "lignes": lignes_data,
                "h_lame": h_lame,
                "h_bloc": h_bloc,
                "w_sans_pointe": w_sans_pointe,
                "w_min": w_min,
            }
        )

    w_carts = 0.0
    if cartouches:
        _, w_carts, _, _ = dessiner_rangee_cartouches(cartouches, hc_max_mm * 0.85, 0.0, 0.0)

    if not ajuste:

        def largeur_pour(hauteurs: list[float]) -> float:
            reculs = [EPAULE_D21 * h * UNITES_PAR_MM_REEL for h in hauteurs]
            largeurs = [i["w_sans_pointe"] + r for i, r in zip(infos_lames, reculs)]
            if cartouches:
                largeurs.append(w_carts + max(reculs))
            return max(largeurs) / UNITES_PAR_MM_REEL

        longueur, hauteurs = normaliser_panneaux(
            [i["h_lame"] / UNITES_PAR_MM_REEL for i in infos_lames], largeur_pour, a_pointe=True
        )
        for info, hauteur in zip(infos_lames, hauteurs):
            info["h_lame"] = hauteur * UNITES_PAR_MM_REEL

    # Longueur commune : talons et pointes alignés ; les épaules dépendent de la hauteur de chaque lame.
    w_total = max(i["w_min"] for i in infos_lames) if ajuste else longueur * UNITES_PAR_MM_REEL
    recul_max = EPAULE_D21 * max(i["h_lame"] for i in infos_lames)
    if ajuste and cartouches and w_carts > w_total - recul_max:
        w_total = w_carts + recul_max

    # Calcul de la hauteur totale avec cartouche(s) éventuels au-dessus.
    balises_cart: list[str] = []
    h_cart = 0.0
    gap_cart = 0.28 * hc_ref_u if cartouches else 0.0
    if cartouches:
        # Cartouches centrés sur la partie rectangulaire commune à toutes les lames.
        centre = (w_total - recul_max) / 2.0
        balises_cart, _, h_cart, p_cart = dessiner_rangee_cartouches(
            cartouches, hc_max_mm * 0.85, centre if sens == "droite" else recul_max + centre, 0.0
        )
        polices.update(p_cart)

    inter_lames = 0.35 * hc_ref_u
    y_cur = h_cart + gap_cart
    balises: list[str] = [*balises_cart]

    for idx, info in enumerate(infos_lames):
        if idx > 0:
            y_cur += inter_lames
        lame = info["lame"]
        style = STYLES_FOND[lame.fond]
        hc_u = float(info["hc_u"])
        ep = float(info["ep_listel"])
        h_lame = float(info["h_lame"])
        d_ext, d_int = chemins_lame_d21(0.0, y_cur, w_total, h_lame, sens, 0.34 * hc_u, ep)
        balises.append(f'  <path fill="{style["listel"]}" stroke="{CONTOUR}" stroke-width="10" d="{d_ext}" />')
        balises.append(f'  <path fill="{style["fond"]}" stroke="none" d="{d_int}" />')

        marge_h = float(info["marge_h"])
        recul = EPAULE_D21 * h_lame  # distance de l'épaule à l'extrémité de la pointe

        y_ligne = y_cur + (h_lame - float(info["h_bloc"])) / 2.0
        for wg, hv, data in info["lignes"]:
            w_dist = float(data["info_dist"][2]) if data["info_dist"] else 0.0
            if sens == "droite":
                x_texte = ep + marge_h
                x_dist_d = w_total - recul - 0.50 * hc_u
            else:
                # Pointe à gauche : distance côté pointe, mentions alignées à droite contre le talon.
                x_texte = w_total - ep - marge_h - wg
                x_dist_d = recul + 0.50 * hc_u + w_dist
            cy_ligne = y_ligne + hv / 2.0
            balises.extend(dessiner_ligne_mention(data, lame.fond, x_texte, x_dist_d, cy_ligne))
            y_ligne += hv + float(info["interligne"])

        y_cur += h_lame

    larg_mm = w_total / UNITES_PAR_MM_REEL
    haut_mm = y_cur / UNITES_PAR_MM_REEL
    svg = assembler_svg(larg_mm, haut_mm, balises)
    type_iisr = "D21a" if a_distance else "D21b"
    if len(lames_triees) > 1:
        type_iisr = f"Ensemble {type_iisr}"
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": sorted(polices),
        "hb_mm": hb_mm,
        "hc_mm": sorted({i["hc_mm"] for i in infos_lames}),
        "dimensions_panneaux_mm": dimensions_panneaux([(w_total, i["h_lame"]) for i in infos_lames]),
    }
    return svg, meta
