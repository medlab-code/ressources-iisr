# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Panneaux d'affectation de voie Da31a à Da31f, Da32a et Da32b, et leur présignalisation Da41a à Da41f.

Da31 et Da32 : arrêté du 24/11/1967, art. 5-3 § C ; IISR-5, art. 83-3, annexe 10 (p. 97).
Da41 : arrêté du 24/11/1967, art. 5-3 § E ; IISR-5, art. 83-5, annexe 12 (p. 100).

Un Da41 est le Da31 de même lettre avec, en plus, une distance dans le registre inférieur : à côté de
la flèche s'il n'y en a qu'une, sinon entre deux flèches.

De haut en bas : cartouches posés, registres de mentions, dénomination, puis registre inférieur qui
porte les mentions, les flèches d'affectation et le symbole de sortie. La flèche verticale est celle
du D62c ; la flèche coudée est à angles vifs, alors que celle du D62d est arrondie.
Les Hc des blancs et des flèches sont ceux du registre inférieur. Il n'y a pas de modèle officiel pour
la sortie à gauche (`cote="gauche"`) : le symbole SE2c est à droite et la flèche coudée est en miroir.
"""

from __future__ import annotations

import sys

from .cartouches import dessiner_rangee_cartouches, detecter_type_cartouche
from .constantes import ORDRE_COULEURS, STYLES_FOND, UNITES_PAR_MM_REEL
from .d31 import registre_italique
from .d41 import dessiner_distance, mesurer_distance
from .d32 import registre_aire
from .d60 import (
    DIMENSIONS_FLECHES_D62,
    RegistreD60,
    chemin_fleche_d62,
    controler_registres,
    dessiner_registre,
    mesurer_registre,
)
from .dimensions import dimensions_panneaux, gamme_inferieure, hc_pour_fond, normaliser_panneaux
from .sortie import dessiner_sortie, mesurer_sortie
from .trace import assembler_svg

FONDS_BLANCS = ("bleu", "vert", "blanc")
TYPES_DA31: dict[str, dict] = {
    "Da31a": {"fleche": "verticale", "bas": "blanc", "fonds": FONDS_BLANCS, "numero": True,
              "denomination": True, "cartouche_attendu": False, "hb": 250.0},
    "Da31b": {"fleche": "verticale", "bas": "blanc", "fonds": FONDS_BLANCS, "numero": False,
              "denomination": True, "cartouche_attendu": True, "hb": 100.0},
    "Da31c": {"fleche": "verticale", "bas": "bleu", "fonds": ("bleu",), "numero": False,
              "denomination": False, "cartouche_attendu": True, "hb": 250.0},
    "Da31d": {"fleche": "coudee", "bas": "blanc", "fonds": FONDS_BLANCS, "numero": True,
              "denomination": True, "cartouche_attendu": False, "hb": 250.0},
    "Da31e": {"fleche": "coudee", "bas": "blanc", "fonds": FONDS_BLANCS, "numero": False,
              "denomination": True, "cartouche_attendu": True, "hb": 100.0},
    "Da31f": {"fleche": "coudee", "bas": "bleu", "fonds": ("bleu",), "numero": False,
              "denomination": False, "cartouche_attendu": True, "hb": 250.0},
}  # fmt: skip
TYPES_DA32: dict[str, dict] = {"Da32a": {"fond": "blanc", "hb": 100.0}, "Da32b": {"fond": "bleu", "hb": 250.0}}
CARTOUCHES_DA31 = ("E41", "E42", "E43", "E44", "E46", "E47")
TYPES_DA41: dict[str, dict] = {type_iisr.replace("Da3", "Da4"): regles for type_iisr, regles in TYPES_DA31.items()}
# L'arrêté exclut les cartouches sur le Da41d, l'IISR (art. 99-4) y admet le E46.
CARTOUCHES_DA41 = {type_iisr: CARTOUCHES_DA31 for type_iisr in TYPES_DA41} | {"Da41d": ("E46",)}
REFERENCE = "arrêté du 24/11/1967, art. 5-3 § C ; IISR-5, art. 83-3, annexe 10 (p. 97)"
REFERENCE_DA41 = "arrêté du 24/11/1967, art. 5-3 § E ; IISR-5, art. 83-5, annexe 12 (p. 100)"
ENTRAXE_FLECHES_DA = 7.5  # entre axes de flèches voisines (en multiples du plus grand Hc)

# Flèche coudée relevée sur `DA31D.svg`, `DA31E.svg` et `DA31F.svg` (en multiples de Hc), pointe à droite.
FLECHE_COUDEE_DA = [(0.42, 0.0), (0.45, 1.25), (1.06, 1.83), (0.0, 2.5), (2.2, 2.5), (2.2, 0.3), (1.5, 1.41),
                    (1.15, 1.03), (1.18, 0.0)]  # fmt: skip
DIMENSIONS_COUDEE_DA = (2.2, 2.5, 0.5)  # largeur, hauteur et blanc au-dessus


def _chemin_fleche(x: float, y: float, hc_u: float, sens: str) -> str:
    """Flèche d'affectation, coin haut-gauche en (x, y) ; `sens` : bas, gauche ou droite."""
    if sens == "bas":
        return chemin_fleche_d62(x, y, hc_u, sens)
    largeur = DIMENSIONS_COUDEE_DA[0]
    points = [(largeur - u if sens == "gauche" else u, v) for u, v in FLECHE_COUDEE_DA]
    return "M " + " L ".join(f"{x + u * hc_u:.1f},{y + v * hc_u:.1f}" for u, v in points) + " Z"


