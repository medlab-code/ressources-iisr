# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Panneaux D44 et D45 (village étape), D46a et D46b (aires annexes) et D47a à D47d (péage).

Arrêté du 24/11/1967, art. 5-3 ; IISR-5, art. 77, 84-2, 84-3 et 84-6, annexe 11 (p. 99).

Ces panneaux sont faits de registres superposés, avec au-dessus le cartouche du D45 et au-dessous les
panneaux CE des D44, D45 et D46. Le D44 reprend le registre de tête du D41a.
"""

from __future__ import annotations

from collections.abc import Callable
import re

from .cartouches import dessiner_rangee_cartouches, detecter_type_cartouche
from .constantes import DOSSIER_SIGNAUX, STYLES_FOND, UNITES_PAR_MM_REEL
from .d31 import controler_cartouches, registre_italique
from .d32 import registre_aire
from .d41 import dessiner_registre_distance, dessiner_tete_d41, mesurer_registre_distance, mesurer_tete_d41
from .d60 import dessiner_cadre, dessiner_registre, mesurer_registre
from .dimensions import dimensions_panneaux, gamme_superieure, hc_pour_fond, normaliser_panneaux
from .mentions import dessiner_ligne_mention, mesurer_mention, parser_mention
from .symboles import charger_fichier, dessiner_fichier
from .texte import vectoriser_ligne
from .trace import assembler_svg

REFERENCE_VILLAGE = "arrêté du 24/11/1967, art. 5-3 ; IISR-5, art. 77 § B et 84-6, annexe 11 (p. 99)"
REFERENCE_AIRE = "arrêté du 24/11/1967, art. 5-3 ; IISR-5, art. 84-2, annexe 11 (p. 99)"
REFERENCE_PEAGE = "arrêté du 24/11/1967, art. 5-3 ; IISR-5, art. 84-3, annexe 11 (p. 99)"

TYPES_D46: dict[str, dict] = {"D46a": {"fond": "bleu", "hb": 250.0}, "D46b": {"fond": "blanc", "hb": 100.0}}
TYPES_D47: dict[str, dict] = {t: {"hb": 250.0} for t in ("D47a", "D47b", "D47c", "D47d")}
OUVRAGES_D47A = ("section", "pont", "tunnel", "route")
HB_VILLAGE = 250.0

# Côtés des panneaux CE en mm (IISR-1, art. 5-3).
COTES_CE_MM = (350.0, 500.0, 700.0, 900.0, 1050.0, 1200.0, 1500.0)
CE_RE = re.compile(r"CE([0-9]{1,2})([a-f]?)", re.IGNORECASE)
# Route bidirectionnelle (arrêté du 4 septembre 2025) : encarts de la tête.
ENCARTS_D44 = ("E41", "E42", "E43")
IDEOGRAMME_VILLAGE = "ideogrammes/ID28.svg"


def _ep(hc_u: float) -> float:
    """Épaisseur du listel."""
    return 0.10 * hc_u


def _controler_ce(type_iisr: str, codes: list[str], sans_carburant: bool = False) -> list[str]:
    """Rend les chemins des panneaux CE demandés, après contrôle des codes."""
    chemins = []
    for code in codes:
        m = CE_RE.fullmatch(code.strip())
        chemin = f"services/CE{m.group(1)}{m.group(2).lower()}.svg" if m else ""
        if not m or not (DOSSIER_SIGNAUX / chemin).is_file():
            raise ValueError(f"{type_iisr} : panneau CE inconnu {code!r}.")
        if sans_carburant and m.group(1) == "15":
            raise ValueError(f"{type_iisr} : pas de panneau CE15 (carburant) sur ce panneau (IISR-5, art. 77 § B).")
        chemins.append(chemin)
    return chemins


def _rangees_ce(
    type_iisr: str, chemins: list[str], par_rangee: int, w: float, hc_u: float, ajuste: bool
) -> tuple[float, list[list[str]]]:
    """Côté des panneaux CE et composition des rangées sous un panneau de largeur `w`."""
    rangees = [chemins[i : i + par_rangee] for i in range(0, len(chemins), par_rangee)]
    if not rangees:
        return 0.0, rangees
    blanc = 0.25 * hc_u
    nb = max(len(r) for r in rangees)
    if ajuste:
        # Côté exact ; au moins trois colonnes, pour qu'un ou deux CE ne prennent pas toute la largeur.
        colonnes = max(nb, 3)
        return (w - (colonnes - 1) * blanc) / colonnes, rangees
    cotes = [c * UNITES_PAR_MM_REEL for c in COTES_CE_MM]
    admis = [c for c in cotes if nb * c + (nb - 1) * blanc <= w + 0.5]
    if not admis:
        raise ValueError(
            f"{type_iisr} : {nb} panneaux CE de 350 mm ne tiennent pas dans la largeur du panneau "
            f"({w / UNITES_PAR_MM_REEL:.0f} mm)."
        )
    return max(admis), rangees


def assembler(
    type_iisr: str,
    hb_mm: float,
    hc_mm: float,
    infos: list[dict],
    polices: set[str],
    ajuste: bool,
    chemins_ce: list[str] | None = None,
    par_rangee: int = 3,
    cartouches: list[str] | None = None,
) -> tuple[str, dict]:
    """Empile le cartouche, les registres mesurés (avec leur fonction `dessiner`) et les rangées de CE."""
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    ep, r_ext = 0.10 * hc_u, 0.20 * hc_u
    w_total = max(i["w_min"] for i in infos)
    if cartouches:
        # Cartouche composé à la gamme supérieure et posé sur le premier registre (modèle `D45.svg`).
        hc_cart_mm = gamme_superieure(hc_mm)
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

    cote, rangees = _rangees_ce(type_iisr, chemins_ce or [], par_rangee, w_total, hc_u, ajuste)

    balises: list[str] = []
    y_cur = 0.0
    if cartouches:
        balises, _, y_cur, p_cart = dessiner_rangee_cartouches(cartouches, hc_cart_mm, w_total / 2.0, 0.0)
        polices.update(p_cart)
    for idx, info in enumerate(infos):
        if idx > 0:
            y_cur += 0.27 * hc_u
        balises.extend(info["dessiner"](info, y_cur, w_total, ep, r_ext))
        y_cur += info["h_reg"]

    carres: list[tuple[float, float]] = []
    for rangee in rangees:
        y_cur += 0.25 * hc_u
        hauteurs_ce = []
        pas = (w_total - cote) / (len(rangee) - 1) if len(rangee) > 1 else 0.0
        x = 0.0 if len(rangee) > 1 else (w_total - cote) / 2.0
        for chemin in rangee:
            larg, haut, _, _ = charger_fichier(chemin)
            hauteurs_ce.append(cote * haut / larg)
            carres.append((cote, hauteurs_ce[-1]))
            balises.extend(dessiner_fichier(chemin, x, y_cur, cote))
            x += pas
        y_cur += max(hauteurs_ce)

    larg_mm = w_total / UNITES_PAR_MM_REEL
    haut_mm = y_cur / UNITES_PAR_MM_REEL
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": sorted(polices - {""}),
        "hb_mm": hb_mm,
        "hc_mm": [hc_mm],
        "dimensions_panneaux_mm": dimensions_panneaux([(w_total, i["h_reg"]) for i in infos] + carres),
    }
    return assembler_svg(larg_mm, haut_mm, balises), meta


def _registre_village(type_iisr: str, nom: str, hc_mm: float, polices: set[str]) -> dict:
    """Nom du village en capitales, puis idéogramme ID28 et « village étape » (fond blanc)."""
    spec = parser_mention(nom)
    if not spec.texte or spec.italique or spec.distance or spec.avant or spec.apres:
        raise ValueError(f"{type_iisr} : nom de village invalide {nom!r} ({REFERENCE_VILLAGE}).")
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    w_nom, _, _, data = mesurer_mention(spec, "blanc", hc_mm)
    polices.update(data["polices"])
    police = str(STYLES_FOND["blanc"]["police_italique"])
    d, (xmin, _, xmax, _), _ = vectoriser_ligne(police, "village étape", hc_u)
    polices.add(police)
    cote_id = 1.4 * hc_u
    w_ligne2 = cote_id + 0.65 * hc_u + xmax - xmin

    def dessiner(info: dict, y: float, w: float, ep: float, r_ext: float) -> list[str]:
        balises = dessiner_cadre("blanc", y, w, info["h_reg"], ep, r_ext)
        x = ep + 0.5 * hc_u
        base = y + ep + info["ajout"] / 2.0 + 1.75 * hc_u
        balises.extend(dessiner_ligne_mention(data, "blanc", x, None, base - hc_u / 2.0))
        base += 1.88 * hc_u
        balises.extend(dessiner_fichier(IDEOGRAMME_VILLAGE, x, base - hc_u / 2.0 - cote_id / 2.0, cote_id))
        balises.append(
            f'  <path fill="{STYLES_FOND["blanc"]["texte"]}" stroke="none" '
            f'transform="translate({x + cote_id + 0.65 * hc_u - xmin:.1f},{base:.1f})" d="{d}" />'
        )
        return balises

    return {
        "w_min": 2.0 * _ep(hc_u) + hc_u + max(w_nom, w_ligne2), "h_reg": 2.0 * _ep(hc_u) + 4.28 * hc_u,
        "ajout": 0.0, "dessiner": dessiner,
    }  # fmt: skip


def _registre_distance(type_iisr: str, distance: str, fond: str, hc_mm: float, polices: set[str]) -> dict:
    """Registre de distance, unité réduite."""
    ep = _ep(hc_mm * UNITES_PAR_MM_REEL)
    info = mesurer_registre_distance(type_iisr, distance, fond, hc_mm, ep, polices, unite_reduite=True)
    info["dessiner"] = dessiner_registre_distance
    return info


def _registre_texte(reg, hb_mm: float, hc_mm: float, polices: set[str]) -> dict:
    """Registre de lignes italiques centrées."""
    info = mesurer_registre(reg, hb_mm, _ep(hc_mm * UNITES_PAR_MM_REEL), polices)
    dessiner: Callable = lambda i, y, w, ep, r_ext: dessiner_registre(i, y, w, ep, r_ext, centre=True)
    info["dessiner"] = dessiner
    return info


def _exiger_distance(type_iisr: str, distance: str | None, reference: str) -> None:
    if distance is None:
        raise ValueError(f"{type_iisr} : la distance est obligatoire ({reference}).")


def generer_d44(
    nom: str,
    distance: str | None,
    ce: list[str],
    sortie: str | None = None,
    hb_mm: float | None = None,
    ajuste: bool = False,
    encarts: list[str] | None = None,
) -> tuple[str, dict]:
    """Génère un panneau D44 ; `sortie` : numéro de sortie facultatif ; `ce` : 3 ou 6 codes CE.

    `encarts` : route à la place de la sortie, sur route bidirectionnelle. La figure de l'arrêté du
    4 septembre 2025 y montre un CE15 dans la seconde rangée ; il reste exclu des trois premiers.
    """
    encarts = encarts or []
    if encarts:
        if sortie is not None:
            raise ValueError(f"D44 : numéro de sortie ou route en encart, pas les deux ({REFERENCE_VILLAGE}).")
        controler_cartouches("D44", encarts, ENCARTS_D44, "encart", REFERENCE_VILLAGE)
    _exiger_distance("D44", distance, REFERENCE_VILLAGE)
    if len(ce) not in (3, 6):
        raise ValueError(f"D44 : il faut 3 ou 6 panneaux CE, pas {len(ce)} ({REFERENCE_VILLAGE}).")
    chemins = _controler_ce("D44", ce[:3], sans_carburant=True)
    chemins += _controler_ce("D44", ce[3:], sans_carburant=not encarts)
    hb_mm = HB_VILLAGE if hb_mm is None else hb_mm
    hc_mm = hc_pour_fond(hb_mm, "blanc")
    polices: set[str] = set()
    tete = mesurer_tete_d41(
        "D44", "blanc", hb_mm, distance, sortie, encarts, _ep(hc_mm * UNITES_PAR_MM_REEL), polices, unite_reduite=True
    )
    tete["dessiner"] = lambda i, y, w, ep, r_ext: dessiner_tete_d41(i, hb_mm, y, w, ep, r_ext, False)
    infos = [tete, _registre_village("D44", nom, hc_mm, polices)]
    return assembler("D44", hb_mm, hc_mm, infos, polices, ajuste, chemins)


def generer_d45(
    nom: str,
    cartouches: list[str],
    distance: str | None,
    ce: list[str],
    hb_mm: float | None = None,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau D45 : cartouche E42 (E41 en plus admis), village, distance en km et 3 CE."""
    _exiger_distance("D45", distance, REFERENCE_VILLAGE)
    if not distance.strip().endswith("km"):
        raise ValueError(f"D45 : la distance est en kilomètres ({REFERENCE_VILLAGE}).")
    controler_cartouches("D45", cartouches, ("E41", "E42"), "cartouche", REFERENCE_VILLAGE)
    if "E42" not in [detecter_type_cartouche(c) for c in cartouches]:
        raise ValueError(f"D45 : un cartouche E42 est obligatoire ({REFERENCE_VILLAGE}).")
    if len(ce) != 3:
        raise ValueError(f"D45 : il faut exactement 3 panneaux CE, pas {len(ce)} ({REFERENCE_VILLAGE}).")
    chemins = _controler_ce("D45", ce, sans_carburant=True)
    hb_mm = HB_VILLAGE if hb_mm is None else hb_mm
    hc_mm = hc_pour_fond(hb_mm, "blanc")
    polices: set[str] = set()
    infos = [
        _registre_village("D45", nom, hc_mm, polices),
        _registre_distance("D45", distance, "blanc", hc_mm, polices),
    ]
    return assembler("D45", hb_mm, hc_mm, infos, polices, ajuste, chemins, cartouches=cartouches)


