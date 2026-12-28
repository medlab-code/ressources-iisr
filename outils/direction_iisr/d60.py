# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Panneaux de confirmation D61a, D61b et D62a à D62d."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import sys

from .cartouches import dessiner_rangee_cartouches, detecter_type_cartouche
from .constantes import CONTOUR, ORDRE_COULEURS, STYLES_FOND, UNITES_PAR_MM_REEL
from .d21 import LameD21, verifier_ordre_distances
from .dimensions import dimensions_panneaux, gamme_inferieure, hc_pour_fond, normaliser_panneaux
from .mentions import dessiner_ligne_mention, mesurer_mention, parser_mention
from .symboles import composer_su2
from .trace import assembler_svg, chemin_rect_arrondi

# Panneaux de confirmation (arrêté du 24/11/1967, art. 5-3 ; IISR-5, art. 83-8).
TYPES_D60: dict[str, dict] = {
    "D61a": {"fonds": ("bleu", "vert", "blanc"), "distances": True, "fleches": None, "hb": 100.0},
    "D61b": {"fonds": ("bleu",), "distances": True, "fleches": None, "hb": 200.0},
    "D62a": {"fonds": ("bleu", "vert", "blanc"), "distances": False, "fleches": None, "hb": 100.0},
    "D62b": {"fonds": ("bleu",), "distances": False, "fleches": None, "hb": 250.0},
    "D62c": {"fonds": ("bleu",), "distances": False, "fleches": "verticale", "hb": 250.0},
    "D62d": {"fonds": ("bleu",), "distances": False, "fleches": "coudee", "hb": 250.0},
}
CARTOUCHES_D60 = ("E41", "E42", "E43", "E44", "E46", "E47")
# Flèches d'affectation relevées sur `D62C.svg` et `D62D.svg` (en multiples de Hc).
FLECHE_D62C = [(1.18, 0.0), (1.21, 0.82), (0.0, 0.59), (1.5, 2.0), (3.0, 0.59), (1.79, 0.82), (1.82, 0.0)]
FLECHE_D62D = (  # pointe vers le bas à droite
    ("M", (0.401, 0.0)), ("L", (0.445, 1.224)), ("L", (1.047, 1.783)), ("L", (0.047, 2.367)),
    ("C", (0.012, 2.386), (0.0, 2.43), (0.018, 2.464)), ("C", (0.032, 2.489), (0.059, 2.503), (0.086, 2.502)),
    ("L", (2.019, 2.442)), ("C", (2.071, 2.44), (2.114, 2.398), (2.116, 2.345)), ("L", (2.176, 0.411)),
    ("C", (2.178, 0.371), (2.148, 0.338), (2.108, 0.335)), ("C", (2.08, 0.333), (2.054, 0.347), (2.041, 0.372)),
    ("L", (1.458, 1.372)), ("L", (1.095, 0.983)), ("L", (1.131, 0.0)),
)  # fmt: skip
ENTRAXE_FLECHES_D62 = 8.7  # entre axes de flèches voisines sur `D62C.svg` (en multiples de Hc)
# Largeur, hauteur et blanc au-dessus de la flèche (en multiples de Hc).
DIMENSIONS_FLECHES_D62 = {"verticale": (3.0, 2.0, 1.0), "coudee": (2.178, 2.502, 0.5)}


@dataclass
class RegistreD60:
    fond: str
    mentions: list[str]


@dataclass
class RegistrePropre:
    """Registre qui a sa propre composition : `mesurer(ep, polices)` rend ses mesures, avec `dessiner`."""

    fond: str
    mesurer: Callable[[float, set[str]], dict]


def chemin_fleche_d62(x: float, y: float, hc_u: float, sens: str) -> str:
    """Flèche d'affectation de voie dont le coin haut-gauche est en (x, y) ; `sens` : bas, gauche ou droite."""
    if sens == "bas":
        commandes = [("M" if i == 0 else "L", p) for i, p in enumerate(FLECHE_D62C)]
    else:
        commandes = list(FLECHE_D62D)

    def point(u: float, v: float) -> str:
        if sens == "gauche":
            u = DIMENSIONS_FLECHES_D62["coudee"][0] - u
        return f"{x + u * hc_u:.1f},{y + v * hc_u:.1f}"

    return " ".join(f"{cmd} {' '.join(point(*p) for p in pts)}" for cmd, *pts in commandes) + " Z"


