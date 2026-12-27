# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Panneaux de signalisation avancée D31d, D31e et D31f.

Arrêté du 24/11/1967, art. 5-3 § B ; IISR-5, art. 83-2 et annexe 9 (p. 96).

De haut en bas : cartouches posés, registre de tête (symbole de sortie, encarts, flèche oblique),
dénomination, registres de mentions, registre jaune facultatif d'itinéraire « S » (SU1 seul, IISR-5, art. 82 et
84-4) ou « Bis » (SU2 et mentions, art. 84-5), aire. Il n'y a pas de modèle officiel pour la sortie à gauche
(`cote="gauche"`) : la disposition est le miroir de celle de droite, avec le symbole SE2c.
"""

from __future__ import annotations

from collections.abc import Callable

from .cartouches import (
    construire_cartouche_elements,
    dessiner_rangee_cartouches,
    detecter_type_cartouche,
    ordonner_cartouches,
)
from .constantes import ORDRE_COULEURS, STYLES_FOND, UNITES_PAR_MM_REEL
from .d60 import (
    RegistreD60,
    RegistrePropre,
    composer_bis,
    controler_registres,
    dessiner_cadre,
    dessiner_registre,
    mesurer_registre,
)
from .dimensions import dimensions_panneaux, gamme_inferieure, hc_pour_fond, normaliser_panneaux
from .mentions import parser_mention
from .sortie import dessiner_sortie, mesurer_sortie
from .symboles import composer_su1
from .trace import assembler_svg

TYPES_D31: dict[str, dict] = {
    "D31d": {"tete": "blanc", "numero": True, "cartouches": True, "denomination": True,
             "fonds": ("bleu", "vert", "blanc"), "hb": 250.0},
    "D31e": {"tete": "blanc", "numero": False, "cartouches": False, "denomination": True,
             "fonds": ("bleu", "vert", "blanc"), "hb": 100.0},
    "D31f": {"tete": "bleu", "numero": False, "cartouches": False, "denomination": False,
             "fonds": ("bleu",), "hb": 250.0},
}  # fmt: skip
CARTOUCHES_D31 = ("E41", "E42", "E43", "E44", "E46", "E47")
ENCARTS_D31 = ("E41", "E42", "E43", "E44", "E47")
REFERENCE = "arrêté du 24/11/1967, art. 5-3 § B ; IISR-5, art. 83-2"

# Flèche oblique : tracé `path33` de `D31D.svg`, en multiples de sa largeur.
FLECHE_D31 = (  # pointe vers le bas à droite
    ("M", (0.1799, 0.8343)), ("L", (0.5092, 0.6857)), ("L", (0.0, 0.2121)), ("L", (0.2121, 0.0)),
    ("L", (0.6857, 0.5095)), ("L", (0.8343, 0.1799)),
    ("C", (0.8373, 0.1695), (0.8466, 0.1612), (0.8575, 0.1597)),
    ("C", (0.8732, 0.1571), (0.8885, 0.168), (0.89, 0.1841)), ("L", (0.9996, 0.9592)),
    ("C", (1.0, 0.9615), (1.0, 0.9637), (0.9996, 0.966)),
    ("C", (0.9978, 0.9869), (0.9794, 1.0019), (0.9581, 1.0011)), ("L", (0.1837, 0.8908)),
    ("C", (0.1728, 0.8889), (0.1635, 0.881), (0.1601, 0.8698)),
    ("C", (0.156, 0.8548), (0.165, 0.8388), (0.1799, 0.8343)),
)  # fmt: skip


def chemin_fleche_d31(x: float, y: float, cote_u: float, gauche: bool) -> str:
    """Flèche oblique de largeur `cote_u`, coin haut-gauche en (x, y)."""

    def point(u: float, v: float) -> str:
        if gauche:
            u = 1.0 - u
        return f"{x + u * cote_u:.1f},{y + v * cote_u:.1f}"

    return " ".join(f"{cmd} {' '.join(point(*p) for p in pts)}" for cmd, *pts in FLECHE_D31) + " Z"


def controler_cartouches(
    type_iisr: str, numeros: list[str], admis: tuple[str, ...], genre: str, reference: str = REFERENCE
) -> None:
    """Vérifie les codes des cartouches ou des encarts ; E41 n'est jamais seul."""
    codes = [detecter_type_cartouche(n) for n in numeros]
    for numero, code in zip(numeros, codes):
        if code not in admis:
            raise ValueError(f"{type_iisr} : {genre} {code} ({numero}) non admis ({reference}).")
    if codes and set(codes) == {"E41"}:
        raise ValueError(f"{type_iisr} : E41 ne peut pas être utilisé seul en {genre} (IISR-5, art. 99-4).")


