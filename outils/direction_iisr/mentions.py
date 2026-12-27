# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Analyse, mesure et dessin d'une ligne de mention."""

from __future__ import annotations

from dataclasses import dataclass, field
import re

from .cartouches import construire_cartouche_elements
from .constantes import STYLES_FOND, UNITES_PAR_MM_REEL
from .dimensions import gamme_inferieure
from .symboles import SYMBOLES, charger_symbole, dessiner_symbole
from .texte import vectoriser_ligne

# Élément hors texte (encart de cartouche `[…]` ou symbole `{…}`) en début ou en fin de mention.
_ELEMENT = r"(?:\[(?P<encart>[^\]]+)\]|\{(?P<symbole>[A-Za-z0-9]+)\})"
ELEMENT_DEBUT_RE = re.compile(rf"^{_ELEMENT}\s*")
ELEMENT_FIN_RE = re.compile(rf"\s*{_ELEMENT}$")


@dataclass
class MentionSpec:
    texte: str
    italique: bool = False
    secondaire: bool = False
    distance: str | None = None
    # Éléments hors texte, de gauche à droite : ("encart", numéro) ou ("symbole", code).
    avant: list[tuple[str, str]] = field(default_factory=list)
    apres: list[tuple[str, str]] = field(default_factory=list)


def parser_mention(brut: str) -> MentionSpec:
    """Analyse une mention compacte (ex. « ~[A 31] LYON:18 », « {SU2} AUTUN », « ~~Zone nord »)."""
    s = brut.strip()
    italique = False
    secondaire = False
    if s.startswith("~~"):
        italique = True
        secondaire = True
        s = s[2:].strip()
    elif s.startswith("~"):
        italique = True
        s = s[1:].strip()

    distance: str | None = None
    if ":" in s:
        gauche, droite = s.rsplit(":", 1)
        if re.fullmatch(r"\d+(?:[.,]\d+)?(?:\s*(?:km|m))?", droite.strip(), re.I):
            s = gauche.strip()
            distance = droite.strip()

    def element(m: re.Match) -> tuple[str, str]:
        if m.group("encart") is not None:
            return ("encart", m.group("encart").strip())
        code = m.group("symbole").upper()
        if code not in SYMBOLES:
            raise ValueError(f"Symbole inconnu : {code!r} (attendu : {', '.join(SYMBOLES)})")
        return ("symbole", code)

    avant: list[tuple[str, str]] = []
    apres: list[tuple[str, str]] = []
    while m := ELEMENT_DEBUT_RE.match(s):
        avant.append(element(m))
        s = s[m.end() :]
    while m := ELEMENT_FIN_RE.search(s):
        apres.insert(0, element(m))
        s = s[: m.start()]

    return MentionSpec(
        texte=s.strip(),
        italique=italique,
        secondaire=secondaire,
        distance=distance,
        avant=avant,
        apres=apres,
    )


def mesurer_mention(
    spec: MentionSpec,
    fond: str,
    hc_mm: float,
) -> tuple[float, float, str, dict]:
    """Mesure une ligne de mention (encarts, symboles, texte, distance) et prépare ses données."""
    style = STYLES_FOND[fond]
    fond_hex = str(style["fond"])
    hc_ligne_mm = gamme_inferieure(hc_mm) if spec.secondaire else hc_mm
    h_cap_u = hc_ligne_mm * UNITES_PAR_MM_REEL
    hc_ref_u = hc_mm * UNITES_PAR_MM_REEL
    cle_police = str(style["police_italique"] if spec.italique else style["police_droite"])
    polices_utilisees: set[str] = set()

    def mesurer(genre: str, valeur: str) -> dict:
        if genre == "symbole":
            larg, haut, _, _ = charger_symbole(valeur)
            h_sym = 1.50 * h_cap_u
            return {"type": "symbole", "code": valeur, "w": larg * h_sym / haut, "h": h_sym}
        _, w_e, h_e, _, p_e = construire_cartouche_elements(
            valeur, hc_ligne_mm, mode="encart", fond_parent=fond_hex, echelle_texte=0.78
        )
        polices_utilisees.update({p_e} - {""})
        return {"type": "encart", "num": valeur, "w": w_e, "h": h_e, "hc_mm": hc_ligne_mm}

    elements = [mesurer(*e) for e in spec.avant]
    if spec.texte:
        d_txt, (xmin, _, xmax, _), _ = vectoriser_ligne(cle_police, spec.texte, h_cap_u, reduire_petits_mots=True)
        polices_utilisees.add(cle_police)
        elements.append({"type": "texte", "d": d_txt, "xmin": xmin, "w": xmax - xmin, "h": h_cap_u})
    elements += [mesurer(*e) for e in spec.apres]
    if not elements:
        raise ValueError("Mention vide (ni texte, ni symbole, ni encart).")

    info_dist = None
    if spec.distance:
        # La distance d'une mention italique est composée dans la même police L4.
        polices_utilisees.add(cle_police)
        d_dist, (dmin, _, dmax, _), _ = vectoriser_ligne(cle_police, spec.distance, h_cap_u)
        info_dist = (d_dist, dmin, dmax - dmin)

    gap_encart = 0.42 * hc_ref_u
    largeur = sum(e["w"] for e in elements) + gap_encart * (len(elements) - 1)
    # Un symbole déborde de part et d'autre de la ligne sans en augmenter la hauteur.
    h_vis = max([h_cap_u] + [e["h"] for e in elements if e["type"] == "encart"])
    data = {
        "spec": spec,
        "h_cap_u": h_cap_u,
        "elements": elements,
        "largeur": largeur,
        "gap_encart": gap_encart,
        "a_symbole": any(e["type"] == "symbole" for e in elements),
        "info_dist": info_dist,
        "polices": polices_utilisees,
    }
    return largeur, h_vis, cle_police, data


def dessiner_ligne_mention(
    data: dict,
    fond: str,
    x_gauche: float,
    x_droite_dist: float | None,
    centre_y: float,
) -> list[str]:
    """Émet les balises SVG d'une ligne de mention alignée sur `centre_y`."""
    style = STYLES_FOND[fond]
    fond_hex = str(style["fond"])
    texte_hex = str(style["texte"])
    ty = centre_y + float(data["h_cap_u"]) / 2.0
    balises: list[str] = []
    x_cur = x_gauche

    for elem in data["elements"]:
        if elem["type"] == "texte":
            tx = x_cur - float(elem["xmin"])
            balises.append(f'  <path fill="{texte_hex}" stroke="none" transform="translate({tx:.1f},{ty:.1f})" d="{elem["d"]}" />')
        elif elem["type"] == "symbole":
            balises.extend(dessiner_symbole(elem["code"], x_cur, centre_y - elem["h"] / 2.0, elem["h"]))
        else:
            b_e, _, _, _, _ = construire_cartouche_elements(
                elem["num"],
                float(elem["hc_mm"]),
                x0=x_cur,
                y0=centre_y - float(elem["h"]) / 2.0,
                mode="encart",
                fond_parent=fond_hex,
                echelle_texte=0.78,
            )
            balises.extend(b_e)
        x_cur += float(elem["w"]) + float(data["gap_encart"])

    if data["info_dist"] and x_droite_dist is not None:
        d_dist, dmin, w_dist = data["info_dist"]
        dtx = x_droite_dist - w_dist - dmin
        balises.append(f'  <path fill="{texte_hex}" stroke="none" transform="translate({dtx:.1f},{ty:.1f})" d="{d_dist}" />')

    return balises