def controler_registres(type_iisr: str, registres: list[RegistreD60], fonds: tuple[str, ...], distances: bool) -> None:
    """Vérifie les registres de mentions : fonds, mentions, nombre, distances et ordre."""
    if not registres:
        raise ValueError(f"Au moins un registre est requis pour un panneau {type_iisr}.")
    par_fond: dict[str, list[str]] = {}
    for reg in registres:
        if reg.fond not in fonds:
            raise ValueError(f"{type_iisr} : fond {reg.fond} interdit (attendu : {', '.join(fonds)}).")
        if not reg.mentions:
            raise ValueError(f"{type_iisr} : registre {reg.fond} sans mention.")
        par_fond.setdefault(reg.fond, []).extend(reg.mentions)

    total = 0
    for fond, mentions in par_fond.items():
        principales = [s for s in map(parser_mention, mentions) if not s.secondaire]
        total += len(principales)
        if len(principales) > 4:
            raise ValueError(f"{type_iisr} : plus de 4 mentions sur fond {fond} (IISR-5, art. 81-1 § C).")
        for spec in principales:
            if distances and not spec.distance:
                raise ValueError(f"{type_iisr} : distance manquante pour {spec.texte!r}.")
        if not distances and any(parser_mention(m).distance for m in mentions):
            raise ValueError(f"{type_iisr} : ce panneau ne comporte pas de distances.")
        verifier_ordre_distances(LameD21(fond, mentions))
    if total > 6:
        raise ValueError(f"{type_iisr} : plus de 6 mentions au total (IISR-5, art. 81-1 § C).")


def mesurer_registre(reg: RegistreD60, hb_mm: float, ep: float, polices: set[str]) -> dict:
    """Mesure un registre de mentions ; `ep` : épaisseur du listel, `polices` : ensemble complété."""
    hc_mm = hc_pour_fond(hb_mm, reg.fond)
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    lignes = []
    for brut in reg.mentions:
        largeur, hauteur, _, data = mesurer_mention(parser_mention(brut), reg.fond, hc_mm)
        polices.update(data["polices"])
        lignes.append((largeur, hauteur, data))
    h_bloc = sum(l[1] for l in lignes) + 0.50 * hc_u * (len(lignes) - 1)
    w_dist = max((float(l[2]["info_dist"][2]) for l in lignes if l[2]["info_dist"]), default=0.0)
    w_min = 2.0 * ep + hc_u + max(l[0] for l in lignes) + (2.0 * hc_u + w_dist if w_dist else 0.0)
    return {
        "reg": reg, "hc_mm": hc_mm, "hc_u": hc_u, "lignes": lignes, "h_bloc": h_bloc,
        "w_min": w_min, "h_reg": 2.0 * ep + hc_u + h_bloc, "ajout": 0.0,
    }  # fmt: skip


def dessiner_cadre(fond: str, y: float, w: float, h: float, ep: float, r_ext: float) -> list[str]:
    """Listel et fond d'un registre dont le bord haut est à l'ordonnée `y`."""
    style = STYLES_FOND[fond]
    return [
        f'  <path fill="{style["listel"]}" stroke="{CONTOUR}" stroke-width="10" '
        f'd="{chemin_rect_arrondi(0.0, y, w, h, r_ext)}" />',
        f'  <path fill="{style["fond"]}" stroke="none" '
        f'd="{chemin_rect_arrondi(ep, y + ep, w - 2 * ep, h - 2 * ep, r_ext - ep)}" />',
    ]


