# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Signalisation des itinéraires cyclables Dv11 à Dv61.

Arrêté du 24/11/1967, art. 5-6 ; IISR-5, art. 91 à 91-6 et annexe 18 ; IISR-1, art. 5-3 § 2.

Tout est vert sur fond blanc (fond « velo » de `STYLES_FOND`). Proportions relevées sur `signaux/direction/dv/`
(50 unités = 1 mm réel pour Hc = 40 mm). Les cotes sont en multiples de Hc, sauf mention contraire.
Ensemble de panneaux Dv21 : 1 à 6 panneaux de mêmes dimensions, tous Dv21a ou tous Dv21b (art. 91-4).
"""

from __future__ import annotations

from dataclasses import dataclass
import math
import re

from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path

from .cartouches import detecter_type_cartouche, dessiner_rangee_cartouches
from .constantes import CONTOUR, STYLES_FOND, UNITES_PAR_MM_REEL
from .d42 import BlocD42, BrancheD42, generer_d42
from .dimensions import dimensions_panneaux, gamme_inferieure
from .mentions import dessiner_ligne_mention, mesurer_mention, parser_mention
from .symboles import charger_fichier
from .texte import vectoriser_ligne
from .trace import assembler_svg, chemin_rect_arrondi

VERT = str(STYLES_FOND["velo"]["texte"])
BLANC = str(STYLES_FOND["velo"]["fond"])
FILET = f'stroke="{CONTOUR}" stroke-width="10"'

# Hauteurs de composition (IISR-5, art. 91-1) : 40 partout, 50 en présignalisation, 30 en position.
HC_DV: dict[str, tuple[float, ...]] = {
    "Dv12": (40.0,),
    "Dv21a": (40.0, 30.0),
    "Dv21b": (40.0, 30.0),
    "Dv21c": (40.0, 30.0),
    **{t: (40.0, 50.0) for t in ("Dv42a", "Dv42b", "Dv43a", "Dv43b", "Dv43c", "Dv43d", "Dv44")},
    "Dv61": (40.0,),
}
# Dimensions de l'IISR (1re partie, art. 5-3 § 2), en mm.
HAUTEURS_DV = (100, 150, 200, 250)
LONGUEURS_DV = (600, 900, 1200)
TAILLES_DV42 = (  # (longueur, hauteur)
    (700, 700), (900, 900), (1050, 1050), (1200, 1200), (1500, 1500),
    (600, 1000), (750, 1000), (750, 1300), (900, 1300), (1000, 600), (1000, 750), (1300, 750), (1300, 900),
)  # fmt: skip
COTE_DV11 = 200.0  # mm
TAILLES_FIXES = {"Dv21c": (300, 200), "Dv43c": (300, 200), "Dv43d": (200, 300)}  # (longueur, hauteur) en mm
# SC2 et flèche des Dv21c, Dv43c et Dv43d, en mm : modèles (100 mm) agrandis de 1,2 pour le panneau de 300 × 200.
COTE_GRAND = 120.0

EP = 0.125  # listel
RAYON_EXT, RAYON_INT = 0.03, 0.17  # coins des panneaux rectangulaires
MARGE = 0.5  # entre listel et contenu
MARGE_HAUTE = 0.48  # marge haute et basse minimale autour du texte
MARGE_SYMBOLE = 0.25  # marge haute et basse minimale autour du symbole ou de la flèche
MARGE_REDUITE = 0.2  # pour loger quatre mentions dans 250 mm
INTERLIGNE = 1.52  # de base à base
SYMBOLE_GRAND, SYMBOLE_PETIT = 2.5, 1.43  # deux lignes ou plus, une ligne
ECART_SYMBOLE = 0.43  # entre symbole ou flèche et texte
ECART_DISTANCE = 1.0  # blanc minimal entre mention et distance
DECIMALE, ECART_VIRGULE = 0.75, 0.1  # virgule et décimales réduites (modèles Dv43a et Dv61)
ECART_EMPILEMENT = 0.28  # entre cartouche, Dv10 et panneau
ECART_PANNEAUX = 0.12  # entre panneaux d'un ensemble, en multiple de la hauteur
# Pointe des Dv21 : rayons du contour extérieur, du talon, de l'épaule et de la pointe (Dv21a puis Dv21c).
RAYONS_DV21 = (0.09, 0.07, 0.05, 0.08)
RAYONS_DV21C = (0.09, 0.14, 0.05, 0.16)

# Flèches à bouts ronds de `Dv43c_ex1.svg` (vers la gauche) et `Dv43c_ex3.svg` (haut à droite).
_FLECHE_GAUCHE = (
    "m 23475,14026 c 0,262 164,407 310,536 l 1780,1787 c 238,238 619,244 849,-37 188,-258 128,-552 -46,-745 "
    "l -983,-985 h 2510 c 304,0 580,-242 580,-556 0,-313 -276,-555 -580,-555 h -2510 l 983,-985 "
    "c 174,-193 234,-487 46,-745 -230,-280 -611,-274 -849,-37 l -1780,1787 c -146,129 -310,274 -310,535 z"
)
_FLECHE_DIAGONALE = (
    "m 35375,11667 c -185,-184 -403,-170 -598,-159 l -2523,-4 c -336,-1 -608,264 -572,625 49,316 299,482 558,494 "
    "l 1392,2 -1775,1775 c -215,215 -238,581 -18,803 222,222 588,198 804,-17 l 1774,-1775 2,1391 "
    "c 13,259 179,509 494,559 362,36 626,-237 626,-573 l -5,-2522 c 13,-195 27,-414 -159,-599 z"
)
DIAGONALE = 0.772  # côté de la flèche diagonale rapporté à la longueur des flèches droites
DIRECTIONS = ("droite", "gauche", "haut", "haut-droite", "haut-gauche")
VERS_GAUCHE = ("gauche", "haut-gauche", "haut")  # flèche à gauche du panneau, SC2 orienté à gauche


@dataclass
class PanneauDv:
    """Contenu d'un panneau à mentions : `mentions` au format « texte|distance », `~` pour l'italique."""

    mentions: list[str]
    direction: str = "droite"


@dataclass
class Bloc:
    """Élément composé, coin haut-gauche en (0, 0), en unités SVG."""

    w: float
    h: float
    balises: list[str]


def _verifier_hc(type_iisr: str, hc_mm: float | None) -> float:
    hc_mm = 40.0 if hc_mm is None else hc_mm
    if hc_mm not in HC_DV[type_iisr]:
        admis = " ou ".join(f"{v:g}" for v in HC_DV[type_iisr])
        raise ValueError(f"{type_iisr} : Hc = {hc_mm:g} mm non admis ({admis} ; IISR-5, art. 91-1).")
    return hc_mm


def _poser(balises: list[str], x: float, y: float) -> list[str]:
    return [f'  <g transform="translate({x:.1f},{y:.1f})">', *balises, "  </g>"]


def dessiner_sc2(x: float, y: float, cote: float, vers_droite: bool = False) -> list[str]:
    """Symbole SC2 sans son filet noir, au vert du dépôt ; le cycliste du fichier regarde vers la gauche."""
    larg, _, translation, chemins = charger_fichier("symboles/sc/SC2.svg")
    echelle = cote / larg
    miroir = f"scale({-echelle:.6f},{echelle:.6f})" if vers_droite else f"scale({echelle:.6f})"
    pose = f"translate({x + cote if vers_droite else x:.1f},{y:.1f}) {miroir} {translation}"
    traces = [c.replace("#35b135", VERT) for c in chemins if 'fill="none"' not in c]
    return [f'  <g transform="{pose}">', *traces, "  </g>"]


def dessiner_fleche(direction: str, x: float, y: float, cote: float) -> list[str]:
    """Flèche centrée dans le carré de côté `cote` (longueur d'une flèche droite) posé en (x, y)."""
    diagonale = direction in ("haut-droite", "haut-gauche")
    source = _FLECHE_DIAGONALE if diagonale else _FLECHE_GAUCHE
    bornes = BoundsPen(None)
    parse_path(source, bornes)
    xmin, ymin, xmax, ymax = bornes.bounds
    taille = cote * (DIAGONALE if diagonale else 1.0)
    k = taille / max(xmax - xmin, ymax - ymin)
    cx, cy = (xmin + xmax) / 2.0, (ymin + ymax) / 2.0
    # Matrice (a, b, c, d) autour du centre : miroir pour droite et haut-gauche, transposition pour haut.
    a, b, c, d = {
        "gauche": (1, 0, 0, 1),
        "droite": (-1, 0, 0, 1),
        "haut": (0, 1, 1, 0),
        "haut-droite": (1, 0, 0, 1),
        "haut-gauche": (-1, 0, 0, 1),
    }[direction]
    matrice = (
        a * k, b * k, c * k, d * k,
        x + cote / 2.0 - k * (a * cx + c * cy),
        y + cote / 2.0 - k * (b * cx + d * cy),
    )  # fmt: skip
    plume = SVGPathPen(None, lambda v: f"{v:.1f}")
    parse_path(source, TransformPen(plume, matrice))
    return [f'  <path fill="{VERT}" stroke="none" d="{plume.getCommands()}" />']


def chemin_polygone_arrondi(sommets: list[tuple[float, float, float]]) -> str:
    """Contour fermé de sommets (x, y, rayon), chaque angle arrondi par un arc."""
    morceaux: list[str] = []
    n = len(sommets)
    for i, (x, y, r) in enumerate(sommets):
        xa, ya, _ = sommets[i - 1]
        xb, yb, _ = sommets[(i + 1) % n]
        la, lb = math.hypot(x - xa, y - ya), math.hypot(xb - x, yb - y)
        ua, ub = ((x - xa) / la, (y - ya) / la), ((xb - x) / lb, (yb - y) / lb)
        vectoriel = ua[0] * ub[1] - ua[1] * ub[0]
        tournant = math.atan2(abs(vectoriel), ua[0] * ub[0] + ua[1] * ub[1])
        t = r * math.tan(tournant / 2.0)
        debut = f"{x - t * ua[0]:.1f},{y - t * ua[1]:.1f}"
        fin = f"{x + t * ub[0]:.1f},{y + t * ub[1]:.1f}"
        morceaux.append(f"{'L' if i else 'M'} {debut}")
        morceaux.append(f"A {r:.1f},{r:.1f} 0 0 {1 if vectoriel > 0 else 0} {fin}")
    return " ".join(morceaux) + " Z"


def _cadre(w: float, h: float, hc_u: float) -> list[str]:
    ep = EP * hc_u
    return [
        f'  <path fill="{VERT}" {FILET} d="{chemin_rect_arrondi(0.0, 0.0, w, h, RAYON_EXT * hc_u)}" />',
        f'  <path fill="{BLANC}" stroke="none" '
        f'd="{chemin_rect_arrondi(ep, ep, w - 2 * ep, h - 2 * ep, RAYON_INT * hc_u)}" />',
    ]


def _sommet_pointe(w: float, hc_u: float, rayons: tuple[float, ...]) -> float:
    """Abscisse du sommet vif de la pointe blanche ; la pointe arrondie s'arrête au listel."""
    return w - EP * hc_u + rayons[3] * hc_u * (math.sqrt(2.0) - 1.0)


def _cadre_pointe(w: float, h: float, hc_u: float, gauche: bool, rayons: tuple[float, ...]) -> list[str]:
    """Panneau vert et fond blanc à pointe à 45° : les deux coins restés verts dessinent la flèche."""
    ep = EP * hc_u
    r_ext, r_talon, r_epaule, r_pointe = (r * hc_u for r in rayons)
    x_pointe = _sommet_pointe(w, hc_u, rayons)
    x_epaule = x_pointe - (h - 2 * ep) / 2.0
    sommets = [
        (ep, ep, r_talon),
        (x_epaule, ep, r_epaule),
        (x_pointe, h / 2.0, r_pointe),
        (x_epaule, h - ep, r_epaule),
        (ep, h - ep, r_talon),
    ]
    if gauche:
        sommets = [(w - x, y, r) for x, y, r in sommets]
    return [
        f'  <path fill="{VERT}" {FILET} d="{chemin_rect_arrondi(0.0, 0.0, w, h, r_ext)}" />',
        f'  <path fill="{BLANC}" stroke="none" d="{chemin_polygone_arrondi(sommets)}" />',
    ]


def mesurer_distance(type_iisr: str, distance: str, police: str, hc_u: float) -> tuple:
    """Distance sans unité : (partie entière, décimales réduites ou None), chacune (tracé, abscisse, largeur)."""
    m = re.fullmatch(r"(\d+)(?:[.,](\d+))?", distance)
    if not m:
        raise ValueError(f"{type_iisr} : distance invalide {distance!r} (nombre sans unité : « 12 », « 2,5 »).")
    d_ent, (xmin, _, xmax, _), _ = vectoriser_ligne(police, m.group(1), hc_u)
    entier, decimales = (d_ent, xmin, xmax - xmin), None
    if m.group(2):
        d_dec, (dmin, _, dmax, _), _ = vectoriser_ligne(police, "," + m.group(2), DECIMALE * hc_u)
        decimales = (d_dec, dmin, dmax - dmin)
    return entier, decimales


def dessiner_distance_dv(parties: tuple, virgule: float, base: float, hc_u: float, couleur: str) -> list[str]:
    """Distance mesurée ; `virgule` : fin de la partie entière (les parties entières sont alignées à droite)."""
    (d_ent, xmin, w_ent), decimales = parties
    morceaux = [(d_ent, virgule - w_ent - xmin)]
    if decimales:
        morceaux.append((decimales[0], virgule + ECART_VIRGULE * hc_u - decimales[1]))
    return [
        f'  <path fill="{couleur}" stroke="none" transform="translate({tx:.1f},{base:.1f})" d="{d}" />'
        for d, tx in morceaux
    ]


def largeurs_distances(parties: list[tuple], hc_u: float) -> tuple[float, float]:
    """Colonne des distances : largeur des parties entières et largeur totale."""
    w_ent = max((p[0][2] for p in parties), default=0.0)
    w_dec = max((ECART_VIRGULE * hc_u + p[1][2] for p in parties if p[1]), default=0.0)
    return w_ent, w_ent + w_dec


def _mesurer(type_iisr: str, mentions: list[str], hc_mm: float, distances: bool | None, polices: set[str]) -> dict:
    """Mesure 1 à 4 mentions ; `distances` : True obligatoires, False interdites."""
    if not 1 <= len(mentions) <= 4:
        raise ValueError(f"{type_iisr} : 1 à 4 mentions par panneau ({len(mentions)} données).")
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    lignes = []
    for brut in mentions:
        texte, separateur, distance = (c.strip() for c in brut.partition("|"))
        spec = parser_mention(texte)
        distance = distance or spec.distance or ""
        spec.distance = None
        if distances and not distance:
            raise ValueError(
                f"{type_iisr} : distance manquante pour {spec.texte!r} (« mention|12 »). "
                "Les Dv21a et Dv21b ne se mélangent pas dans un ensemble (IISR-5, art. 91-4)."
            )
        if distances is False and (separateur or distance):
            raise ValueError(f"{type_iisr} : ce panneau ne comporte pas de distances ({brut!r}).")
        largeur, _, police, data = mesurer_mention(spec, "velo", hc_mm)
        polices.update(data["polices"])
        parties = None
        if distance:
            parties = mesurer_distance(type_iisr, distance, police, hc_u)
        lignes.append({"w": largeur, "data": data, "distance": parties})

    w_ent, w_distance = largeurs_distances([l["distance"] for l in lignes if l["distance"]], hc_u)
    return {
        "lignes": lignes,
        "w_texte": max(l["w"] for l in lignes),
        "w_entier": w_ent,
        "w_distance": w_distance,
        "h_texte": (1.0 + INTERLIGNE * (len(lignes) - 1)) * hc_u,
    }


def _ecrire_lignes(
    info: dict, h: float, hc_u: float, x_gauche: float, x_droite: float, aligne_droite: bool, x_distance: float
) -> list[str]:
    """Mentions entre `x_gauche` et `x_droite` ; `x_distance` : bord gauche de la colonne des distances."""
    balises: list[str] = []
    haut = (h - info["h_texte"]) / 2.0
    for rang, ligne in enumerate(info["lignes"]):
        centre = haut + (0.5 + INTERLIGNE * rang) * hc_u
        x = x_droite - ligne["w"] if aligne_droite else x_gauche
        balises.extend(dessiner_ligne_mention(ligne["data"], "velo", x, None, centre))
        if ligne["distance"]:
            base = centre + 0.5 * hc_u
            virgule = x_distance + info["w_entier"]
            balises.extend(dessiner_distance_dv(ligne["distance"], virgule, base, hc_u, VERT))
    return balises


def _hauteur(type_iisr: str, h_texte: float, h_objet: float, hc_u: float, ajuste: bool) -> float:
    """Hauteur du panneau : la plus petite du tableau qui contient texte et symbole, avec leurs marges."""
    ep = EP * hc_u
    besoin = max(h_texte + 2 * (ep + MARGE_HAUTE * hc_u), h_objet + 2 * (ep + MARGE_SYMBOLE * hc_u))
    if ajuste:
        return max(h_texte + 2 * (ep + MARGE * hc_u), besoin)
    for hauteur in HAUTEURS_DV:
        if hauteur * UNITES_PAR_MM_REEL >= besoin - 0.5:
            return hauteur * UNITES_PAR_MM_REEL
    h_max = HAUTEURS_DV[-1] * UNITES_PAR_MM_REEL
    if max(h_texte, h_objet) + 2 * (ep + MARGE_REDUITE * hc_u) <= h_max:
        return h_max
    raise ValueError(
        f"{type_iisr} : le contenu demande {besoin / UNITES_PAR_MM_REEL:.0f} mm de haut, au plus "
        f"{HAUTEURS_DV[-1]} mm (moins de mentions ou Hc plus petite)."
    )


def _longueur(type_iisr: str, besoin: float, ajuste: bool) -> float:
    if ajuste:
        return besoin
    for longueur in LONGUEURS_DV:
        if longueur * UNITES_PAR_MM_REEL >= besoin - 0.5:
            return longueur * UNITES_PAR_MM_REEL
    raise ValueError(
        f"{type_iisr} : mention trop longue, le panneau demanderait {besoin / UNITES_PAR_MM_REEL:.0f} mm "
        f"pour {LONGUEURS_DV[-1]} mm au plus (raccourcir la mention)."
    )


def _cote_symbole(nb_lignes: int, hc_u: float) -> float:
    return (SYMBOLE_GRAND if nb_lignes > 1 else SYMBOLE_PETIT) * hc_u


def composer_dv11() -> Bloc:
    """Cartouche Dv11 de 200 × 200 mm : SC2 seul."""
    cote = COTE_DV11 * UNITES_PAR_MM_REEL
    ep = 0.042 * cote
    symbole = 0.834 * cote
    balises = [
        f'  <path fill="{VERT}" {FILET} d="{chemin_rect_arrondi(0.0, 0.0, cote, cote, 0.012 * cote)}" />',
        f'  <path fill="{BLANC}" stroke="none" '
        f'd="{chemin_rect_arrondi(ep, ep, cote - 2 * ep, cote - 2 * ep, 0.046 * cote)}" />',
        *dessiner_sc2((cote - symbole) / 2.0, (cote - symbole) / 2.0, symbole),
    ]
    return Bloc(cote, cote, balises)


def composer_dv12(nom: str, hc_mm: float, polices: set[str], ajuste: bool = False) -> Bloc:
    """Cartouche Dv12 : SC2 et nom de l'itinéraire en italique, sur une ou deux lignes."""
    lignes = [l.strip() for l in nom.replace("\\n", "\n").splitlines() if l.strip()]
    if not 1 <= len(lignes) <= 2:
        raise ValueError("Dv12 : le nom de l'itinéraire tient sur une ou deux lignes.")
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    info = _mesurer("Dv12", ["~" + l.lstrip("~") for l in lignes], hc_mm, False, polices)
    cote = _cote_symbole(len(lignes), hc_u)
    marge = (EP + MARGE) * hc_u
    contenu = cote + ECART_SYMBOLE * hc_u + info["w_texte"]
    h = _hauteur("Dv12", info["h_texte"], cote, hc_u, ajuste)
    w = _longueur("Dv12", contenu + 2 * marge, ajuste)
    x = (w - contenu) / 2.0
    x_texte = x + cote + ECART_SYMBOLE * hc_u
    balises = _cadre(w, h, hc_u)
    balises += dessiner_sc2(x, (h - cote) / 2.0, cote)
    balises += _ecrire_lignes(info, h, hc_u, x_texte, x_texte + info["w_texte"], False, 0.0)
    return Bloc(w, h, balises)


def _surmonter(
    type_iisr: str,
    blocs: list[Bloc],
    centre: float,
    hc_mm: float,
    polices: set[str],
    dv11: bool,
    itineraire: str | None,
    cartouches: list[str] | None,
    symbole: bool,
    ajuste: bool,
) -> tuple[list[str], float, float, list[tuple[float, float]]]:
    """Empile Dv11 ou Dv12, cartouches E40 puis panneaux `blocs`, centrés sur `centre` (repère des panneaux).

    Retourne (balises, largeur, hauteur, dimensions des panneaux Dv posés au-dessus).
    """
    cartouches = cartouches or []
    if dv11 and itineraire:
        raise ValueError(f"{type_iisr} : Dv11 ou Dv12, pas les deux.")
    if (dv11 or itineraire) and symbole:
        raise ValueError(
            f"{type_iisr} : le Dv11 ou le Dv12 placé au-dessus remplace le symbole SC2 du panneau "
            "(arrêté du 24/11/1967, art. 5-6 § A)."
        )
    for numero in cartouches:
        code = detecter_type_cartouche(numero)
        if code not in ("E42", "E43", "E44", "E47"):
            raise ValueError(f"{type_iisr} : cartouche {code} ({numero}) non admis (E42, E43, E44 ou E47).")

    hc_u = hc_mm * UNITES_PAR_MM_REEL
    ecart = ECART_EMPILEMENT * hc_u
    dessus: list[tuple[float, float, list[str]]] = []  # (largeur, hauteur, balises centrées sur x = 0)
    panneaux: list[tuple[float, float]] = []
    if dv11 or itineraire:
        bloc = composer_dv11() if dv11 else composer_dv12(itineraire, hc_mm, polices, ajuste)
        dessus.append((bloc.w, bloc.h, _poser(bloc.balises, -bloc.w / 2.0, 0.0)))
        panneaux.append((bloc.w, bloc.h))
    if cartouches:
        balises, w, h, p = dessiner_rangee_cartouches(cartouches, gamme_inferieure(hc_mm), 0.0, 0.0)
        polices.update(p)
        dessus.append((w, h, balises))

    w_panneaux = max(b.w for b in blocs)
    gauche = min([0.0, *(centre - w / 2.0 for w, _, _ in dessus)])
    droite = max([w_panneaux, *(centre + w / 2.0 for w, _, _ in dessus)])
    balises_tout: list[str] = []
    y = 0.0
    for _, h, balises in dessus:
        balises_tout += _poser(balises, centre - gauche, y)
        y += h + ecart
    for rang, bloc in enumerate(blocs):
        if rang:
            y += ECART_PANNEAUX * bloc.h
        balises_tout += _poser(bloc.balises, -gauche, y)
        y += bloc.h
    return balises_tout, droite - gauche, y, panneaux


def _sortie(
    type_iisr: str, w: float, h: float, balises: list[str], polices: set[str], hc_mm: float | None,
    panneaux: list[tuple[float, float]],
) -> tuple[str, dict]:  # fmt: skip
    larg_mm, haut_mm = w / UNITES_PAR_MM_REEL, h / UNITES_PAR_MM_REEL
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": sorted(polices),
        "dimensions_panneaux_mm": dimensions_panneaux(panneaux),
    }
    if hc_mm is not None:
        meta["hb_mm"] = hc_mm
        meta["hc_mm"] = [hc_mm]
    return assembler_svg(larg_mm, haut_mm, balises), meta


