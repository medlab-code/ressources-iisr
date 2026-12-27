# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Panneaux de présignalisation courante D43."""

from __future__ import annotations

from dataclasses import dataclass

from .cartouches import dessiner_rangee_cartouches, refuser_cartouche_rocade
from .constantes import BLANC, CONTOUR, STYLES_FOND, UNITES_PAR_MM_REEL
from .dimensions import dimensions_panneaux, hc_pour_fond, normaliser_panneaux
from .mentions import dessiner_ligne_mention, mesurer_mention, parser_mention
from .trace import assembler_svg, chemin_rect_arrondi


def chemin_fleche_d43(x: float, y: float, hc_u: float, direction: str, fill: str) -> tuple[str, float, float]:
    """Construit la flèche normalisée D43 (ratios mesurés sur `D43a.svg`)."""
    if direction == "haut":
        pts = [
            (0.50, 2.00),
            (0.50, 0.95),
            (0.00, 1.45),
            (0.00, 0.75),
            (0.75, 0.00),
            (1.50, 0.75),
            (1.50, 1.45),
            (1.00, 0.95),
            (1.00, 2.00),
        ]
        w_u, h_u = 1.50 * hc_u, 2.00 * hc_u
    elif direction == "droite":
        base = [
            (0.50, 2.00),
            (0.50, 0.95),
            (0.00, 1.45),
            (0.00, 0.75),
            (0.75, 0.00),
            (1.50, 0.75),
            (1.50, 1.45),
            (1.00, 0.95),
            (1.00, 2.00),
        ]
        # Rotation +90° horaire : (u, v) -> (2 - v, u).
        pts = [(2.00 - v, u) for u, v in base]
        w_u, h_u = 2.00 * hc_u, 1.50 * hc_u
    elif direction == "gauche":
        base = [
            (0.50, 2.00),
            (0.50, 0.95),
            (0.00, 1.45),
            (0.00, 0.75),
            (0.75, 0.00),
            (1.50, 0.75),
            (1.50, 1.45),
            (1.00, 0.95),
            (1.00, 2.00),
        ]
        # Rotation -90° anti-horaire : (u, v) -> (v, 1.5 - u).
        pts = [(v, 1.50 - u) for u, v in base]
        w_u, h_u = 2.00 * hc_u, 1.50 * hc_u
    elif direction in ("haut-droite", "haut-gauche"):
        pts_hd = [
            (0.000, 1.238),
            (0.743, 0.496),
            (0.035, 0.496),
            (0.531, 0.000),
            (1.591, 0.000),
            (1.591, 1.059),
            (1.095, 1.555),
            (1.095, 0.848),
            (0.353, 1.591),
        ]
        pts = pts_hd if direction == "haut-droite" else [(1.591 - u, v) for u, v in pts_hd]
        w_u, h_u = 1.591 * hc_u, 1.591 * hc_u
    else:
        raise ValueError(f"Direction de flèche D43 inconnue : {direction!r}")

    cmds = [f"{'M' if i == 0 else 'L'} {x + u * hc_u:.1f},{y + v * hc_u:.1f}" for i, (u, v) in enumerate(pts)]
    cmds.append("Z")
    return f'  <path fill="{fill}" stroke="none" d="{" ".join(cmds)}" />', w_u, h_u


@dataclass
class RegistreD43:
    fond: str
    direction: str
    mentions: list[str]