def dessiner_registre(
    info: dict, y: float, w: float, ep: float, r_ext: float, centre: bool = False, decalage: float = 0.0
) -> list[str]:
    """Dessine un registre mesuré : listel, fond et mentions, alignées à gauche (à `decalage` près) ou centrées."""
    fond, hc_u = info["reg"].fond, info["hc_u"]
    balises = dessiner_cadre(fond, y, w, info["h_reg"], ep, r_ext)
    y_ligne = y + ep + 0.50 * hc_u + info["ajout"] / 2.0
    for largeur, hauteur, data in info["lignes"]:
        x_texte = (w - largeur) / 2.0 if centre else ep + 0.50 * hc_u + decalage
        x_dist = w - ep - 0.50 * hc_u
        balises.extend(dessiner_ligne_mention(data, fond, x_texte, x_dist, y_ligne + hauteur / 2.0))
        y_ligne += hauteur + 0.50 * hc_u
    return balises


def composer_bis(mentions: list[str], hb_mm: float, ep: float, polices: set[str]) -> dict:
    """Intérieur d'un registre « Bis » : symbole SU2 puis mentions noires (D79b, D31, D41).

    Rend la largeur `w` (marges comprises), la hauteur intérieure `h`, l'abscisse `x_mentions` des mentions
    et la fonction `dessiner(x, y)` depuis le coin haut-gauche de l'intérieur.
    """
    hb_u = hb_mm * UNITES_PAR_MM_REEL
    w_su, su = composer_su2(hb_u)
    bloc = mesurer_registre(RegistreD60("jaune", mentions), hb_mm, ep, polices)
    x_mentions = 0.5 * hb_u + w_su + 1.0 * hb_u
    h = max(2.5 * hb_u, bloc["h_bloc"]) + 1.0 * hb_u
    w = x_mentions + max(l[0] for l in bloc["lignes"]) + 0.5 * hb_u

    def dessiner(x: float, y: float) -> list[str]:
        balises = su(x + 0.5 * hb_u, y + (h - 2.5 * hb_u) / 2.0)
        y_ligne = y + (h - bloc["h_bloc"]) / 2.0
        for _, hauteur, data in bloc["lignes"]:
            balises.extend(dessiner_ligne_mention(data, "jaune", x + x_mentions, None, y_ligne + hauteur / 2.0))
            y_ligne += hauteur + 0.50 * hb_u
        return balises

    return {"w": w, "h": h, "x_mentions": x_mentions, "dessiner": dessiner}


def _controler_d60(type_iisr: str, registres: list[RegistreD60], cartouches: list[str]) -> None:
    """Vérifie les registres et les cartouches."""
    regles = TYPES_D60[type_iisr]
    controler_registres(type_iisr, registres, regles["fonds"], regles["distances"])

    codes = [detecter_type_cartouche(c) for c in cartouches]
    for numero, code in zip(cartouches, codes):
        if code not in CARTOUCHES_D60:
            raise ValueError(f"{type_iisr} : cartouche {code} ({numero}) non admis (IISR-5, art. 83-8).")
    if codes and set(codes) == {"E41"}:
        raise ValueError("Le cartouche européen E41 ne peut pas être utilisé seul (IISR-5, art. 99-4).")
    if not codes:
        print(f"Attention : un {type_iisr} est normalement surmonté d'un cartouche (IISR-5, art. 83-8).", file=sys.stderr)


