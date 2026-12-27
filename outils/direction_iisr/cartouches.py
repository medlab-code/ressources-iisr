# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Cartouches d'identification de route E41 à E47, seuls ou en encart."""

from __future__ import annotations

import re

from .constantes import BLANC, CONTOUR, CYAN, JAUNE, NOIR, ROUGE, UNITES_PAR_MM_REEL, VERT
from .symboles import dessiner_symbole
from .texte import vectoriser_ligne
from .trace import assembler_svg, chemin_rect_arrondi

# Types de cartouches (Arrêté du 24/11/1967, art. 5-7 § B, p. 47 ; annexe panneaux p. 38).
STYLES_CARTOUCHE: dict[str, dict[str, object]] = {
    "E41": {"fond": VERT, "texte": BLANC, "listel": None, "police": "L2", "est_fonce": True},
    "E42": {"fond": ROUGE, "texte": BLANC, "listel": None, "police": "L2", "est_fonce": True},
    "E43": {"fond": JAUNE, "texte": NOIR, "listel": None, "police": "L1", "est_fonce": False},
    "E44": {"fond": BLANC, "texte": NOIR, "listel": CONTOUR, "police": "L1", "est_fonce": False},
    "E45": {"fond": VERT, "texte": BLANC, "listel": None, "police": "L2", "est_fonce": True},
    "E46": {"fond": BLANC, "texte": NOIR, "listel": CONTOUR, "police": "L4-clair", "est_fonce": False},
    "E47": {"fond": CYAN, "texte": BLANC, "listel": None, "police": "L2", "est_fonce": True},
}

PREFIXE_VERS_CARTOUCHE: dict[str, str] = {
    "E": "E41",
    "A": "E42",
    "N": "E42",
    "T": "E42",
    "D": "E43",
    "C": "E44",
    "V": "E44",
    "R": "E44",
    "F": "E45",
    "M": "E47",
}

CARTOUCHE_ROCADE_RE = re.compile(r"^\{SU4\}\s*(.*)$", re.IGNORECASE)


def detecter_type_cartouche(numero: str, force: str | None = None) -> str:
    """Détermine le code E41–E47 à partir du numéro de route (ex. « D 974 » → « E43 »)."""
    if force:
        code = force.upper()
        if code not in STYLES_CARTOUCHE:
            raise ValueError(f"Type de cartouche non pris en charge : {force!r}")
        return code
    nettoye = numero.strip().upper()
    if not nettoye:
        raise ValueError("Numéro de route vide.")
    if CARTOUCHE_ROCADE_RE.match(nettoye):
        return "E46"
    if nettoye[0] in PREFIXE_VERS_CARTOUCHE:
        return PREFIXE_VERS_CARTOUCHE[nettoye[0]]
    raise ValueError(f"Impossible de déduire le type de cartouche pour {numero!r} ; préciser --type.")


def construire_cartouche_elements(
    numero: str,
    hc_mm: float,
    x0: float = 0.0,
    y0: float = 0.0,
    type_force: str | None = None,
    mode: str = "pose",
    fond_parent: str | None = None,
    echelle_texte: float = 1.0,
) -> tuple[list[str], float, float, str, str]:
    """Construit un cartouche E41–E47 ; retourne (balises, w, h, code, police).

    Modes : `pose` (au-dessus d'un panneau), `encart` (dans une mention) ou `registre` (encart du registre
    de tête d'un D31 : angles droits, sans contour, texte de hauteur Hc).
    """
    code = detecter_type_cartouche(numero, type_force)
    style = STYLES_CARTOUCHE[code]
    police = str(style["police"])
    fond_hex = str(style["fond"])
    texte_hex = str(style["texte"])
    listel_hex = style["listel"]

    hc_u = hc_mm * UNITES_PAR_MM_REEL
    h_txt = hc_u * echelle_texte
    if mode == "pose":
        h = 1.60 * hc_u
        marge_h = 0.35 * hc_u
        w_min = 3.10 * hc_u
        r_haut = 0.25 * hc_u
        r_bas = 0.0
    elif mode == "registre":
        h = 1.50 * hc_u
        marge_h = 0.25 * hc_u
        w_min = 0.0
        r_haut = 0.0
        r_bas = 0.0
    else:
        h = 1.32 * hc_u
        marge_h = 0.26 * hc_u
        w_min = 2.40 * hc_u
        r_haut = 0.18 * hc_u
        r_bas = 0.18 * hc_u

    rocade = CARTOUCHE_ROCADE_RE.match(numero.strip()) if code == "E46" else None
    if code == "E46" and rocade is None:
        raise ValueError("Un cartouche E46 s'écrit « {SU4} » ou « {SU4} dénomination ».")
    jetons = [j for j in numero.strip().split() if j]
    if rocade:  # symbole de rocade, puis dénomination éventuelle d'un seul tenant
        jetons = [rocade.group(1)] if rocade.group(1) else []
        police = police if jetons else ""
        h_txt = 0.525 * h  # proportions de l'exemple « périphérique » (IISR-5, annexe 24, p. 109)
    gap_jeton = 0.45 * h_txt
    pieces: list[tuple[str, float, float]] = []
    h_symbole = 0.76 * h if rocade else 0.0
    larg_txt = h_symbole + (0.60 * h_txt if rocade and jetons else 0.0)
    for idx, jeton in enumerate(jetons):
        d_j, (jmin, _, jmax, _), _ = vectoriser_ligne(police, jeton, h_txt)
        jw = jmax - jmin
        if idx > 0:
            larg_txt += gap_jeton
        pieces.append((d_j, larg_txt - jmin, jw))
        larg_txt += jw
    w = max(w_min, larg_txt + 2.0 * marge_h)

    balises: list[str] = []
    if mode == "encart" and fond_parent is not None and fond_hex == fond_parent:
        ep = max(0.06 * hc_u, 18.0)
        balises.append(
            f'  <path fill="{BLANC}" stroke="none" d="{chemin_rect_arrondi(x0, y0, w, h, r_haut, r_haut, r_bas, r_bas)}" />'
        )
        ri_h = max(r_haut - ep, 0.0)
        ri_b = max(r_bas - ep, 0.0)
        balises.append(
            f'  <path fill="{fond_hex}" stroke="none" '
            f'd="{chemin_rect_arrondi(x0 + ep, y0 + ep, w - 2 * ep, h - 2 * ep, ri_h, ri_h, ri_b, ri_b)}" />'
        )
    elif listel_hex is not None:
        ep = max(0.03 * hc_u, 16.0)
        balises.append(
            f'  <path fill="{listel_hex}" stroke="none" d="{chemin_rect_arrondi(x0, y0, w, h, r_haut, r_haut, r_bas, r_bas)}" />'
        )
        ri_h = max(r_haut - ep, 0.0)
        ri_b = max(r_bas - ep, 0.0)
        balises.append(
            f'  <path fill="{fond_hex}" stroke="none" '
            f'd="{chemin_rect_arrondi(x0 + ep, y0 + ep, w - 2 * ep, h - 2 * ep, ri_h, ri_h, ri_b, ri_b)}" />'
        )
    else:
        stroke_attr = f'stroke="{CONTOUR}" stroke-width="10"' if mode == "pose" else 'stroke="none"'
        balises.append(
            f'  <path fill="{fond_hex}" {stroke_attr} '
            f'd="{chemin_rect_arrondi(x0, y0, w, h, r_haut, r_haut, r_bas, r_bas)}" />'
        )

    # Centrage optique horizontal sur la boîte englobante et vertical sur la capitale.
    x_depart = x0 + (w - larg_txt) / 2.0
    ty = y0 + (h + h_txt) / 2.0
    if rocade:
        balises.extend(dessiner_symbole("SU4", x_depart, y0 + (h - h_symbole) / 2.0, h_symbole))
    for d_j, dx_j, _ in pieces:
        balises.append(
            f'  <path fill="{texte_hex}" stroke="none" transform="translate({x_depart + dx_j:.1f},{ty:.1f})" d="{d_j}" />'
        )
    return balises, w, h, code, police