def registre_italique(type_iisr: str, fond: str, texte: str, reference: str = REFERENCE) -> RegistreD60:
    """Registre de dénomination ou d'aire : chaque ligne est mise en italique, sans distance."""
    lignes = [l.strip().lstrip("~").strip() for l in texte.replace("\\n", "\n").splitlines()]
    mentions = [f"~{l}" for l in lignes if l]
    if not mentions:
        raise ValueError(f"{type_iisr} : texte de dénomination ou d'aire vide ({reference}).")
    if any(parser_mention(m).distance for m in mentions):
        raise ValueError(f"{type_iisr} : ce panneau ne comporte pas de distances ({reference}).")
    return RegistreD60(fond, mentions)


def registre_itineraire(
    type_iisr: str, hb_mm: float, itineraire_s: str | None, bis: list[str] | None
) -> RegistrePropre | None:
    """Registre jaune d'un D31 ou d'un D41 : itinéraire « S » (SU1 seul) ou « Bis » (SU2 et mentions)."""
    if itineraire_s is None and bis is None:
        return None
    if itineraire_s is not None and bis is not None:
        raise ValueError(f"{type_iisr} : itinéraire « S » ou « Bis », pas les deux (IISR-5, art. 84-4 et 84-5).")
    if bis is not None:
        if not 1 <= len(bis) <= 4:
            raise ValueError(f"{type_iisr} : de 1 à 4 mentions « Bis », pas {len(bis)}.")
        controler_registres(type_iisr, [RegistreD60("jaune", bis)], ("jaune",), distances=False)
    hc_mm = hc_pour_fond(hb_mm, "jaune")
    hc_u = hc_mm * UNITES_PAR_MM_REEL

    def mesurer(ep: float, polices: set[str]) -> dict:
        if bis is not None:
            compo = composer_bis(bis, hc_mm, ep, polices)
            w_int, h_int, contenu = compo["w"], compo["h"], compo["dessiner"]
        else:
            # IISR-5, art. 82 : le symbole SU1 n'est jamais associé à une mention.
            w_su, su = composer_su1(type_iisr, itineraire_s, 1.8 * hc_u, polices)
            w_int, h_int = w_su + hc_u, 2.3 * hc_u

            def contenu(x: float, y: float) -> list[str]:
                return su(x + 0.5 * hc_u, y + 0.25 * hc_u)

        def dessiner(info: dict, y: float, w: float, ep: float, r_ext: float) -> list[str]:
            balises = dessiner_cadre("jaune", y, w, info["h_reg"], ep, r_ext)
            balises.extend(contenu(ep, y + ep + info["ajout"] / 2.0))
            return balises

        return {
            "w_min": 2.0 * ep + w_int, "h_reg": 2.0 * ep + h_int, "ajout": 0.0, "hc_mm": hc_mm,
            "dessiner": dessiner,
        }  # fmt: skip

    return RegistrePropre("jaune", mesurer)