def _controler_cartouches(
    type_iisr: str, cartouches: list[str], admis: tuple[str, ...], attendu: bool, reference: str
) -> None:
    codes = [detecter_type_cartouche(c) for c in cartouches]
    for numero, code in zip(cartouches, codes):
        if code not in admis:
            raise ValueError(f"{type_iisr} : cartouche {code} ({numero}) non admis ({reference}).")
    if codes and set(codes) == {"E41"}:
        raise ValueError(f"{type_iisr} : le cartouche E41 ne peut pas être utilisé seul (IISR-5, art. 99-4).")
    if not codes and attendu:
        print(
            f"Attention : un {type_iisr} est surmonté d'un cartouche, sauf en agglomération (IISR-5, art. 99-4).",
            file=sys.stderr,
        )


def _composer(
    type_iisr: str,
    registres: list[RegistreD60],
    forme: str,
    hb_mm: float,
    sortie: str | None,
    cartouches: list[str],
    nb_fleches: int,
    entraxe_mm: float | None,
    gauche: bool,
    ajuste: bool,
    distance: str | None = None,
) -> tuple[str, dict]:
    """Compose le panneau ; le dernier registre porte les flèches et peut être sans mention."""
    if nb_fleches < 1:
        raise ValueError(f"{type_iisr} : au moins une flèche d'affectation est requise.")
    hc_max_mm = max(hc_pour_fond(hb_mm, r.fond) for r in registres)
    hc_max_u = hc_max_mm * UNITES_PAR_MM_REEL
    ep = 0.10 * hc_max_u  # listel et rayon communs à tous les registres
    r_ext = 0.20 * hc_max_u
    polices: set[str] = set()
    infos = [mesurer_registre(reg, hb_mm, ep, polices) for reg in registres[:-1]]

    reg_bas = registres[-1]
    if reg_bas.mentions:
        bas = mesurer_registre(reg_bas, hb_mm, ep, polices)
    else:  # flèches et symbole seulement : 0,5 Hc entre le listel et le haut des flèches
        hc_mm = hc_pour_fond(hb_mm, reg_bas.fond)
        hc_u = hc_mm * UNITES_PAR_MM_REEL
        bas = {
            "reg": reg_bas, "hc_mm": hc_mm, "hc_u": hc_u, "lignes": [], "h_bloc": 0.0,
            "w_min": 0.0, "h_reg": 2.0 * ep + hc_u, "ajout": 0.0,
        }  # fmt: skip
    infos.append(bas)

    hc_u = bas["hc_u"]
    fleche_w, fleche_h, blanc_haut = DIMENSIONS_COUDEE_DA if forme == "coudee" else DIMENSIONS_FLECHES_D62[forme]
    bas["h_reg"] += ((blanc_haut if reg_bas.mentions else 0.0) + fleche_h) * hc_u
    entraxe_u = ENTRAXE_FLECHES_DA * hc_max_u if entraxe_mm is None else entraxe_mm * UNITES_PAR_MM_REEL
    if nb_fleches > 1 and entraxe_u < (fleche_w + 0.5) * hc_u:
        raise ValueError(f"{type_iisr} : entraxe trop faible, les flèches se toucheraient.")
    mesure_dist = None
    if distance is not None:
        mesure_dist = mesurer_distance(type_iisr, distance, reg_bas.fond, gamme_inferieure(bas["hc_mm"]))
        polices.update(mesure_dist["polices"])
        # Entre deux flèches, il faut 0,5 Hc de chaque côté de la distance.
        entraxe_mini = (fleche_w + 1.0) * hc_u + mesure_dist["w"]
        if nb_fleches > 1 and entraxe_u < entraxe_mini - 0.01:
            if entraxe_mm is not None:
                raise ValueError(
                    f"{type_iisr} : entraxe trop faible pour la distance "
                    f"(au moins {entraxe_mini / UNITES_PAR_MM_REEL:.0f} mm)."
                )
            entraxe_u = entraxe_mini
    w_groupe = fleche_w * hc_u + (nb_fleches - 1) * entraxe_u
    w_total = max(*(i["w_min"] for i in infos), 2.0 * ep + hc_u + w_groupe)

    symbole = None
    if sortie is not None:
        symbole = mesurer_sortie(sortie, hb_mm)
        polices.update(symbole["polices"])
    # Le groupe de flèches reste centré : le symbole, ou la distance d'une flèche seule, compte des deux côtés.
    w_cote = symbole["w"] if symbole else 0.0
    if mesure_dist and nb_fleches == 1:
        w_cote = max(w_cote, mesure_dist["w"])
    if w_cote:
        w_total = max(w_total, 2.0 * (ep + hc_u + w_cote) + w_groupe)

    if cartouches:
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
        y_cur = h_cart + 0.25 * hc_max_u
    for idx, info in enumerate(infos):
        if idx > 0:
            y_cur += 0.27 * hc_max_u
        balises.extend(dessiner_registre(info, y_cur, w_total, ep, r_ext, centre=True))
        y_cur += info["h_reg"]

    y_bas_fleches = y_cur - ep - 0.50 * hc_u - bas["ajout"] / 2.0
    x_axe = w_total / 2.0 - (nb_fleches - 1) * entraxe_u / 2.0
    sens = "bas" if forme == "verticale" else ("gauche" if gauche else "droite")
    for n in range(nb_fleches):
        x = x_axe + n * entraxe_u - fleche_w * hc_u / 2.0
        d = _chemin_fleche(x, y_bas_fleches - fleche_h * hc_u, hc_u, sens)
        balises.append(f'  <path fill="{STYLES_FOND[reg_bas.fond]["texte"]}" stroke="none" d="{d}" />')
    if symbole:
        x = w_total - ep - 0.5 * hc_u - symbole["w"] if gauche else ep + 0.5 * hc_u
        balises.extend(dessiner_sortie(symbole, x, y_bas_fleches - symbole["h"], gauche))
    if mesure_dist:
        if nb_fleches == 1:
            x = ep + 0.5 * hc_u if gauche else w_total - ep - 0.5 * hc_u - mesure_dist["w"]
        else:
            # Intervalle du milieu ; avec un nombre impair, celui à droite du milieu (à gauche si sortie à gauche).
            rang = nb_fleches // 2 - (1 if nb_fleches % 2 == 0 or gauche else 0)
            x = x_axe + (rang + 0.5) * entraxe_u - mesure_dist["w"] / 2.0
        balises.append(dessiner_distance(mesure_dist, reg_bas.fond, x, y_bas_fleches))

    larg_mm = w_total / UNITES_PAR_MM_REEL
    haut_mm = y_cur / UNITES_PAR_MM_REEL
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": sorted(polices - {""}),
        "hb_mm": hb_mm,
        "hc_mm": sorted({i["hc_mm"] for i in infos}),
        "dimensions_panneaux_mm": dimensions_panneaux([(w_total, i["h_reg"]) for i in infos]),
    }
    return assembler_svg(larg_mm, haut_mm, balises), meta