def generer_cartouche(numero: str, hc_mm: float = 100.0, type_force: str | None = None) -> tuple[str, dict]:
    """Génère un cartouche autonome E41–E47 à l'échelle 1:5 Cerema."""
    balises, w_u, h_u, code, police = construire_cartouche_elements(
        numero, hc_mm, x0=0.0, y0=0.0, type_force=type_force, mode="pose"
    )
    larg_mm = w_u / UNITES_PAR_MM_REEL
    haut_mm = h_u / UNITES_PAR_MM_REEL
    svg = assembler_svg(larg_mm, haut_mm, balises)
    meta = {
        "type_iisr": code,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": [police] if police else [],
        "hc_mm": hc_mm,
    }
    return svg, meta


def ordonner_cartouches(cartouches: list[str]) -> list[tuple[str, str]]:
    """Place toujours le cartouche européen E41 à gauche (IISR-5, art. 99-4, p. 80)."""
    paires = [(num, detecter_type_cartouche(num)) for num in cartouches]
    paires.sort(key=lambda item: (0 if item[1] == "E41" else 1))
    return paires


def refuser_cartouche_rocade(famille: str, cartouches: list[str]) -> None:
    """Le cartouche E46 n'est pas admis au-dessus des panneaux D21 et D43 (IISR-5, art. 99-4)."""
    if any(detecter_type_cartouche(c) == "E46" for c in cartouches):
        raise ValueError(f"Cartouche E46 non admis sur un panneau {famille} (IISR-5, art. 99-4).")


def dessiner_rangee_cartouches(
    cartouches: list[str],
    hc_cart_mm: float,
    centre_x: float,
    y_haut: float,
) -> tuple[list[str], float, float, set[str]]:
    """Centre une rangée de cartouches E40 sur `centre_x`."""
    if not cartouches:
        return [], 0.0, 0.0, set()
    paires = ordonner_cartouches(cartouches)
    hc_u = hc_cart_mm * UNITES_PAR_MM_REEL
    gap = 0.35 * hc_u

    mesures: list[tuple[str, str, float, float]] = []
    polices: set[str] = set()
    for num, code in paires:
        _, w_c, h_c, _, p_c = construire_cartouche_elements(num, hc_cart_mm, type_force=code, mode="pose")
        mesures.append((num, code, w_c, h_c))
        polices.update({p_c} - {""})

    larg_tot = sum(m[2] for m in mesures) + gap * (len(mesures) - 1)
    haut_max = max(m[3] for m in mesures)
    x_cur = centre_x - larg_tot / 2.0
    balises: list[str] = []
    for num, code, w_c, _ in mesures:
        b_c, _, _, _, _ = construire_cartouche_elements(num, hc_cart_mm, x0=x_cur, y0=y_haut, type_force=code, mode="pose")
        balises.extend(b_c)
        x_cur += w_c + gap
    return balises, larg_tot, haut_max, polices
