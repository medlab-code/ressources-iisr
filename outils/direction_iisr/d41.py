# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Panneaux de présignalisation D41a, D41b et D41c, et distance des panneaux D41 et Da41.

Arrêté du 24/11/1967, art. 5-3 § D ; IISR-5, art. 83-4, annexe 11 (p. 98).

Un D41 est un D31 (D41a : D31d, D41b : D31e, D41c : D31f) dont le registre de tête porte une distance
à la place de la flèche oblique. De haut en bas : registre de tête (symbole de sortie ou encarts, puis
distance), dénomination, registres de mentions, registre jaune facultatif d'itinéraire « S » ou « Bis » (comme sur les D31),
aire. Il n'y a pas de cartouche posé. La sortie à gauche
(`cote="gauche"`) garde la même disposition, avec le symbole SE2c.
"""

from __future__ import annotations

import re

from .cartouches import construire_cartouche_elements, ordonner_cartouches
from .constantes import STYLES_FOND, UNITES_PAR_MM_REEL
from .d31 import ENCARTS_D31, TYPES_D31, assembler_registres, controler_cartouches, ordonner_registres, registre_itineraire
from .d60 import RegistreD60, controler_registres, dessiner_cadre
from .dimensions import gamme_inferieure, hc_pour_fond
from .sortie import dessiner_sortie, mesurer_sortie
from .texte import vectoriser_ligne

TYPES_D41: dict[str, dict] = {
    "D41a": {**TYPES_D31["D31d"], "encarts": False},
    "D41b": {**TYPES_D31["D31e"], "encarts": True},
    "D41c": {**TYPES_D31["D31f"], "encarts": True},
}
REFERENCE = "arrêté du 24/11/1967, art. 5-3 § D ; IISR-5, art. 83-4, annexe 11 (p. 98)"
DISTANCE_RE = re.compile(r"([0-9]+(?:[.,][0-9]+)?) ?(m|km)")


def mesurer_distance(
    type_iisr: str, distance: str, fond: str, hc_mm: float, unite_reduite: bool = False
) -> dict:
    """Contrôle et mesure une distance (« 1000 m », « 1,5 km »), composée en italique à la hauteur `hc_mm`.

    `unite_reduite` : l'unité est composée à la gamme inférieure, sur la même ligne de base, à 0,35 Hc du nombre.
    """
    m = DISTANCE_RE.fullmatch(distance.strip())
    if not m:
        raise ValueError(f"{type_iisr} : distance invalide {distance!r} (attendu : « 1000 m », « 2 km » ou « 1,5 km »).")
    police = STYLES_FOND[fond]["police_italique"]
    h_cap_u = hc_mm * UNITES_PAR_MM_REEL
    nombre = m.group(1).replace(".", ",")
    texte = nombre if unite_reduite else f"{nombre} {m.group(2)}"
    d, (xmin, _, xmax, _), _ = vectoriser_ligne(police, texte, h_cap_u)
    mesure = {"d": d, "xmin": xmin, "w": xmax - xmin, "h": h_cap_u, "hc_mm": hc_mm, "polices": {police}}
    if unite_reduite:
        h_unite_u = gamme_inferieure(hc_mm) * UNITES_PAR_MM_REEL
        d_u, (umin, _, umax, _), _ = vectoriser_ligne(police, m.group(2), h_unite_u)
        decalage = mesure["w"] + 0.35 * h_cap_u
        mesure["unite"] = (d_u, umin, decalage)
        mesure["w"] = decalage + umax - umin
    return mesure


def dessiner_distance(mesure: dict, fond: str, x: float, base: float) -> str:
    """Dessine la distance mesurée : bord gauche en `x`, ligne de base en `base`."""
    morceaux = [(mesure["d"], x - mesure["xmin"])]
    if "unite" in mesure:
        d, umin, decalage = mesure["unite"]
        morceaux.append((d, x + decalage - umin))
    return "\n".join(
        f'  <path fill="{STYLES_FOND[fond]["texte"]}" stroke="none" transform="translate({tx:.1f},{base:.1f})" d="{d}" />'
        for d, tx in morceaux
    )


def mesurer_registre_distance(
    type_iisr: str,
    distance: str,
    fond: str,
    hc_mm: float,
    ep: float,
    polices: set[str],
    unite_reduite: bool = False,
) -> dict:
    """Mesure un registre qui ne porte qu'une distance centrée (hauteur intérieure de 2,0 Hc)."""
    mesure = mesurer_distance(type_iisr, distance, fond, hc_mm, unite_reduite)
    polices.update(mesure["polices"])
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    return {
        "fond": fond, "distance": mesure, "w_min": 2.0 * ep + hc_u + mesure["w"],
        "h_reg": 2.0 * ep + 2.0 * hc_u, "ajout": 0.0, "hc_mm": hc_mm,
    }  # fmt: skip


def dessiner_registre_distance(info: dict, y: float, w: float, ep: float, r_ext: float) -> list[str]:
    """Dessine le registre de distance dont le bord haut est à l'ordonnée `y`."""
    fond, mesure = info["fond"], info["distance"]
    balises = dessiner_cadre(fond, y, w, info["h_reg"], ep, r_ext)
    base = y + (info["h_reg"] + mesure["h"]) / 2.0
    balises.append(dessiner_distance(mesure, fond, (w - mesure["w"]) / 2.0, base))
    return balises