def _mesurer_tete(
    type_iisr: str, hb_mm: float, sortie: str | None, encarts: list[str], ep: float, polices: set[str]
) -> dict:
    fond = TYPES_D31[type_iisr]["tete"]
    hc_mm = hc_pour_fond(hb_mm, fond)
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    elements: list[dict] = []
    if sortie is not None:
        symbole = mesurer_sortie(sortie, hb_mm)
        polices.update(symbole["polices"])
        elements.append({"symbole": symbole, "w": symbole["w"], "h": symbole["h"]})
    # E41 toujours en premier ; les encarts sont composés à Hb, quel que soit le fond.
    for numero, code in ordonner_cartouches(encarts):
        _, w, h, _, police = construire_cartouche_elements(numero, hb_mm, type_force=code, mode="registre")
        polices.add(police)
        elements.append({"numero": numero, "code": code, "w": w, "h": h})
    w_elements = sum(e["w"] for e in elements) + 0.5 * hb_mm * UNITES_PAR_MM_REEL * max(len(elements) - 1, 0)
    # Bords de 0,5 Hc, flèche de 2,5 Hc et, avec des éléments, 1,0 Hc avant la flèche.
    w_min = 2.0 * ep + 3.5 * hc_u + (w_elements + hc_u if elements else 0.0)
    return {
        "fond": fond, "hc_mm": hc_mm, "hc_u": hc_u, "elements": elements, "w_elements": w_elements,
        "w_min": w_min, "h_reg": 2.0 * ep + 3.5 * hc_u, "ajout": 0.0,
    }  # fmt: skip


def _dessiner_tete(info: dict, hb_mm: float, y: float, w: float, ep: float, r_ext: float, gauche: bool) -> list[str]:
    fond, hc_u = info["fond"], info["hc_u"]
    balises = dessiner_cadre(fond, y, w, info["h_reg"], ep, r_ext)
    y_int = y + ep + info["ajout"] / 2.0
    y_fleche = y_int + 0.5 * hc_u
    x_fleche = ep + 0.5 * hc_u if gauche else w - ep - 3.0 * hc_u
    d = chemin_fleche_d31(x_fleche, y_fleche, 2.5 * hc_u, gauche)
    balises.append(f'  <path fill="{STYLES_FOND[fond]["texte"]}" stroke="none" d="{d}" />')

    centre = y_int + 1.75 * hc_u
    avec_symbole = any("symbole" in e for e in info["elements"])
    x = w - ep - 0.5 * hc_u - info["w_elements"] if gauche else ep + 0.5 * hc_u
    for elem in info["elements"]:
        if "symbole" in elem:
            balises.extend(dessiner_sortie(elem["symbole"], x, centre - elem["h"] / 2.0, gauche))
        else:
            y_encart = centre - elem["h"] / 2.0 if avec_symbole else y_fleche
            b, *_ = construire_cartouche_elements(
                elem["numero"], hb_mm, x0=x, y0=y_encart, type_force=elem["code"], mode="registre"
            )
            balises.extend(b)
        x += elem["w"] + 0.5 * hb_mm * UNITES_PAR_MM_REEL
    return balises


def ordonner_registres(
    type_iisr: str,
    registres: list[RegistreD60],
    denomination: str | None,
    aire: str | None,
    reference: str,
    itineraire: RegistrePropre | None = None,
) -> list[RegistreD60 | RegistrePropre]:
    """Registres sous la tête : dénomination, mentions dans l'ordre des couleurs, registre jaune, puis aire."""
    mentions: list[RegistreD60 | RegistrePropre] = sorted(registres, key=lambda r: ORDRE_COULEURS[r.fond])
    if denomination is not None:
        mentions.insert(0, registre_italique(type_iisr, "blanc", denomination, reference))
    if itineraire is not None:
        mentions.append(itineraire)
    if aire is not None:
        mentions.append(registre_italique(type_iisr, "bleu", aire, reference))
    return mentions


