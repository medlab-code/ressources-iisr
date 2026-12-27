# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Fins d'itinéraire D69a et D69b, et signalisation complémentaire D71 à D79b.

Arrêté du 24/11/1967, art. 5-3 § H et I ; IISR-5, art. 83-8, 83-9, 84-4 et 84-5, annexes 15 et 16 (p. 101 et 102).

Les cotes sont en multiples de Hb (de Hc pour les D74), mesurées depuis le bord intérieur des registres.
Quand la largeur normalisée dépasse celle du contenu, le supplément est partagé à gauche et à droite.
"""

from __future__ import annotations

from collections.abc import Callable
import math
import re

from .cartouches import construire_cartouche_elements, detecter_type_cartouche
from .constantes import BLEU, CONTOUR, JAUNE, ORDRE_COULEURS, STYLES_FOND, UNITES_PAR_MM_REEL
from .d31 import controler_cartouches
from .d41 import dessiner_registre_distance, mesurer_registre_distance
from .d42 import BlocD42, dessiner_pile_blocs_d42, mesurer_pile_blocs_d42
from .d44 import assembler
from .d60 import RegistreD60, controler_registres, dessiner_cadre, dessiner_registre, mesurer_registre
from .dimensions import hc_pour_fond
from .mentions import dessiner_ligne_mention, mesurer_mention, parser_mention
from .sortie import dessiner_sortie, mesurer_sortie
from .symboles import charger_fichier, charger_symbole, dessiner_symbole
from .texte import vectoriser_ligne
from .trace import barre_de_sortie, chemin_rect_arrondi

TYPES_D70: dict[str, dict] = {
    "D69a": {"hb": 100.0}, "D69b": {"hb": 100.0}, "D71": {"hb": 250.0}, "D72": {"hb": 250.0},
    "D73": {"hb": 250.0}, "D74a": {"hb": 250.0}, "D74b": {"hb": 250.0}, "D79a": {"hb": 250.0},
    "D79b": {"hb": 100.0},
}  # fmt: skip
REFERENCE_FIN = "arrêté du 24/11/1967, art. 5-3 § H ; IISR-5, art. 84-4 et 84-5, annexe 15 (p. 101)"
REFERENCE = "arrêté du 24/11/1967, art. 5-3 § I ; IISR-5, art. 83-9, annexe 16 (p. 102)"
NUMERO_SU1_RE = re.compile(r"[0-9]{1,3}")
FONDS_MENTIONS = ("bleu", "vert", "blanc")

# Dessin du symbole d'échangeur `SE3.svg` sans son fond bleu : origine et dimensions dans les unités du fichier.
FICHIER_SE3 = "symboles/su-se/SE3.svg"
SE3_X, SE3_Y, SE3_LARGEUR, SE3_HAUTEUR = 3017.0, 9240.0, 14984.0, 9363.0


def _hb(type_iisr: str, hb_mm: float | None) -> tuple[float, float]:
    """Hb en mm (valeur par défaut du type) et en unités SVG."""
    hb_mm = TYPES_D70[type_iisr]["hb"] if hb_mm is None else hb_mm
    return hb_mm, hb_mm * UNITES_PAR_MM_REEL


def _registre(
    fond: str, ep: float, w_int: float, h_int: float, contenu: Callable[[float, float], list[str]], barre: float = 0.0
) -> dict:
    """Registre dont `contenu(x, y)` dessine l'intérieur depuis son coin haut-gauche.

    Le contenu, de largeur `w_int` marges comprises, est centré dans le registre. `barre` : largeur de la
    barre rouge de fin d'itinéraire, mesurée sur les bords (0 : pas de barre).
    """

    def dessiner(info: dict, y: float, w: float, ep: float, r_ext: float) -> list[str]:
        balises = dessiner_cadre(fond, y, w, info["h_reg"], ep, r_ext)
        balises.extend(contenu((w - w_int) / 2.0, y + ep + info["ajout"] / 2.0))
        if barre:
            balises.append(barre_de_sortie(ep, y + ep, w - 2 * ep, info["h_reg"] - 2 * ep, barre, r_ext - ep))
        return balises

    return {"w_min": 2.0 * ep + w_int, "h_reg": 2.0 * ep + h_int, "ajout": 0.0, "dessiner": dessiner}


def _texte(police: str, texte: str, cap_u: float) -> tuple[str, float, float]:
    """Ligne vectorisée : (tracé, abscisse gauche du dessin, largeur du dessin)."""
    d, (xmin, _, xmax, _), _ = vectoriser_ligne(police, texte, cap_u)
    return d, xmin, xmax - xmin


def _ecrire(ligne: tuple[str, float, float], x: float, base: float, couleur: str) -> str:
    d, xmin, _ = ligne
    return f'  <path fill="{couleur}" stroke="none" transform="translate({x - xmin:.1f},{base:.1f})" d="{d}" />'


def _italique(fond: str, texte: str, hb_u: float, polices: set[str]) -> tuple[str, float, float]:
    police = str(STYLES_FOND[fond]["police_italique"])
    polices.add(police)
    return _texte(police, texte, hb_u)


def _deux_points(hb_u: float) -> tuple[float, Callable[[float, float], list[str]]]:
    """Deux-points italiques : les polices L4 ne les ont pas, ils sont faits de deux points (`D71.svg`).

    Rend la largeur et une fonction de dessin depuis le bord gauche et la ligne de base.
    """
    police = str(STYLES_FOND["blanc"]["police_italique"])
    d, (xmin, ymin, xmax, _), _ = vectoriser_ligne(police, ".", hb_u)
    montee = 0.70 * hb_u + ymin  # le point du haut atteint 0,70 Hb
    biais = montee * math.tan(math.radians(10.5))  # pente de la police
    point = (d, xmin, xmax - xmin)

    def dessiner(x: float, base: float) -> list[str]:
        return [_ecrire(point, x, base, CONTOUR), _ecrire(point, x + biais, base - montee, CONTOUR)]

    return point[2] + biais, dessiner


def _su1(type_iisr: str, numero: str, h: float, polices: set[str]) -> tuple[float, Callable[[float, float], list[str]]]:
    """Symbole SU1 de hauteur `h` : largeur et fonction de dessin depuis le coin haut-gauche."""
    if not NUMERO_SU1_RE.fullmatch(numero.strip()):
        raise ValueError(f"{type_iisr} : numéro d'itinéraire « S » invalide {numero!r} (1 à 3 chiffres).")
    # Composé sans espace : les approches de L2 donnent le blanc du modèle entre « S » et le numéro.
    ligne = _texte("L2", f"S{numero.strip()}", 0.72 * h)
    polices.add("L2")
    w = ligne[2] + 0.62 * h

    def dessiner(x: float, y: float) -> list[str]:
        boite = f'  <path fill="{CONTOUR}" stroke="none" d="{chemin_rect_arrondi(x, y, w, h, 0.0)}" />'
        return [boite, _ecrire(ligne, x + 0.31 * h, y + 0.86 * h, JAUNE)]

    return w, dessiner


def _su2(hb_u: float) -> tuple[float, Callable[[float, float], list[str]]]:
    """Symbole SU2 « Bis » de 2,5 Hb de haut."""
    larg, haut, _, _ = charger_symbole("SU2")
    h = 2.5 * hb_u
    return larg * h / haut, lambda x, y: dessiner_symbole("SU2", x, y, h)


def generer_d69a(numero: str, hb_mm: float | None = None, ajuste: bool = False) -> tuple[str, dict]:
    """Fin d'itinéraire « S » : symbole SU1 centré sur fond jaune, barré de rouge."""
    hb_mm, hb_u = _hb("D69a", hb_mm)
    ep = 0.10 * hb_u
    polices: set[str] = set()
    w_su, su = _su1("D69a", numero, 2.45 * hb_u, polices)
    registre = _registre(
        "jaune", ep, w_su + 10.0 * hb_u, 3.4 * hb_u,
        lambda x, y: su(x + 5.0 * hb_u, y + (3.4 - 2.45) / 2.0 * hb_u), barre=0.26 * hb_u,
    )  # fmt: skip
    return assembler("D69a", hb_mm, hb_mm, [registre], polices, ajuste)