def mesurer_tete_d41(
    type_iisr: str, fond: str, hb_mm: float, distance: str | None, sortie: str | None, encarts: list[str],
    ep: float, polices: set[str], unite_reduite: bool = False,
) -> dict:
    """Mesure le registre de tête d'un D41 (aussi registre supérieur du D44)."""
    hc_mm = hc_pour_fond(hb_mm, fond)
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    h_contenu = 2.0 * hc_u
    elements: list[dict] = []
    if sortie is not None:
        symbole = mesurer_sortie(sortie, hb_mm)
        polices.update(symbole["polices"])
        elements.append({"symbole": symbole, "w": symbole["w"], "h": symbole["h"]})
        h_contenu = max(h_contenu, symbole["h"] + 1.4 * hc_u)
    # E41 toujours en premier ; les encarts sont composés à Hb, quel que soit le fond.
    for numero, code in ordonner_cartouches(encarts):
        _, w, h, _, police = construire_cartouche_elements(numero, hb_mm, type_force=code, mode="registre")
        polices.add(police)
        elements.append({"numero": numero, "code": code, "w": w, "h": h})
        h_contenu = max(h_contenu, h + 0.5 * hc_u)
    w_elements = sum(e["w"] for e in elements) + 0.5 * hb_mm * UNITES_PAR_MM_REEL * max(len(elements) - 1, 0)
    mesure_dist = None
    if distance is not None:
        mesure_dist = mesurer_distance(type_iisr, distance, fond, hc_mm, unite_reduite)
        polices.update(mesure_dist["polices"])
    # Bords de 0,5 Hc et au moins 1,0 Hc entre les éléments de gauche et la distance.
    w_min = 2.0 * ep + hc_u + w_elements + (mesure_dist["w"] if mesure_dist else 0.0)
    if elements and mesure_dist:
        w_min += hc_u
    return {
        "fond": fond, "hc_mm": hc_mm, "hc_u": hc_u, "elements": elements, "distance": mesure_dist,
        "w_min": w_min, "h_reg": 2.0 * ep + h_contenu, "ajout": 0.0,
    }  # fmt: skip


def dessiner_tete_d41(
    info: dict, hb_mm: float, y: float, w: float, ep: float, r_ext: float, gauche: bool
) -> list[str]:
    """Dessine le registre de tête mesuré par `mesurer_tete_d41`."""
    fond, hc_u = info["fond"], info["hc_u"]
    balises = dessiner_cadre(fond, y, w, info["h_reg"], ep, r_ext)
    centre = y + info["h_reg"] / 2.0
    x = ep + 0.5 * hc_u
    for elem in info["elements"]:
        if "symbole" in elem:
            balises.extend(dessiner_sortie(elem["symbole"], x, centre - elem["h"] / 2.0, gauche))
        else:
            b, *_ = construire_cartouche_elements(
                elem["numero"], hb_mm, x0=x, y0=centre - elem["h"] / 2.0, type_force=elem["code"], mode="registre"
            )
            balises.extend(b)
        x += elem["w"] + 0.5 * hb_mm * UNITES_PAR_MM_REEL
    mesure = info["distance"]
    if mesure:
        balises.append(dessiner_distance(mesure, fond, w - ep - 0.5 * hc_u - mesure["w"], centre + mesure["h"] / 2.0))
    return balises


def generer_d41(
    type_iisr: str,
    registres: list[RegistreD60],
    hb_mm: float | None = None,
    distance: str | None = None,
    sortie: str | None = None,
    encarts: list[str] | None = None,
    denomination: str | None = None,
    aire: str | None = None,
    cote: str = "droite",
    ajuste: bool = False,
    itineraire_s: str | None = None,
    bis: list[str] | None = None,
) -> tuple[str, dict]:
    """Génère un panneau D41a, D41b ou D41c ; `sortie` est le numéro de sortie (D41a seulement).

    La distance est facultative, mais le registre de tête doit porter au moins un élément.
    """
    regles = TYPES_D41[type_iisr]
    encarts = encarts or []
    if cote not in ("droite", "gauche"):
        raise ValueError(f"{type_iisr} : côté inconnu {cote!r} (droite ou gauche).")
    if regles["numero"] and sortie is None:
        raise ValueError(f"{type_iisr} : le numéro de sortie est obligatoire ({REFERENCE}).")
    if not regles["numero"] and sortie is not None:
        raise ValueError(f"{type_iisr} : ce panneau ne porte pas de numéro de sortie ({REFERENCE}).")
    if encarts and not regles["encarts"]:
        raise ValueError(f"{type_iisr} : pas d'encart sur ce panneau ({REFERENCE}).")
    if sortie is None and not encarts and distance is None:
        raise ValueError(f"{type_iisr} : le registre de tête est vide, donner un encart ou une distance ({REFERENCE}).")
    if denomination is not None and not regles["denomination"]:
        raise ValueError(f"{type_iisr} : pas de registre de dénomination ({REFERENCE}).")
    controler_registres(type_iisr, registres, regles["fonds"], distances=False)
    controler_cartouches(type_iisr, encarts, ENCARTS_D31, "encart", REFERENCE)

    hb_mm = regles["hb"] if hb_mm is None else hb_mm
    jaune = registre_itineraire(type_iisr, hb_mm, itineraire_s, bis)
    mentions = ordonner_registres(type_iisr, registres, denomination, aire, REFERENCE, jaune)
    return assembler_registres(
        type_iisr,
        hb_mm,
        regles["tete"],
        mentions,
        lambda ep, polices: mesurer_tete_d41(
            type_iisr, regles["tete"], hb_mm, distance, sortie, encarts, ep, polices
        ),
        lambda info, y, w, ep, r_ext: dessiner_tete_d41(info, hb_mm, y, w, ep, r_ext, cote == "gauche"),
        [],
        ajuste,
    )