def generer_d43(
    registres: list[RegistreD43],
    hb_mm: float = 100.0,
    cartouches: list[str] | None = None,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau ou ensemble rectangulaire de présignalisation courante D43."""
    if not registres:
        raise ValueError("Au moins un registre D43 est requis.")
    cartouches = cartouches or []
    refuser_cartouche_rocade("D43", cartouches)

    hc_max_mm = max(hc_pour_fond(hb_mm, r.fond) for r in registres)
    hc_ref_u = hc_max_mm * UNITES_PAR_MM_REEL
    polices: set[str] = set()
    infos: list[dict] = []

    for reg in registres:
        hc_mm = hc_pour_fond(hb_mm, reg.fond)
        hc_u = hc_mm * UNITES_PAR_MM_REEL
        ep = 0.125 * hc_u
        marge_h = 0.50 * hc_u
        marge_v = 0.50 * hc_u
        interligne = 0.50 * hc_u
        gap_fleche = 1.00 * hc_u

        _, fw, fh = chemin_fleche_d43(0.0, 0.0, hc_u, reg.direction, BLANC)
        lignes_data = []
        w_txt_max = 0.0
        h_bloc = 0.0
        for i, m_brut in enumerate(reg.mentions):
            spec = parser_mention(m_brut)
            wg, hv, _, data = mesurer_mention(spec, reg.fond, hc_mm)
            lignes_data.append((wg, hv, data))
            w_txt_max = max(w_txt_max, wg)
            polices.update(data["polices"])
            h_bloc += hv + (interligne if i > 0 else 0.0)

        h_reg = 2.0 * ep + 2.0 * marge_v + max(h_bloc, fh)
        w_min = 2.0 * ep + 2.0 * marge_h + fw + gap_fleche + w_txt_max
        infos.append(
            {
                "reg": reg,
                "hc_mm": hc_mm,
                "hc_u": hc_u,
                "ep": ep,
                "marge_h": marge_h,
                "interligne": interligne,
                "fw": fw,
                "fh": fh,
                "lignes": lignes_data,
                "h_bloc": h_bloc,
                "h_reg": h_reg,
                "w_min": w_min,
            }
        )

    w_total = max(i["w_min"] for i in infos)
    if cartouches:
        _, w_carts, _, _ = dessiner_rangee_cartouches(cartouches, hc_max_mm * 0.85, 0.0, 0.0)
        w_total = max(w_total, w_carts)
    if not ajuste:
        longueur, hauteurs = normaliser_panneaux(
            [i["h_reg"] / UNITES_PAR_MM_REEL for i in infos], lambda _: w_total / UNITES_PAR_MM_REEL
        )
        w_total = longueur * UNITES_PAR_MM_REEL
        for info, hauteur in zip(infos, hauteurs):
            info["h_reg"] = hauteur * UNITES_PAR_MM_REEL

    balises_cart: list[str] = []
    h_cart = 0.0
    gap_cart = 0.28 * hc_ref_u if cartouches else 0.0
    if cartouches:
        balises_cart, _, h_cart, p_cart = dessiner_rangee_cartouches(
            cartouches, hc_max_mm * 0.85, w_total / 2.0, 0.0
        )
        polices.update(p_cart)

    balises: list[str] = [*balises_cart]
    y_cur = h_cart + gap_cart

    for idx, info in enumerate(infos):
        reg = info["reg"]
        if idx > 0:
            dir_prec = infos[idx - 1]["reg"].direction
            y_cur += (0.38 if dir_prec == reg.direction else 0.65) * hc_ref_u

        style = STYLES_FOND[reg.fond]
        hc_u = float(info["hc_u"])
        ep = float(info["ep"])
        h_reg = float(info["h_reg"])
        r_ext = 0.34 * hc_u
        r_int = max(r_ext - ep, 0.0)

        balises.append(
            f'  <path fill="{style["listel"]}" stroke="{CONTOUR}" stroke-width="10" '
            f'd="{chemin_rect_arrondi(0.0, y_cur, w_total, h_reg, r_ext)}" />'
        )
        balises.append(
            f'  <path fill="{style["fond"]}" stroke="none" '
            f'd="{chemin_rect_arrondi(ep, y_cur + ep, w_total - 2 * ep, h_reg - 2 * ep, r_int)}" />'
        )

        fw = float(info["fw"])
        fh = float(info["fh"])
        marge_h = float(info["marge_h"])
        fleche_a_droite = reg.direction in ("haut", "droite", "haut-droite")

        x_fleche = w_total - ep - marge_h - fw if fleche_a_droite else ep + marge_h

        y_fleche = y_cur + (h_reg - fh) / 2.0
        b_fl, _, _ = chemin_fleche_d43(x_fleche, y_fleche, hc_u, reg.direction, str(style["texte"]))
        balises.append(b_fl)

        y_ligne = y_cur + (h_reg - float(info["h_bloc"])) / 2.0
        for wg, hv, data in info["lignes"]:
            # Flèche à droite : texte aligné à gauche ; flèche à gauche : texte aligné à droite.
            x_texte = ep + marge_h if fleche_a_droite else w_total - ep - marge_h - wg
            balises.extend(dessiner_ligne_mention(data, reg.fond, x_texte, None, y_ligne + hv / 2.0))
            y_ligne += hv + float(info["interligne"])

        y_cur += h_reg

    larg_mm = w_total / UNITES_PAR_MM_REEL
    haut_mm = y_cur / UNITES_PAR_MM_REEL
    svg = assembler_svg(larg_mm, haut_mm, balises)
    meta = {
        "type_iisr": "D43",
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": sorted(polices),
        "hb_mm": hb_mm,
        "hc_mm": sorted({i["hc_mm"] for i in infos}),
        "dimensions_panneaux_mm": dimensions_panneaux([(w_total, i["h_reg"]) for i in infos]),
    }
    return svg, meta