def generer_d69b(
    registre: RegistreD60 | None = None, hb_mm: float | None = None, ajuste: bool = False
) -> tuple[str, dict]:
    """Fin d'itinéraire « Bis » ; `registre` : confirmation facultative, composée comme un D61."""
    if registre is not None:
        controler_registres("D69b", [registre], FONDS_MENTIONS, distances=True)
    hb_mm, hb_u = _hb("D69b", hb_mm)
    hc_max_mm = max(hb_mm, hc_pour_fond(hb_mm, registre.fond)) if registre else hb_mm
    ep = 0.10 * hc_max_mm * UNITES_PAR_MM_REEL
    polices: set[str] = set()
    w_su, su = _su2(hb_u)
    lignes = [_italique("jaune", t, hb_u, polices) for t in ("Fin d'itinéraire", "Bis")]
    w_txt = max(l[2] for l in lignes)
    x_txt = 0.5 * hb_u + w_su + 1.0 * hb_u

    def contenu(x: float, y: float) -> list[str]:
        balises = su(x + 0.5 * hb_u, y + 0.5 * hb_u)
        base = y + 1.5 * hb_u  # bloc de 2,5 Hb centré dans 3,5 Hb
        for ligne in lignes:
            balises.append(_ecrire(ligne, x + x_txt + (w_txt - ligne[2]) / 2.0, base, CONTOUR))
            base += 1.5 * hb_u
        return balises

    infos = [_registre("jaune", ep, x_txt + w_txt + 0.5 * hb_u, 3.5 * hb_u, contenu, barre=0.26 * hb_u)]
    if registre is not None:
        info = mesurer_registre(registre, hb_mm, ep, polices)
        info["dessiner"] = dessiner_registre
        infos.append(info)
    svg, meta = assembler("D69b", hb_mm, hc_max_mm, infos, polices, ajuste)
    meta["hc_mm"] = sorted({hb_mm, hc_max_mm})
    return svg, meta