def _generer_mentions(
    type_iisr: str,
    regles: dict,
    cartouches_admis: tuple[str, ...],
    reference: str,
    registres: list[RegistreD60],
    hb_mm: float | None,
    sortie: str | None,
    cartouches: list[str] | None,
    denomination: str | None,
    nb_fleches: int,
    entraxe_mm: float | None,
    cote: str,
    ajuste: bool,
    distance: str | None = None,
    aire: str | None = None,
) -> tuple[str, dict]:
    """Partie commune aux Da31 et Da41 : contrôles, registre inférieur et dénomination."""
    cartouches = cartouches or []
    if cote not in ("droite", "gauche"):
        raise ValueError(f"{type_iisr} : côté inconnu {cote!r} (droite ou gauche).")
    if regles["numero"] and sortie is None:
        raise ValueError(f"{type_iisr} : le numéro de sortie est obligatoire ({reference}).")
    if not regles["numero"] and sortie is not None:
        raise ValueError(f"{type_iisr} : ce panneau ne porte pas de numéro de sortie ({reference}).")
    if denomination is not None and not regles["denomination"]:
        raise ValueError(f"{type_iisr} : pas de registre de dénomination ({reference}).")
    controler_registres(type_iisr, registres, regles["fonds"], distances=False)
    _controler_cartouches(type_iisr, cartouches, cartouches_admis, regles["cartouche_attendu"], reference)

    hb_mm = regles["hb"] if hb_mm is None else hb_mm
    empiles = sorted(registres, key=lambda r: ORDRE_COULEURS[r.fond])
    if empiles[-1].fond != regles["bas"]:
        empiles.append(RegistreD60(regles["bas"], []))
    # L'aire passe au-dessus de la dénomination, qui doit toucher le registre des flèches (arrêté, art. 5-3 § E).
    if aire is not None:
        empiles.insert(-1, registre_italique(type_iisr, "bleu", aire, reference))
    if denomination is not None:
        empiles.insert(-1, registre_italique(type_iisr, "blanc", denomination, reference))
    return _composer(
        type_iisr, empiles, regles["fleche"], hb_mm, sortie, cartouches, nb_fleches, entraxe_mm,
        cote == "gauche", ajuste, distance,
    )  # fmt: skip