def assembler_registres(
    type_iisr: str,
    hb_mm: float,
    fond_tete: str,
    mentions: list[RegistreD60 | RegistrePropre],
    mesurer_tete: Callable[[float, set[str]], dict],
    dessiner_tete: Callable[[dict, float, float, float, float], list[str]],
    cartouches: list[str],
    ajuste: bool,
) -> tuple[str, dict]:
    """Empile les cartouches posés, le registre de tête et les registres de mentions (D31 et D41).

    `mesurer_tete(ep, polices)` rend les mesures de la tête ; `dessiner_tete(info, y, w, ep, r_ext)` la dessine.
    """
    fonds = [fond_tete, *(r.fond for r in mentions)]
    hc_max_mm = max(hc_pour_fond(hb_mm, f) for f in fonds)
    hc_ref_u = hc_max_mm * UNITES_PAR_MM_REEL
    ep = 0.10 * hc_ref_u  # listel et rayon communs à tous les registres
    r_ext = 0.20 * hc_ref_u
    polices: set[str] = set()
    tete = mesurer_tete(ep, polices)
    infos = [tete] + [
        reg.mesurer(ep, polices) if isinstance(reg, RegistrePropre) else mesurer_registre(reg, hb_mm, ep, polices)
        for reg in mentions
    ]
    w_total = max(i["w_min"] for i in infos)
    if cartouches:
        hc_cart_mm = gamme_inferieure(hc_max_mm)
        _, w_carts, _, _ = dessiner_rangee_cartouches(cartouches, hc_cart_mm, 0.0, 0.0)
        w_total = max(w_total, w_carts)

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
    balises.extend(dessiner_tete(tete, y_cur, w_total, ep, r_ext))
    y_cur += tete["h_reg"]
    for info in infos[1:]:
        y_cur += 0.27 * hc_ref_u
        balises.extend(info.get("dessiner", dessiner_registre)(info, y_cur, w_total, ep, r_ext))
        y_cur += info["h_reg"]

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


def generer_d31(
    type_iisr: str,
    registres: list[RegistreD60],
    hb_mm: float | None = None,
    sortie: str | None = None,
    encarts: list[str] | None = None,
    cartouches: list[str] | None = None,
    denomination: str | None = None,
    aire: str | None = None,
    cote: str = "droite",
    ajuste: bool = False,
    itineraire_s: str | None = None,
    bis: list[str] | None = None,
) -> tuple[str, dict]:
    """Génère un panneau D31d, D31e ou D31f ; `sortie` est le numéro de sortie (D31d seulement).

    La sortie à gauche (`cote="gauche"`) n'a pas de modèle officiel.
    """
    regles = TYPES_D31[type_iisr]
    encarts = encarts or []
    cartouches = cartouches or []
    if cote not in ("droite", "gauche"):
        raise ValueError(f"{type_iisr} : côté inconnu {cote!r} (droite ou gauche).")
    if regles["numero"] and sortie is None:
        raise ValueError(f"{type_iisr} : le numéro de sortie est obligatoire ({REFERENCE}).")
    if not regles["numero"] and sortie is not None:
        raise ValueError(f"{type_iisr} : ce panneau ne porte pas de numéro de sortie ({REFERENCE}).")
    if cartouches and not regles["cartouches"]:
        raise ValueError(f"{type_iisr} : pas de cartouche posé, utiliser un encart ({REFERENCE}).")
    if denomination is not None and not regles["denomination"]:
        raise ValueError(f"{type_iisr} : pas de registre de dénomination ({REFERENCE}).")
    controler_registres(type_iisr, registres, regles["fonds"], distances=False)
    controler_cartouches(type_iisr, cartouches, CARTOUCHES_D31, "cartouche")
    controler_cartouches(type_iisr, encarts, ENCARTS_D31, "encart")

    hb_mm = regles["hb"] if hb_mm is None else hb_mm
    jaune = registre_itineraire(type_iisr, hb_mm, itineraire_s, bis)
    mentions = ordonner_registres(type_iisr, registres, denomination, aire, REFERENCE, jaune)
    return assembler_registres(
        type_iisr,
        hb_mm,
        regles["tete"],
        mentions,
        lambda ep, polices: _mesurer_tete(type_iisr, hb_mm, sortie, encarts, ep, polices),
        lambda info, y, w, ep, r_ext: _dessiner_tete(info, hb_mm, y, w, ep, r_ext, cote == "gauche"),
        cartouches,
        ajuste,
    )