def generer_d71(mentions: list[str], hb_mm: float | None = None, ajuste: bool = False) -> tuple[str, dict]:
    """« prochaine sortie : » puis de 1 à 3 mentions, sur fond blanc."""
    if not 1 <= len(mentions) <= 3:
        raise ValueError(f"D71 : de 1 à 3 mentions, pas {len(mentions)} ({REFERENCE}).")
    controler_registres("D71", [RegistreD60("blanc", mentions)], ("blanc",), distances=False)
    hb_mm, hb_u = _hb("D71", hb_mm)
    ep = 0.10 * hb_u
    polices: set[str] = set()
    titre = _italique("blanc", "prochaine sortie", hb_u, polices)
    w_points, points = _deux_points(hb_u)
    lignes = []
    for brut in mentions:
        largeur, _, _, data = mesurer_mention(parser_mention(brut), "blanc", hb_mm)
        polices.update(data["polices"])
        lignes.append((largeur, data))
    w = max(titre[2] + 0.3 * hb_u + w_points, *(l[0] for l in lignes))

    def contenu(x: float, y: float) -> list[str]:
        x += 0.5 * hb_u
        base = y + 1.5 * hb_u
        balises = [
            _ecrire(titre, x, base, CONTOUR),
            *points(x + titre[2] + 0.3 * hb_u, base),
        ]
        base += 2.0 * hb_u
        for _, data in lignes:
            balises.extend(dessiner_ligne_mention(data, "blanc", x, None, base - hb_u / 2.0))
            base += 1.5 * hb_u
        return balises

    h = (0.5 + 1.0 + 2.0 + 1.5 * (len(lignes) - 1) + 0.5) * hb_u
    return assembler("D71", hb_mm, hb_mm, [_registre("blanc", ep, w + hb_u, h, contenu)], polices, ajuste)