def generer_da31(
    type_iisr: str,
    registres: list[RegistreD60],
    hb_mm: float | None = None,
    sortie: str | None = None,
    cartouches: list[str] | None = None,
    denomination: str | None = None,
    nb_fleches: int = 1,
    entraxe_mm: float | None = None,
    cote: str = "droite",
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau Da31a à Da31f ; `sortie` est le numéro de sortie (Da31a et Da31d).

    Pour Da31a, b, d et e, un registre inférieur blanc sans mention est ajouté si aucun registre blanc
    n'est donné. La sortie à gauche (`cote="gauche"`) n'a pas de modèle officiel.
    """
    return _generer_mentions(
        type_iisr, TYPES_DA31[type_iisr], CARTOUCHES_DA31, REFERENCE, registres, hb_mm, sortie,
        cartouches, denomination, nb_fleches, entraxe_mm, cote, ajuste,
    )  # fmt: skip


def generer_da41(
    type_iisr: str,
    registres: list[RegistreD60],
    hb_mm: float | None = None,
    distance: str | None = None,
    sortie: str | None = None,
    cartouches: list[str] | None = None,
    denomination: str | None = None,
    nb_fleches: int = 1,
    entraxe_mm: float | None = None,
    cote: str = "droite",
    ajuste: bool = False,
    aire: str | None = None,
) -> tuple[str, dict]:
    """Génère un panneau Da41a à Da41f : le Da31 de même lettre avec une `distance` (« 600 m », « 2 km »).

    `aire` : registre bleu « aire de … » (IISR-5, sortie commune à une aire). L'IISR ne fixe pas sa place ; il est
    mis sous les autres mentions, au-dessus de la dénomination et du registre des flèches.
    """
    if distance is None:
        raise ValueError(f"{type_iisr} : la distance est obligatoire ({REFERENCE_DA41}).")
    return _generer_mentions(
        type_iisr, TYPES_DA41[type_iisr], CARTOUCHES_DA41[type_iisr], REFERENCE_DA41, registres, hb_mm, sortie,
        cartouches, denomination, nb_fleches, entraxe_mm, cote, ajuste, distance, aire,
    )  # fmt: skip


def generer_da32(
    type_iisr: str,
    texte: str,
    hb_mm: float | None = None,
    nb_fleches: int = 1,
    entraxe_mm: float | None = None,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau Da32a ou Da32b ; `texte` : texte complet (« aire de … »), une ligne par saut de ligne."""
    regles = TYPES_DA32[type_iisr]
    reg = registre_aire(type_iisr, regles["fond"], texte, REFERENCE)
    hb_mm = regles["hb"] if hb_mm is None else hb_mm
    return _composer(type_iisr, [reg], "verticale", hb_mm, None, [], nb_fleches, entraxe_mm, False, ajuste)