def generer_dv11() -> tuple[str, dict]:
    bloc = composer_dv11()
    return _sortie("Dv11", bloc.w, bloc.h, bloc.balises, set(), None, [(bloc.w, bloc.h)])


def generer_dv12(nom: str, hc_mm: float | None = None, ajuste: bool = False) -> tuple[str, dict]:
    hc_mm = _verifier_hc("Dv12", hc_mm)
    polices: set[str] = set()
    bloc = composer_dv12(nom, hc_mm, polices, ajuste)
    return _sortie("Dv12", bloc.w, bloc.h, bloc.balises, polices, hc_mm, [(bloc.w, bloc.h)])


def generer_dv21(
    type_iisr: str,
    panneaux: list[PanneauDv],
    hc_mm: float | None = None,
    symbole: bool = False,
    cartouches: list[str] | None = None,
    dv11: bool = False,
    itineraire: str | None = None,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Panneau ou ensemble de 1 à 6 panneaux de position Dv21a (avec distances) ou Dv21b (sans)."""
    hc_mm = _verifier_hc(type_iisr, hc_mm)
    if not 1 <= len(panneaux) <= 6:
        raise ValueError(f"{type_iisr} : 1 à 6 panneaux par ensemble ({len(panneaux)} donnés).")
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    ep = EP * hc_u
    polices: set[str] = set()
    infos = []
    for panneau in panneaux:
        if panneau.direction not in ("droite", "gauche"):
            raise ValueError(f"{type_iisr} : direction {panneau.direction!r} (attendu : droite ou gauche).")
        infos.append(_mesurer(type_iisr, panneau.mentions, hc_mm, type_iisr == "Dv21a", polices))

    cotes = [_cote_symbole(len(i["lignes"]), hc_u) if symbole else 0.0 for i in infos]
    h = max(_hauteur(type_iisr, i["h_texte"], c, hc_u, ajuste) for i, c in zip(infos, cotes))
    # Du talon à l'épaule : listel, marge, symbole, mention, distance, puis 0,1 Hc avant l'épaule.
    recul = hc_u * RAYONS_DV21[3] * (1.0 - math.sqrt(2.0)) + ep + (h - 2 * ep) / 2.0  # du bord à l'épaule

    def debut_texte(cote: float) -> float:
        return ep + MARGE * hc_u + (cote + ECART_SYMBOLE * hc_u if cote else 0.0)

    besoins = []
    for info, cote in zip(infos, cotes):
        distance = ECART_DISTANCE * hc_u + info["w_distance"] if info["w_distance"] else 0.0
        besoins.append(debut_texte(cote) + info["w_texte"] + distance + 0.1 * hc_u + recul)
    w = _longueur(type_iisr, max(besoins), ajuste)

    blocs = []
    for panneau, info, cote in zip(panneaux, infos, cotes):
        gauche = panneau.direction == "gauche"
        balises = _cadre_pointe(w, h, hc_u, gauche, RAYONS_DV21)
        limite = w - recul - 0.1 * hc_u  # fin de la zone de contenu côté pointe
        if gauche:
            # Composition en miroir, textes non retournés : distances côté pointe, mentions contre le talon.
            x_symbole = w - ep - MARGE * hc_u - cote
            x_droite = w - debut_texte(cote)
            balises += _ecrire_lignes(info, h, hc_u, 0.0, x_droite, True, w - limite)
        else:
            x_symbole = ep + MARGE * hc_u
            balises += _ecrire_lignes(info, h, hc_u, debut_texte(cote), 0.0, False, limite - info["w_distance"])
        if cote:
            balises += dessiner_sc2(x_symbole, (h - cote) / 2.0, cote, not gauche)
        blocs.append(Bloc(w, h, balises))

    # Cartouche et Dv10 centrés sur la partie rectangulaire commune à tous les panneaux.
    directions = {p.direction for p in panneaux}
    centre = ((recul if "gauche" in directions else 0.0) + (w - recul if "droite" in directions else w)) / 2.0
    balises, larg, haut, dessus = _surmonter(
        type_iisr, blocs, centre, hc_mm, polices, dv11, itineraire, cartouches, symbole, ajuste
    )
    nom = f"Ensemble {type_iisr}" if len(panneaux) > 1 else type_iisr
    return _sortie(nom, larg, haut, balises, polices, hc_mm, [*dessus, *[(w, h)] * len(panneaux)])


def generer_dv21c(direction: str, hc_mm: float | None = None) -> tuple[str, dict]:
    """Jalonnement directionnel Dv21c : SC2 seul et pointe, 300 × 200 mm."""
    hc_mm = _verifier_hc("Dv21c", hc_mm)
    if direction not in ("droite", "gauche"):
        raise ValueError(f"Dv21c : direction {direction!r} (attendu : droite ou gauche).")
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    w, h = (v * UNITES_PAR_MM_REEL for v in TAILLES_FIXES["Dv21c"])
    cote = COTE_GRAND * UNITES_PAR_MM_REEL
    x = (w - h / 2.0 - cote) / 2.0  # centré dans la partie rectangulaire
    gauche = direction == "gauche"
    balises = _cadre_pointe(w, h, hc_u, gauche, RAYONS_DV21C)
    balises += dessiner_sc2(w - x - cote if gauche else x, (h - cote) / 2.0, cote, not gauche)
    return _sortie("Dv21c", w, h, balises, set(), hc_mm, [(w, h)])


def generer_dv42(
    type_iisr: str,
    branches: list[BrancheD42],
    hc_mm: float | None = None,
    distance: str = "50 m",
    dv11: bool = False,
    itineraire: str | None = None,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Présignalisation diagrammatique Dv42a (carrefour) ou Dv42b (giratoire), composée comme les D42."""
    hc_mm = _verifier_hc(type_iisr, hc_mm)

    def dimensions(larg: float, haut: float) -> tuple[float, float]:
        possibles = [(l, h) for l, h in TAILLES_DV42 if l >= larg - 0.05 and h >= haut - 0.05]
        if not possibles:
            raise ValueError(
                f"{type_iisr} : le schéma demande {larg:.0f} × {haut:.0f} mm, au-delà des dimensions de l'IISR."
            )
        return min(possibles, key=lambda t: (t[0] * t[1], abs(t[0] - t[1])))

    branches = [BrancheD42(b.angle_deg, [BlocD42("velo", bloc.lignes) for bloc in b.blocs]) for b in branches]
    svg, meta = generer_d42(
        branches, type_iisr == "Dv42b", hc_mm, distance, ajuste,
        velo_du_panneau=True, teinte=VERT, ep_listel_hb=EP, dimensions=dimensions, distance_a_droite=type_iisr == "Dv42a",
    )  # fmt: skip
    w, h = (v * UNITES_PAR_MM_REEL for v in meta["dimensions_reelles_mm"])
    polices = set(meta["polices"])
    # Le SVG du D42 est repris sans son enveloppe (deux premières lignes et balise fermante).
    bloc = Bloc(w, h, svg.splitlines()[2:-1])
    balises, larg, haut, dessus = _surmonter(
        type_iisr, [bloc], w / 2.0, hc_mm, polices, dv11, itineraire, None, False, ajuste
    )
    return _sortie(type_iisr, larg, haut, balises, polices, hc_mm, [*dessus, (w, h)])


def generer_dv43(
    type_iisr: str,
    mentions: list[str],
    direction: str,
    hc_mm: float | None = None,
    symbole: bool = False,
    dv11: bool = False,
    itineraire: str | None = None,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Présignalisation courante Dv43a (avec distances) ou Dv43b (sans)."""
    hc_mm = _verifier_hc(type_iisr, hc_mm)
    if direction not in DIRECTIONS:
        raise ValueError(f"{type_iisr} : direction {direction!r} (attendu : {', '.join(DIRECTIONS)}).")
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    polices: set[str] = set()
    info = _mesurer(type_iisr, mentions, hc_mm, type_iisr == "Dv43a", polices)
    cote = _cote_symbole(len(info["lignes"]), hc_u)
    marge = (EP + MARGE) * hc_u
    ecart = ECART_SYMBOLE * hc_u
    distance = ECART_DISTANCE * hc_u + info["w_distance"] if info["w_distance"] else 0.0
    h = _hauteur(type_iisr, info["h_texte"], cote, hc_u, ajuste)
    pris = cote + ecart  # flèche ou symbole et son blanc
    w = _longueur(type_iisr, 2 * marge + pris + (pris if symbole else 0.0) + info["w_texte"] + distance, ajuste)

    gauche = direction in VERS_GAUCHE
    g = marge + (pris if gauche or symbole else 0.0)  # bords de la zone des mentions
    d = w - marge - (pris if not gauche or symbole else 0.0)
    y = (h - cote) / 2.0
    balises = _cadre(w, h, hc_u)
    balises += dessiner_fleche(direction, marge if gauche else w - marge - cote, y, cote)
    if symbole:
        balises += dessiner_sc2(w - marge - cote if gauche else marge, y, cote, not gauche)
    # Sans distance, flèche à gauche : mentions alignées à droite (`Dv43b_ex2.svg`).
    a_droite = gauche and type_iisr == "Dv43b"
    balises += _ecrire_lignes(info, h, hc_u, g, d, a_droite, d - info["w_distance"])
    balises, larg, haut, dessus = _surmonter(
        type_iisr, [Bloc(w, h, balises)], w / 2.0, hc_mm, polices, dv11, itineraire, None, symbole, ajuste
    )
    return _sortie(type_iisr, larg, haut, balises, polices, hc_mm, [*dessus, (w, h)])


def generer_dv43_fleche(type_iisr: str, direction: str, hc_mm: float | None = None) -> tuple[str, dict]:
    """Dv43c (300 × 200 mm) ou Dv43d (200 × 300 mm) : flèche et SC2, sans mention."""
    hc_mm = _verifier_hc(type_iisr, hc_mm)
    if direction not in DIRECTIONS:
        raise ValueError(f"{type_iisr} : direction {direction!r} (attendu : {', '.join(DIRECTIONS)}).")
    w, h = (v * UNITES_PAR_MM_REEL for v in TAILLES_FIXES[type_iisr])
    cote = COTE_GRAND * UNITES_PAR_MM_REEL
    gauche = direction in VERS_GAUCHE
    if type_iisr == "Dv43c":  # flèche du côté de la direction, SC2 de l'autre
        centres = [(w / 4.0, h / 2.0), (3.0 * w / 4.0, h / 2.0)]
        fleche, symbole = centres if gauche else centres[::-1]
    else:
        fleche, symbole = (w / 2.0, h / 4.0), (w / 2.0, 3.0 * h / 4.0)
    balises = _cadre(w, h, hc_mm * UNITES_PAR_MM_REEL)
    balises += dessiner_fleche(direction, fleche[0] - cote / 2.0, fleche[1] - cote / 2.0, cote)
    balises += dessiner_sc2(symbole[0] - cote / 2.0, symbole[1] - cote / 2.0, cote, not gauche)
    return _sortie(type_iisr, w, h, balises, set(), hc_mm, [(w, h)])


def composer_dv44(
    mentions: list[str], cote_symbole: str, hc_mm: float, polices: set[str],
    vers_droite: bool = False, listel: bool = False,
) -> Bloc:  # fmt: skip
    """Encart Dv44 : mentions et SC2. Sans listel (IISR-5, art. 5-6) ; `listel` ajoute un filet vert fin."""
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    info = _mesurer("Dv44", mentions, hc_mm, False, polices)
    cote = _cote_symbole(len(info["lignes"]), hc_u)
    marge = MARGE * hc_u
    w = 2 * marge + info["w_texte"] + ECART_SYMBOLE * hc_u + cote
    h = 2 * marge + max(info["h_texte"], cote)
    droite = cote_symbole == "droite"
    g = marge if droite else marge + cote + ECART_SYMBOLE * hc_u
    balises = [f'  <path fill="{BLANC}" stroke="none" d="{chemin_rect_arrondi(0.0, 0.0, w, h, 0.0)}" />']
    if listel:
        ep = EP * hc_u
        balises = [
            f'  <path fill="{VERT}" stroke="none" d="{chemin_rect_arrondi(0.0, 0.0, w, h, RAYON_INT * hc_u)}" />',
            f'  <path fill="{BLANC}" stroke="none" '
            f'd="{chemin_rect_arrondi(ep, ep, w - 2 * ep, h - 2 * ep, RAYON_INT * hc_u - ep)}" />',
        ]
    balises += _ecrire_lignes(info, h, hc_u, g, g + info["w_texte"], droite, 0.0)
    balises += dessiner_sc2(w - marge - cote if droite else marge, (h - cote) / 2.0, cote, vers_droite)
    return Bloc(w, h, balises)


def generer_dv44(mentions: list[str], cote_symbole: str = "droite", hc_mm: float | None = None) -> tuple[str, dict]:
    """Encart Dv44 à placer sur un D42 : sans listel, aux dimensions du contenu (SVG séparé)."""
    hc_mm = _verifier_hc("Dv44", hc_mm)
    if cote_symbole not in ("droite", "gauche"):
        raise ValueError(f"Dv44 : côté {cote_symbole!r} (attendu : droite ou gauche).")
    polices: set[str] = set()
    # Le cycliste regarde vers la gauche, comme pour une direction droit devant.
    bloc = composer_dv44(mentions, cote_symbole, hc_mm, polices)
    return _sortie("Dv44", bloc.w, bloc.h, bloc.balises, polices, hc_mm, [(bloc.w, bloc.h)])


def generer_dv61(
    mentions: list[str],
    hc_mm: float | None = None,
    symbole: bool = False,
    cartouches: list[str] | None = None,
    dv11: bool = False,
    itineraire: str | None = None,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Confirmation Dv61 : mentions avec distances, SC2 facultatif à gauche."""
    hc_mm = _verifier_hc("Dv61", hc_mm)
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    polices: set[str] = set()
    info = _mesurer("Dv61", mentions, hc_mm, True, polices)
    cote = _cote_symbole(len(info["lignes"]), hc_u) if symbole else 0.0
    marge = (EP + MARGE) * hc_u
    g = marge + (cote + ECART_SYMBOLE * hc_u if symbole else 0.0)
    h = _hauteur("Dv61", info["h_texte"], cote, hc_u, ajuste)
    w = _longueur("Dv61", g + info["w_texte"] + ECART_DISTANCE * hc_u + info["w_distance"] + marge, ajuste)
    balises = _cadre(w, h, hc_u)
    if symbole:
        balises += dessiner_sc2(marge, (h - cote) / 2.0, cote)
    balises += _ecrire_lignes(info, h, hc_u, g, 0.0, False, w - marge - info["w_distance"])
    balises, larg, haut, dessus = _surmonter(
        "Dv61", [Bloc(w, h, balises)], w / 2.0, hc_mm, polices, dv11, itineraire, cartouches, symbole, ajuste
    )
    return _sortie("Dv61", larg, haut, balises, polices, hc_mm, [*dessus, (w, h)])