def generer_d60(
    type_iisr: str,
    registres: list[RegistreD60],
    hb_mm: float | None = None,
    cartouches: list[str] | None = None,
    nb_fleches: int = 2,
    sens_fleches: str = "droite",
    entraxe_mm: float | None = None,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau de confirmation D61a, D61b ou D62a à D62d (registres superposés)."""
    regles = TYPES_D60[type_iisr]
    cartouches = cartouches or []
    _controler_d60(type_iisr, registres, cartouches)
    hb_mm = regles["hb"] if hb_mm is None else hb_mm
    registres = sorted(registres, key=lambda r: ORDRE_COULEURS[r.fond])

    hc_max_mm = max(hc_pour_fond(hb_mm, r.fond) for r in registres)
    hc_ref_u = hc_max_mm * UNITES_PAR_MM_REEL
    ep = 0.10 * hc_ref_u  # listel et rayon communs à tous les registres
    r_ext = 0.20 * hc_ref_u
    polices: set[str] = set()
    infos = [mesurer_registre(reg, hb_mm, ep, polices) for reg in registres]
    for info in infos:
        info["h_fleches"] = 0.0

    w_total = max(i["w_min"] for i in infos)
    fleche_w = entraxe_u = 0.0
    if regles["fleches"]:
        if nb_fleches < 1:
            raise ValueError(f"{type_iisr} : au moins une flèche d'affectation est requise.")
        fleche_w, fleche_h, blanc_haut = DIMENSIONS_FLECHES_D62[regles["fleches"]]
        entraxe_u = ENTRAXE_FLECHES_D62 * hc_ref_u if entraxe_mm is None else entraxe_mm * UNITES_PAR_MM_REEL
        if nb_fleches > 1 and entraxe_u < (fleche_w + 0.5) * hc_ref_u:
            raise ValueError(f"{type_iisr} : entraxe trop faible, les flèches se toucheraient.")
        infos[-1]["h_fleches"] = (blanc_haut + fleche_h) * hc_ref_u
        infos[-1]["h_reg"] += infos[-1]["h_fleches"]
        w_total = max(w_total, 2.0 * ep + (1.0 + fleche_w) * hc_ref_u + (nb_fleches - 1) * entraxe_u)

    if cartouches:
        # Cartouches composés une gamme en dessous du registre le plus haut (modèles D61B à D62D).
        hc_cart_mm = gamme_inferieure(hc_max_mm)
        _, w_carts, _, _ = dessiner_rangee_cartouches(cartouches, hc_cart_mm, 0.0, 0.0)
        w_total = max(w_total, w_carts)

    # `ajout` : hauteur gagnée par registre, répartie moitié au-dessus et moitié au-dessous du contenu.
    if not ajuste:
        longueur, hauteurs = normaliser_panneaux(
            [i["h_reg"] / UNITES_PAR_MM_REEL for i in infos], lambda _: w_total / UNITES_PAR_MM_REEL
        )
        w_total = longueur * UNITES_PAR_MM_REEL
        for info, hauteur in zip(infos, hauteurs):
            info["ajout"] = hauteur * UNITES_PAR_MM_REEL - info["h_reg"]
            info["h_reg"] = hauteur * UNITES_PAR_MM_REEL

    balises: list[str] = []
    y_cur = 0.0
    if cartouches:
        balises, _, h_cart, p_cart = dessiner_rangee_cartouches(cartouches, hc_cart_mm, w_total / 2.0, 0.0)
        polices.update(p_cart)
        y_cur = h_cart + 0.25 * hc_ref_u

    for idx, info in enumerate(infos):
        if idx > 0:
            y_cur += 0.27 * hc_ref_u
        reg, h_reg = info["reg"], info["h_reg"]
        style = STYLES_FOND[reg.fond]
        # Mentions centrées avec des flèches d'affectation, alignées à gauche sinon.
        balises.extend(dessiner_registre(info, y_cur, w_total, ep, r_ext, centre=bool(regles["fleches"])))
        if info["h_fleches"]:
            y_fleche = y_cur + h_reg - ep - (0.50 + fleche_h) * hc_ref_u - info["ajout"] / 2.0
            x_axe = w_total / 2.0 - (nb_fleches - 1) * entraxe_u / 2.0
            sens = "bas" if regles["fleches"] == "verticale" else sens_fleches
            for n in range(nb_fleches):
                d = chemin_fleche_d62(x_axe + n * entraxe_u - fleche_w * hc_ref_u / 2.0, y_fleche, hc_ref_u, sens)
                balises.append(f'  <path fill="{style["texte"]}" stroke="none" d="{d}" />')
        y_cur += h_reg

    larg_mm = w_total / UNITES_PAR_MM_REEL
    haut_mm = y_cur / UNITES_PAR_MM_REEL
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": sorted(polices),
        "hb_mm": hb_mm,
        "hc_mm": sorted({i["hc_mm"] for i in infos}),
        "dimensions_panneaux_mm": dimensions_panneaux([(w_total, i["h_reg"]) for i in infos]),
    }
    return assembler_svg(larg_mm, haut_mm, balises), meta