def generer_d72(
    nom: str,
    sorties: list[str],
    hb_mm: float | None = None,
    cote: str = "droite",
    ajuste: bool = False,
) -> tuple[str, dict]:
    """« accès à » une agglomération, puis ses sorties de haut en bas."""
    _controler_cote("D72", cote)
    nom = nom.strip().lstrip("~").strip()
    if not nom:
        raise ValueError(f"D72 : nom d'agglomération vide ({REFERENCE}).")
    if len(sorties) < 2:
        raise ValueError(f"D72 : au moins 2 sorties ({REFERENCE}).")
    hb_mm, hb_u = _hb("D72", hb_mm)
    ep = 0.10 * hb_u
    polices: set[str] = set()
    titre = _italique("blanc", "accès à", hb_u, polices)
    ligne_nom = _italique("blanc", nom, hb_u, polices)
    w_points, points = _deux_points(hb_u)
    symboles = [mesurer_sortie(n, hb_mm) for n in sorties]
    for s in symboles:
        polices.update(s["polices"])
    w = max(titre[2], ligne_nom[2] + 0.3 * hb_u + w_points, *(s["w"] for s in symboles))
    y_symboles = (0.5 + 1.0 + 1.5 + 1.0) * hb_u
    pas = symboles[0]["h"] + 0.4 * hb_u

    def contenu(x: float, y: float) -> list[str]:
        x += 0.5 * hb_u
        balises = [
            _ecrire(titre, x, y + 1.5 * hb_u, CONTOUR),
            _ecrire(ligne_nom, x, y + 3.0 * hb_u, CONTOUR),
            *points(x + ligne_nom[2] + 0.3 * hb_u, y + 3.0 * hb_u),
        ]
        for rang, symbole in enumerate(symboles):
            balises.extend(dessiner_sortie(symbole, x, y + y_symboles + rang * pas, cote == "gauche"))
        return balises

    h = y_symboles + len(symboles) * pas - 0.4 * hb_u + 0.5 * hb_u
    return assembler("D72", hb_mm, hb_mm, [_registre("blanc", ep, w + hb_u, h, contenu)], polices, ajuste)


def _controler_cote(type_iisr: str, cote: str) -> None:
    if cote not in ("droite", "gauche"):
        raise ValueError(f"{type_iisr} : côté inconnu {cote!r} (droite ou gauche).")


def _registre_distance(
    type_iisr: str, distance: str | None, fond: str, hc_mm: float, ep: float, polices: set[str]
) -> dict:
    if distance is None:
        raise ValueError(f"{type_iisr} : la distance est obligatoire ({REFERENCE}).")
    info = mesurer_registre_distance(type_iisr, distance, fond, hc_mm, ep, polices, unite_reduite=False)
    info["dessiner"] = dessiner_registre_distance
    return info