def generer_d46(
    type_iisr: str,
    texte: str,
    distance: str | None,
    ce: list[str] | None = None,
    hb_mm: float | None = None,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau D46a ou D46b ; `texte` : « aire de … » ; `ce` : de 0 à 8 codes CE."""
    regles = TYPES_D46[type_iisr]
    ce = ce or []
    _exiger_distance(type_iisr, distance, REFERENCE_AIRE)
    if len(ce) > 8:
        raise ValueError(f"{type_iisr} : au plus 8 panneaux CE ({REFERENCE_AIRE}).")
    chemins = _controler_ce(type_iisr, ce)
    fond = regles["fond"]
    reg = registre_aire(type_iisr, fond, texte, REFERENCE_AIRE)
    hb_mm = regles["hb"] if hb_mm is None else hb_mm
    hc_mm = hc_pour_fond(hb_mm, fond)
    polices: set[str] = set()
    infos = [
        _registre_texte(reg, hb_mm, hc_mm, polices),
        _registre_distance(type_iisr, distance, fond, hc_mm, polices),
    ]
    return assembler(type_iisr, hb_mm, hc_mm, infos, polices, ajuste, chemins, par_rangee=4)


def generer_d47(
    type_iisr: str,
    distance: str | None = None,
    fond: str = "bleu",
    ouvrage: str = "section",
    complement: str | None = None,
    hb_mm: float | None = None,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau D47a à D47d.

    `ouvrage` : section, pont, tunnel ou route (D47a). `complement` : deuxième ligne facultative (mode de
    péage sur le D47a, nom de la gare sur le D47b). `fond` blanc : hors voiries à statut autoroutier.
    """
    if fond not in ("bleu", "blanc"):
        raise ValueError(f"{type_iisr} : fond bleu ou blanc, pas {fond!r} ({REFERENCE_PEAGE}).")
    if type_iisr == "D47d":
        if distance is not None:
            raise ValueError(f"D47d : pas de distance sur ce panneau ({REFERENCE_PEAGE}).")
    else:
        _exiger_distance(type_iisr, distance, REFERENCE_PEAGE)
    if complement is not None and type_iisr not in ("D47a", "D47b"):
        raise ValueError(f"{type_iisr} : pas de deuxième ligne sur ce panneau ({REFERENCE_PEAGE}).")
    if ouvrage not in OUVRAGES_D47A:
        raise ValueError(f"{type_iisr} : ouvrage inconnu {ouvrage!r} ({', '.join(OUVRAGES_D47A)}).")
    texte = {
        "D47a": f"{ouvrage} à péage",
        "D47b": "gare de péage",
        "D47c": "péage",
        "D47d": "fin de\nsection à péage\nen flux libre",
    }[type_iisr]
    if complement:
        texte += "\n" + complement
    reg = registre_italique(type_iisr, fond, texte, REFERENCE_PEAGE)

    hb_mm = TYPES_D47[type_iisr]["hb"] if hb_mm is None else hb_mm
    hc_mm = hc_pour_fond(hb_mm, fond)
    polices: set[str] = set()
    infos = [_registre_texte(reg, hb_mm, hc_mm, polices)]
    if distance is not None:
        infos.append(_registre_distance(type_iisr, distance, fond, hc_mm, polices))
    return assembler(type_iisr, hb_mm, hc_mm, infos, polices, ajuste)