def generer_d73(
    sortie: str,
    distance: str | None,
    hb_mm: float | None = None,
    cote: str = "droite",
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Symbole de sortie, puis registre de distance, sur fond blanc."""
    _controler_cote("D73", cote)
    hb_mm, hb_u = _hb("D73", hb_mm)
    ep = 0.10 * hb_u
    symbole = mesurer_sortie(sortie, hb_mm)
    polices: set[str] = set(symbole["polices"])
    tete = _registre(
        "blanc", ep, symbole["w"] + hb_u, symbole["h"] + 1.5 * hb_u,
        lambda x, y: dessiner_sortie(symbole, x + 0.5 * hb_u, y + 0.75 * hb_u, cote == "gauche"),
    )  # fmt: skip
    infos = [tete, _registre_distance("D73", distance, "blanc", hb_mm, ep, polices)]
    return assembler("D73", hb_mm, hb_mm, infos, polices, ajuste)


def _dessiner_se3(x: float, y: float, h: float) -> list[str]:
    """Symbole d'échangeur SE3 de hauteur `h`, sans le fond du fichier."""
    _, _, _, traces = charger_fichier(FICHIER_SE3)
    transformation = f"translate({x:.1f},{y:.1f}) scale({h / SE3_HAUTEUR:.6f}) translate({-SE3_X:g},{-SE3_Y:g})"
    return [
        f'  <g transform="{transformation}" stroke-width="28.222">',
        *(t for t in traces if f'fill="{BLEU}"' not in t),
        "  </g>",
    ]


def generer_d74(
    type_iisr: str,
    distance: str | None,
    encarts: list[str] | None = None,
    hb_mm: float | None = None,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un D74a (symbole SE3 et 1 ou 2 encarts E42) ou un D74b (symbole SE3 seul)."""
    encarts = encarts or []
    if type_iisr == "D74b" and encarts:
        raise ValueError(f"D74b : pas de cartouche sur ce panneau ({REFERENCE}).")
    if type_iisr == "D74a":
        if not 1 <= len(encarts) <= 2:
            raise ValueError(f"D74a : il faut 1 ou 2 cartouches E42 ({REFERENCE}).")
        controler_cartouches(type_iisr, encarts, ("E42",), "cartouche", REFERENCE)
    hb_mm, _ = _hb(type_iisr, hb_mm)
    hc_mm = hc_pour_fond(hb_mm, "bleu")
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    ep = 0.10 * hc_u
    polices: set[str] = set()
    h_se3 = 2.5 * hc_u
    w_se3 = SE3_LARGEUR / SE3_HAUTEUR * h_se3
    cartouches = []
    for numero in encarts:
        code = detecter_type_cartouche(numero)
        _, w, h, _, police = construire_cartouche_elements(numero, hc_mm, type_force=code, mode="registre")
        polices.add(police)
        cartouches.append((numero, code, w, h))
    w_int = w_se3 + hc_u
    if cartouches:
        w_int += 0.8 * hc_u + sum(c[2] for c in cartouches) + 0.5 * hc_u * (len(cartouches) - 1)

    def contenu(x: float, y: float) -> list[str]:
        x += 0.5 * hc_u
        balises = _dessiner_se3(x, y + 0.5 * hc_u, h_se3)
        x += w_se3 + 0.8 * hc_u
        for numero, code, w, h in cartouches:
            b, *_ = construire_cartouche_elements(
                numero, hc_mm, x0=x, y0=y + 1.75 * hc_u - h / 2.0, type_force=code, mode="registre"
            )
            balises.extend(b)
            x += w + 0.5 * hc_u
        return balises

    infos = [
        _registre("bleu", ep, w_int, 3.5 * hc_u, contenu),
        _registre_distance(type_iisr, distance, "bleu", hc_mm, ep, polices),
    ]
    return assembler(type_iisr, hb_mm, hc_mm, infos, polices, ajuste)


def generer_d79a(
    registres: list[RegistreD60], numero: str, hb_mm: float | None = None, ajuste: bool = False
) -> tuple[str, dict]:
    """Mentions de l'itinéraire principal, puis « suivre » et le symbole SU1 sur fond jaune."""
    controler_registres("D79a", registres, FONDS_MENTIONS, distances=False)
    hb_mm, hb_u = _hb("D79a", hb_mm)
    hcs = sorted({hb_mm, *(hc_pour_fond(hb_mm, r.fond) for r in registres)})
    ep = 0.10 * hcs[-1] * UNITES_PAR_MM_REEL
    polices: set[str] = set()
    suivre = _italique("jaune", "suivre", hb_u, polices)
    w_su, su = _su1("D79a", numero, 1.8 * hb_u, polices)
    x_su = 0.5 * hb_u + suivre[2] + 0.85 * hb_u

    def contenu(x: float, y: float) -> list[str]:
        return [
            _ecrire(suivre, x + 0.5 * hb_u, y + (2.3 + 1.0) / 2.0 * hb_u, CONTOUR),
            *su(x + x_su, y + (2.3 - 1.8) / 2.0 * hb_u),
        ]

    infos = []
    for reg in sorted(registres, key=lambda r: ORDRE_COULEURS[r.fond]):
        info = mesurer_registre(reg, hb_mm, ep, polices)
        info["dessiner"] = dessiner_registre
        infos.append(info)
    infos.append(_registre("jaune", ep, x_su + w_su + 0.5 * hb_u, 2.3 * hb_u, contenu))
    svg, meta = assembler("D79a", hb_mm, hcs[-1], infos, polices, ajuste)
    meta["hc_mm"] = hcs
    return svg, meta


def generer_d79b(
    mentions: list[str],
    suivre: RegistreD60,
    hb_mm: float | None = None,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Itinéraire « Bis » sur fond jaune, puis la mention à suivre sur fond blanc.

    `suivre` : une seule mention ; fond bleu ou vert en encart, fond blanc en texte noir.
    """
    controler_registres("D79b", [RegistreD60("jaune", mentions)], ("jaune",), distances=False)
    if suivre.fond not in FONDS_MENTIONS:
        raise ValueError(f"D79b : fond {suivre.fond} interdit pour la mention à suivre ({REFERENCE}).")
    if len(suivre.mentions) != 1 or parser_mention(suivre.mentions[0]).distance:
        raise ValueError(f"D79b : une seule mention à suivre, sans distance ({REFERENCE}).")
    hb_mm, hb_u = _hb("D79b", hb_mm)
    hc_suivre_mm = hc_pour_fond(hb_mm, suivre.fond)
    hc_max_mm = max(hb_mm, hc_suivre_mm)
    ep = 0.10 * hc_max_mm * UNITES_PAR_MM_REEL
    polices: set[str] = set()
    w_su, su = _su2(hb_u)
    bloc = mesurer_registre(RegistreD60("jaune", mentions), hb_mm, ep, polices)
    x_mentions = 0.5 * hb_u + w_su + 1.0 * hb_u
    h_jaune = max(2.5 * hb_u, bloc["h_bloc"]) + 1.0 * hb_u
    w_jaune = x_mentions + max(l[0] for l in bloc["lignes"]) + 0.5 * hb_u

    titre = _italique("blanc", "suivre", hb_u, polices)
    w_points, points = _deux_points(hb_u)
    if suivre.fond == "blanc":
        w_m, h_m, _, data = mesurer_mention(parser_mention(suivre.mentions[0]), "blanc", hb_mm)
        polices.update(data["polices"])

        def mention(x: float, y: float) -> list[str]:
            return dessiner_ligne_mention(data, "blanc", x, None, y + h_m / 2.0)
    else:
        encarts, w_m, h_m, p = mesurer_pile_blocs_d42([BlocD42(suivre.fond, suivre.mentions)], hb_mm)
        polices.update(p)

        def mention(x: float, y: float) -> list[str]:
            return dessiner_pile_blocs_d42(encarts, hb_mm, x, y, w_m, "gauche")

    w_blanc = max(0.5 * hb_u + titre[2] + 0.3 * hb_u + w_points, x_mentions + w_m) + 0.5 * hb_u
    # Les deux registres ont le même décalage, pour que la mention à suivre reste sous les mentions « Bis ».
    w_commun = max(w_jaune, w_blanc)
    y_mention = (0.5 + 1.0 + 0.36) * hb_u

    def jaune(x: float, y: float) -> list[str]:
        balises = su(x + 0.5 * hb_u, y + (h_jaune - 2.5 * hb_u) / 2.0)
        y_ligne = y + (h_jaune - bloc["h_bloc"]) / 2.0
        for _, hauteur, data_l in bloc["lignes"]:
            balises.extend(dessiner_ligne_mention(data_l, "jaune", x + x_mentions, None, y_ligne + hauteur / 2.0))
            y_ligne += hauteur + 0.50 * hb_u
        return balises

    def blanc(x: float, y: float) -> list[str]:
        base = y + 1.5 * hb_u
        return [
            _ecrire(titre, x + 0.5 * hb_u, base, CONTOUR),
            *points(x + 0.5 * hb_u + titre[2] + 0.3 * hb_u, base),
            *mention(x + x_mentions, y + y_mention),
        ]

    infos = [
        _registre("jaune", ep, w_commun, h_jaune, jaune),
        _registre("blanc", ep, w_commun, y_mention + h_m + 0.5 * hb_u, blanc),
    ]
    svg, meta = assembler("D79b", hb_mm, hc_max_mm, infos, polices, ajuste)
    meta["hc_mm"] = sorted({hb_mm, hc_suivre_mm})
    return svg, meta
