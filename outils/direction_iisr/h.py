# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Panneaux touristiques H11 à H13 (animation), H21 à H24 (itinéraires) et H31 à H33 (patrimoine).

Arrêté du 24/11/1967, art. 5-9 ; IISR-5, art. 87-1 à 88-2 et annexe 17a ; IISR-1, art. 5-3 § 2.

H10 et H20 : fond marron, listel et textes blancs, police L5, Hc = Hb malgré le fond foncé (art. 87-1).
H30 : registres à inscriptions blancs, listel marron et inscriptions noires (art. 5-9 ; le modèle `H33.svg`
les a en marron, l'arrêté l'emporte), italique L4-clair (`~`) ou capitales L1 ; registre graphique marron à
listel blanc.

Cotes en multiples de Hc (hauteur d'une capitale), relevées sur `signaux/information/H*.svg`.

Les dessins et les logotypes ne sont pas fournis : ce sont des fichiers SVG de l'utilisateur, insérés sans
contrôle de leurs couleurs. Sans fichier, le cadre reste vide.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
import re

from fontTools.misc.transform import Identity
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path

from .constantes import BLANC, CONTOUR, DOSSIER_SIGNAUX, MARRON, NOIR, UNITES_PAR_MM_REEL
from .dimensions import dimensions_panneaux, normaliser_panneaux
from .dv import composer_dv11
from .localisation import inserer_logo
from .symboles import charger_fichier, dessiner_fichier
from .texte import vectoriser_ligne
from .trace import assembler_svg, barre_de_sortie, chemin_rect_arrondi

HB_H10 = 200.0
HB_H20_H30 = 100.0
LONGUEUR_MAX_H11 = 8000.0  # mm (IISR-5, art. 88)
SURFACE_H12_H13 = (2.80, 20.0)  # m²
COTES_H12_H13 = (1200.0, 8000.0)  # petit côté mini, grand côté maxi, en mm
SURFACE_MAX_H30 = 5.0  # m² (IISR-5, art. 88-2)

# Flèche du `H11.svg` : elle pointe à 154° (sens trigonométrique, 0° vers la droite) ; dessinée à Hc = 1600.
_FLECHE_H11 = (
    "m 5291,10553 -6,1139 c 0,126 -88,182 -170,109 L 3084,9506 c -72,-82 -12,-184 109,-179 "
    "l 3037,384 c 109,29 109,132 9,202 z"
)
ANGLE_H11 = 154.0
# Flèches des `H23.svg` (vers la gauche) et `H22.svg` (haut à droite), dessinées à Hc = 1000.
_FLECHE_GAUCHE = "m 7666,11557 737,748 h 650 l -510,-519 h 1118 v -458 H 8543 l 510,-519 h -650 z"
_FLECHE_DIAGONALE = "m 17064,15156 h -1069 l -457,480 h 729 l -800,787 340,329 787,-798 v 729 l 470,-460 z"
DIRECTIONS_H = ("gauche", "haut-gauche", "haut", "haut-droite", "droite")
FLECHE_A_GAUCHE = ("gauche", "haut-gauche")

# Panneaux H20 : listel et filets, cases, logotype, filet de son cadre vide.
EP_H20 = 0.2
RAYON_H20 = 0.55
CASE_H20, CASE_FLECHE_H23 = 3.49, 3.59
COTE_LOGO, CADRE_LOGO, FILET_CADRE = 2.86, 2.49, 0.059
MARGE_TEXTE_H20 = 0.54
MARGE_DROITE_H20 = {"H21": 1.0, "H22": 0.75, "H24": 0.5}
INTERLIGNE_H20 = 1.39
ECART_ENSEMBLE = 0.63
ECART_DV11 = 0.3

# Panneaux H30.
EP_H30, RAYON_H30 = 0.2, 0.55
ECART_REGISTRES = 0.545
INTERLIGNE_H30 = 1.43
INTERLETTRAGE_ITALIQUE, INTERLETTRAGE_DROIT = 0.13, 0.05
RAPPORT_DESSIN = {"H32": 0.52, "H33": 0.54}  # hauteur / longueur du registre graphique
ORDINAL_RE = re.compile(r"(?<=\d)(ère|ème|er|re|nde|nd|e)\b")


@dataclass
class PanneauH20:
    """Un panneau H20 : nom (lignes séparées par des sauts de ligne), flèche et logotype facultatifs."""

    nom: str | None = None
    direction: str | None = None
    logo: Path | None = None


def _lignes(texte: str | None) -> list[str]:
    return [l.strip() for l in (texte or "").replace("\\n", "\n").splitlines() if l.strip()]


def _texte(police: str, texte: str, hc: float, interlettrage: float = 0.0, petits_mots: bool = False) -> tuple:
    """(tracé, abscisse minimale, largeur) d'une ligne."""
    d, (xmin, _, xmax, _), _ = vectoriser_ligne(
        police, texte, hc, reduire_petits_mots=petits_mots, interlettrage_u=interlettrage * hc
    )
    return d, xmin, xmax - xmin


def _poser(ligne: tuple, x: float, base: float, couleur: str = BLANC) -> str:
    d, xmin, _ = ligne
    return f'  <path fill="{couleur}" stroke="none" transform="translate({x - xmin:.1f},{base:.1f})" d="{d}" />'


def _aplat(couleur: str, x: float, y: float, w: float, h: float, *rayons: float, filet: bool = False) -> str:
    trait = f'stroke="{CONTOUR}" stroke-width="10"' if filet else 'stroke="none"'
    return f'  <path fill="{couleur}" {trait} d="{chemin_rect_arrondi(x, y, w, h, *rayons)}" />'


def _cadre(x: float, y: float, w: float, h: float, ep: float, rayon: float, listel: str, fond: str) -> list[str]:
    return [
        _aplat(listel, x, y, w, h, rayon, filet=True),
        _aplat(fond, x + ep, y + ep, w - 2.0 * ep, h - 2.0 * ep, max(0.0, rayon - ep)),
    ]


def _dessin(image: Path | None, x: float, y: float, w: float, h: float, hc: float) -> list[str]:
    """Dessin fourni par l'utilisateur, ou cadre discret d'un registre laissé vide."""
    if image:
        return [inserer_logo(image, x, y, w, h)]
    m, e = 0.3 * hc, 0.03 * hc
    exterieur = chemin_rect_arrondi(x + m, y + m, w - 2.0 * m, h - 2.0 * m, 0.0)
    interieur = chemin_rect_arrondi(x + m + e, y + m + e, w - 2.0 * (m + e), h - 2.0 * (m + e), 0.0)
    return [f'  <path fill="{BLANC}" stroke="none" d="{exterieur} {interieur}" />']


def _fleche(source: str, transformation: str, echelle: float, cx: float, cy: float, centre: tuple) -> str:
    """Flèche `source` mise à l'échelle, son point `centre` amené en (cx, cy)."""
    return (
        f'  <path fill="{BLANC}" stroke="none" transform="translate({cx:.1f},{cy:.1f}) scale({echelle:.6f}) '
        f'{transformation} translate({-centre[0]:g},{-centre[1]:g})" d="{source}" />'
    )


def _bornes(source: str, matrice=Identity) -> tuple[float, float, float, float]:
    pen = BoundsPen(None)
    parse_path(source, TransformPen(pen, matrice))
    return pen.bounds


def _fleche_h20(direction: str, cx: float, cy: float, hc: float) -> str:
    source = _FLECHE_DIAGONALE if direction in ("haut-gauche", "haut-droite") else _FLECHE_GAUCHE
    x0, y0, x1, y1 = _bornes(source)
    transformation = {"droite": "scale(-1,1)", "haut-gauche": "scale(-1,1)", "haut": "rotate(90)"}.get(direction, "")
    return _fleche(source, transformation, hc / 1000.0, cx, cy, ((x0 + x1) / 2.0, (y0 + y1) / 2.0))


def _meta(type_iisr: str, w: float, h: float, hb_mm: float, polices: set[str], panneaux: list) -> dict:
    return {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(w / UNITES_PAR_MM_REEL, 1), round(h / UNITES_PAR_MM_REEL, 1)],
        "polices": sorted(polices),
        "hb_mm": hb_mm,
        "hc_mm": [hb_mm],  # Hc = Hb (IISR-5, art. 87-1)
        "dimensions_panneaux_mm": dimensions_panneaux(panneaux),
    }


def _sortie(type_iisr: str, w: float, h: float, balises: list[str], hb_mm: float, polices: set[str], panneaux: list):
    svg = assembler_svg(w / UNITES_PAR_MM_REEL, h / UNITES_PAR_MM_REEL, balises)
    return svg, _meta(type_iisr, w, h, hb_mm, polices, panneaux)


def generer_h11(nom: str, angle: float | None = None, hb_mm: float = HB_H10) -> tuple[str, dict]:
    """Panneau d'animation H11 : 1 à 3 lignes, flèche facultative orientée par `angle` (degrés, 0 à droite)."""
    lignes = _lignes(nom)
    if not 1 <= len(lignes) <= 3:
        raise ValueError("H11 : 1 à 3 lignes de texte.")
    hc = hb_mm * UNITES_PAR_MM_REEL
    composees = [_texte("L5", l, hc) for l in lignes]
    w_texte = max(c[2] for c in composees)
    bloc = hc + 1.46 * hc * (len(lignes) - 1)
    h = bloc + 1.2 * hc
    w_fleche = 0.0
    if angle is not None:
        matrice = Identity.rotate(math.radians(ANGLE_H11 - angle)).scale(hc / 1600.0)
        x0, y0, x1, y1 = _bornes(_FLECHE_H11, matrice)
        w_fleche = x1 - x0
        h = max(h, y1 - y0 + 0.6 * hc)
    # La flèche se place du côté qu'elle montre.
    a_droite = angle is not None and math.cos(math.radians(angle)) > 0.1
    if angle is None:
        w, x_texte = w_texte + 1.34 * hc, 0.67 * hc
    else:
        w = 0.81 * hc + w_fleche + 0.64 * hc + w_texte + 0.67 * hc
        x_texte = 0.67 * hc if a_droite else 0.81 * hc + w_fleche + 0.64 * hc
    if w / UNITES_PAR_MM_REEL > LONGUEUR_MAX_H11 + 0.01:
        raise ValueError(
            f"H11 : {w / UNITES_PAR_MM_REEL / 1000.0:.2f} m de long, 8 m au plus (IISR-5, art. 88) : "
            "couper le nom ou réduire --hb."
        )
    balises = _cadre(0.0, 0.0, w, h, 0.125 * hc, 0.23 * hc, BLANC, MARRON)
    if angle is not None:
        cx = w - 0.81 * hc - w_fleche / 2.0 if a_droite else 0.81 * hc + w_fleche / 2.0
        # Centre de la boîte de la flèche tournée, ramené dans le repère du tracé d'origine.
        mx, my = Identity.rotate(math.radians(ANGLE_H11 - angle)).scale(hc / 1600.0).inverse().transformPoint(
            ((x0 + x1) / 2.0, (y0 + y1) / 2.0)
        )
        balises.append(
            _fleche(_FLECHE_H11, f"rotate({ANGLE_H11 - angle:g})", hc / 1600.0, cx, h / 2.0, (round(mx, 1), round(my, 1)))
        )
    base = (h - bloc) / 2.0 + hc
    for i, ligne in enumerate(composees):
        balises.append(_poser(ligne, x_texte, base + 1.46 * hc * i))
    return _sortie("H11", w, h, balises, hb_mm, {"L5"}, [(w, h)])


def _lire_dimensions(dimensions: str) -> tuple[float, float]:
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*[x×]\s*(\d+(?:\.\d+)?)\s*", dimensions or "")
    if not m:
        raise ValueError(f"Dimensions invalides : {dimensions!r} (attendu LONGUEURxHAUTEUR en mm, ex. 4000x2800).")
    return float(m[1]) * UNITES_PAR_MM_REEL, float(m[2]) * UNITES_PAR_MM_REEL


def _verifier_h12_h13(type_iisr: str, w: float, h: float) -> None:
    larg, haut = w / UNITES_PAR_MM_REEL, h / UNITES_PAR_MM_REEL
    surface = larg * haut / 1e6
    if not SURFACE_H12_H13[0] - 1e-6 <= surface <= SURFACE_H12_H13[1] + 1e-6:
        raise ValueError(f"{type_iisr} : surface de {surface:.2f} m², entre 2,80 et 20 m² (IISR-5, art. 88).")
    if min(larg, haut) < COTES_H12_H13[0] - 0.01 or max(larg, haut) > COTES_H12_H13[1] + 0.01:
        raise ValueError(
            f"{type_iisr} : {larg:.0f} × {haut:.0f} mm ; petit côté de 1,20 m au moins, grand côté de 8 m au plus."
        )


def generer_h12(
    dimensions: str, nom: str | None = None, image: Path | None = None, hb_mm: float = HB_H10
) -> tuple[str, dict]:
    """Panneau d'animation H12 : dessin seul, avec un registre facultatif au nom du lieu, compris dans les dimensions."""
    w, h = _lire_dimensions(dimensions)
    _verifier_h12_h13("H12", w, h)
    hc = hb_mm * UNITES_PAR_MM_REEL
    ep, rayon = 0.14 * hc, 0.3 * hc
    composees = [_texte("L5", l, hc) for l in _lignes(nom)]
    h_nom = (2.3 + 1.4 * (len(composees) - 1)) * hc if composees else 0.0
    h_dessin = h - (h_nom + 0.2 * hc if composees else 0.0)
    if h_dessin < 3.0 * hc or (composees and max(c[2] for c in composees) + 2.0 * (ep + 0.4 * hc) > w):
        raise ValueError("H12 : le nom ou le dessin ne tient pas dans ces dimensions.")
    balises = _cadre(0.0, 0.0, w, h_dessin, ep, rayon, BLANC, MARRON)
    balises.extend(_dessin(image, ep, ep, w - 2.0 * ep, h_dessin - 2.0 * ep, hc))
    panneaux = [(w, h_dessin)]
    if composees:
        y = h_dessin + 0.2 * hc
        balises.extend(_cadre(0.0, y, w, h_nom, ep, rayon, BLANC, MARRON))
        for i, ligne in enumerate(composees):
            balises.append(_poser(ligne, (w - ligne[2]) / 2.0, y + (1.65 + 1.4 * i) * hc))
        panneaux.append((w, h_nom))
    return _sortie("H12", w, h, balises, hb_mm, {"L5"} if composees else set(), panneaux)


def generer_h13(
    nom: str, image: Path | None = None, dimensions: str | None = None, hb_mm: float = HB_H10
) -> tuple[str, dict]:
    """Panneau d'animation H13 : registre au dessin puis registre de texte dans le même cadre."""
    composees = [_texte("L5", l, hb_mm * UNITES_PAR_MM_REEL) for l in _lignes(nom)]
    if not composees:
        raise ValueError("Un H13 porte un nom.")
    hc = hb_mm * UNITES_PAR_MM_REEL
    ep = 0.10 * hc  # listel et filet entre les registres
    h_texte = (1.8 + 1.4 * (len(composees) - 1)) * hc
    w_min = max(c[2] for c in composees) + 2.0 * (ep + 0.49 * hc)
    if dimensions:
        w, h = _lire_dimensions(dimensions)
        h_dessin = h - h_texte - 3.0 * ep
        if w < w_min - 0.5 or h_dessin < 2.0 * hc:
            raise ValueError("H13 : le nom ou le dessin ne tient pas dans ces dimensions.")
    else:
        w = w_min
        h_dessin = 0.498 * (w - 2.0 * ep)  # rapport du modèle
        h = h_dessin + h_texte + 3.0 * ep
    _verifier_h12_h13("H13", w, h)
    r_int = 0.09 * hc
    balises = [_aplat(BLANC, 0.0, 0.0, w, h, 0.21 * hc, filet=True)]
    balises.append(_aplat(MARRON, ep, ep, w - 2.0 * ep, h_dessin, r_int))
    balises.extend(_dessin(image, ep, ep, w - 2.0 * ep, h_dessin, hc))
    y = 2.0 * ep + h_dessin
    balises.append(_aplat(MARRON, ep, y, w - 2.0 * ep, h_texte, r_int))
    x = (w - max(c[2] for c in composees)) / 2.0
    for i, ligne in enumerate(composees):
        balises.append(_poser(ligne, x, y + (1.4 + 1.4 * i) * hc))
    return _sortie("H13", w, h, balises, hb_mm, {"L5"}, [(w, h)])


def _controler_h20(type_iisr: str, panneaux: list[PanneauH20]) -> None:
    if not 1 <= len(panneaux) <= (4 if type_iisr == "H22" else 1):
        raise ValueError(f"{type_iisr} : {'1 à 4 panneaux' if type_iisr == 'H22' else 'un seul panneau'}.")
    for p in panneaux:
        if type_iisr == "H23":
            if p.nom:
                raise ValueError("Un H23 ne porte pas de nom (arrêté du 24/11/1967, art. 5-9).")
        elif not 1 <= len(_lignes(p.nom)) <= 3:
            raise ValueError(f"{type_iisr} : un nom de 1 à 3 lignes.")
        if type_iisr in ("H22", "H23"):
            if p.direction not in DIRECTIONS_H:
                raise ValueError(f"{type_iisr} : direction obligatoire parmi {', '.join(DIRECTIONS_H)}.")
        elif p.direction:
            raise ValueError(f"{type_iisr} : pas de flèche.")


def generer_h20(
    type_iisr: str,
    panneaux: list[PanneauH20],
    hb_mm: float = HB_H20_H30,
    dv11: bool = False,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Panneaux H21 (localisation), H22 et H23 (présignalisation) et H24 (fin d'itinéraire)."""
    _controler_h20(type_iisr, panneaux)
    hc = hb_mm * UNITES_PAR_MM_REEL
    textes = [[_texte("L5", l, hc) for l in _lignes(p.nom)] for p in panneaux]
    n = max(2, max(len(t) for t in textes))
    h_nat = (2.30 + INTERLIGNE_H20 * (n - 1)) * hc  # deux lignes au moins : la case garde le logotype
    w_texte = max((l[2] for t in textes for l in t), default=0.0)
    if type_iisr == "H23":
        cases = [CASE_FLECHE_H23 * hc, CASE_H20 * hc]
    else:
        cases = [CASE_H20 * hc, MARGE_TEXTE_H20 * hc + w_texte + MARGE_DROITE_H20[type_iisr] * hc]
        if type_iisr == "H22":
            cases.append(CASE_H20 * hc)
    ep = EP_H20 * hc
    w_nat = sum(cases) + ep * (len(cases) + 1)
    w, hauteurs = w_nat, [h_nat] * len(panneaux)
    if not ajuste:
        longueur, normales = normaliser_panneaux(
            [h_nat / UNITES_PAR_MM_REEL] * len(panneaux), lambda _: w_nat / UNITES_PAR_MM_REEL
        )
        w, hauteurs = longueur * UNITES_PAR_MM_REEL, [v * UNITES_PAR_MM_REEL for v in normales]
    extra = w - w_nat

    balises: list[str] = []
    y = 0.0
    if dv11:
        bloc = composer_dv11()
        balises += [f'  <g transform="translate({(w - bloc.w) / 2.0:.1f},0)">', *bloc.balises, "  </g>"]
        y = bloc.h + ECART_DV11 * hc
    for p, lignes, h in zip(panneaux, textes, hauteurs):
        if type_iisr == "H23":
            contenu = ["fleche", "logo"]
            largeurs = [c + extra / 2.0 for c in cases]
            if p.direction not in FLECHE_A_GAUCHE:
                contenu, largeurs = contenu[::-1], largeurs[::-1]
        elif type_iisr == "H22":
            contenu = ["fleche", "nom", "logo"] if p.direction in FLECHE_A_GAUCHE else ["logo", "nom", "fleche"]
            largeurs = [cases[0], cases[1] + extra, cases[2]]
        else:
            contenu, largeurs = ["logo", "nom"], [cases[0], cases[1] + extra]
        balises.append(_aplat(BLANC, 0.0, y, w, h, RAYON_H20 * hc, filet=True))
        x = ep
        for rang, (genre, larg) in enumerate(zip(contenu, largeurs)):
            r_g = (RAYON_H20 - EP_H20) * hc if rang == 0 else 0.0
            r_d = (RAYON_H20 - EP_H20) * hc if rang == len(contenu) - 1 else 0.0
            balises.append(_aplat(MARRON, x, y + ep, larg, h - 2.0 * ep, r_g, r_d, r_d, r_g))
            cx, cy = x + larg / 2.0, y + h / 2.0
            if genre == "fleche":
                balises.append(_fleche_h20(p.direction, cx, cy, hc))
            elif genre == "logo" and p.logo:
                cote = COTE_LOGO * hc
                balises.append(inserer_logo(p.logo, cx - cote / 2.0, cy - cote / 2.0, cote))
            elif genre == "logo":
                cote, filet = CADRE_LOGO * hc, FILET_CADRE * hc
                balises.append(_aplat(BLANC, cx - cote / 2.0, cy - cote / 2.0, cote, cote, 0.0))
                cote -= 2.0 * filet
                balises.append(_aplat(MARRON, cx - cote / 2.0, cy - cote / 2.0, cote, cote, 0.0))
            else:
                bloc_h = hc + INTERLIGNE_H20 * hc * (len(lignes) - 1)
                base = y + (h - bloc_h) / 2.0 + hc
                for i, ligne in enumerate(lignes):
                    balises.append(_poser(ligne, x + MARGE_TEXTE_H20 * hc + extra / 2.0, base + INTERLIGNE_H20 * hc * i))
            x += larg + ep
        if type_iisr == "H24":
            balises.append(barre_de_sortie(ep, y + ep, w - 2.0 * ep, h - 2.0 * ep, 0.36 * hc, (RAYON_H20 - EP_H20) * hc))
        y += h + ECART_ENSEMBLE * hc
    haut = y - ECART_ENSEMBLE * hc
    meta_panneaux = [(w, h) for h in hauteurs]
    if dv11:
        meta_panneaux.insert(0, (bloc.w, bloc.h))
    polices = {"L5"} if type_iisr != "H23" else set()
    return _sortie(type_iisr, w, haut, balises, hb_mm, polices, meta_panneaux)


def _charger_ideogramme(code: str) -> str:
    """Chemin relatif à `signaux/` d'un idéogramme `ID*` (patrimoine : ID16a, ID16b, ID16d, ID16e)."""
    m = re.fullmatch(r"ID(\d{1,2})([a-z]?)", code, re.IGNORECASE)
    relatif = f"ideogrammes/ID{m[1]}{m[2].lower()}.svg" if m else ""
    if not m or not (DOSSIER_SIGNAUX / relatif).exists():
        raise ValueError(f"Idéogramme inconnu : {code!r} (ID16a, ID16b, ID16d, ID16e ou autre ID* du dépôt).")
    return relatif


def _dessiner_ideogramme(relatif: str, x: float, y: float, cote: float) -> list[str]:
    """Idéogramme dans un carré de côté `cote` ; d'un ID16, seul le carré marron est gardé, comme sur les modèles."""
    if not relatif.startswith("ideogrammes/ID16"):
        return dessiner_fichier(relatif, x, y, cote)
    # Le fichier entoure le carré marron (3147 à 17148) d'une marge blanche et d'un filet noir.
    traces = [
        t for t in charger_fichier(relatif)[3] if 'stroke="#1b1918"' not in t and 'd="M 2654,5771 H 17650' not in t
    ]
    transformation = f"translate({x:.1f},{y:.1f}) scale({cote / 14001.0:.6f}) translate(-3147,-6289)"
    return [f'  <g transform="{transformation}" stroke-width="28.222">', *traces, "  </g>"]


def _mention_h30(brut: str, hc: float, polices: set[str]) -> tuple:
    """Ligne en italique L4-clair (`~`) ou en capitales L1."""
    italique = brut.startswith("~")
    police = "L4-clair" if italique else "L1"
    polices.add(police)
    texte = ORDINAL_RE.sub(r"^\1", brut.lstrip("~").strip()) if italique else brut.strip()
    return _texte(police, texte, hc, INTERLETTRAGE_ITALIQUE if italique else INTERLETTRAGE_DROIT, petits_mots=True)


def generer_h30(
    type_iisr: str,
    nom: str,
    ideogramme: str | None = None,
    distance: str | None = None,
    suivre: str | None = None,
    direction: str | None = None,
    image: Path | None = None,
    hauteur_dessin_mm: float | None = None,
    hb_mm: float = HB_H20_H30,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Panneaux du patrimoine H31 (nom et direction), H32 (avec dessin) et H33 (dessin et nom)."""
    hc = hb_mm * UNITES_PAR_MM_REEL
    polices: set[str] = set()
    lignes = [_mention_h30(l, hc, polices) for l in _lignes(nom)]
    if not 1 <= len(lignes) <= 3:
        raise ValueError(f"{type_iisr} : un nom de 1 à 3 lignes.")
    if type_iisr == "H33" and (suivre or direction):
        raise ValueError("Un H33 ne porte pas de direction (arrêté du 24/11/1967, art. 5-9).")
    if type_iisr != "H33" and bool(suivre) == bool(direction):
        raise ValueError(f"{type_iisr} : une direction, par --suivre ou par --direction.")
    if type_iisr == "H31" and (image or hauteur_dessin_mm):
        raise ValueError("Un H31 n'a pas de registre graphique.")

    # Registre au nom : idéogramme, lignes, distance.
    h_nom = (2.19 + 1.5 * (len(lignes) - 1)) * hc
    cote = 0.683 * h_nom if ideogramme else 0.0
    chemin_ideo = _charger_ideogramme(ideogramme) if ideogramme else None
    if ideogramme:
        x_nom = 0.70 * hc + cote + (0.97 if len(lignes) > 1 else 0.48) * hc
    else:
        x_nom = 0.70 * hc
    w_nom = max(l[2] for l in lignes)
    l_dist = None
    if distance:
        nombre = re.fullmatch(r"\s*(\d+(?:,\d+)?)\s*(?:km)?\s*", distance.replace(".", ","))
        if not nombre:
            raise ValueError(f"{type_iisr} : distance en kilomètres attendue, et non {distance!r}.")
        polices.add("L4-clair")
        l_dist = _texte("L4-clair", nombre[1], hc)
    w_min = x_nom + w_nom + (1.5 * hc + l_dist[2] + 0.58 * hc if l_dist else 0.6 * hc)

    # Registre de direction : « suivre CAHORS » ou texte libre.
    morceaux: list[tuple] = []
    if suivre:
        morceaux = [_mention_h30("~suivre", hc, polices), _mention_h30(suivre.lstrip("~"), hc, polices)]
    elif direction:
        morceaux = [_mention_h30(direction, hc, polices)]
    w_dir = sum(m[2] for m in morceaux) + 1.15 * hc * max(0, len(morceaux) - 1)
    if morceaux:
        w_min = max(w_min, w_dir + 2.0 * hc)

    textuels = [h_nom] + ([2.19 * hc] if morceaux else [])
    w, hauteurs = w_min, list(textuels)
    if not ajuste:
        longueur, normales = normaliser_panneaux(
            [h / UNITES_PAR_MM_REEL for h in textuels], lambda _: w_min / UNITES_PAR_MM_REEL
        )
        w, hauteurs = longueur * UNITES_PAR_MM_REEL, [v * UNITES_PAR_MM_REEL for v in normales]

    ep, rayon = EP_H30 * hc, RAYON_H30 * hc
    balises: list[str] = []
    panneaux: list[tuple[float, float]] = []
    y = 0.0
    if type_iisr != "H31":
        if hauteur_dessin_mm:
            h_dessin = hauteur_dessin_mm * UNITES_PAR_MM_REEL
        else:
            h_dessin = RAPPORT_DESSIN[type_iisr] * w
            if not ajuste:  # arrondi aux 50 mm
                h_dessin = round(h_dessin / (50.0 * UNITES_PAR_MM_REEL)) * 50.0 * UNITES_PAR_MM_REEL
        if h_dessin < 2.0 * hc:
            raise ValueError(f"{type_iisr} : registre graphique trop bas.")
        balises.extend(_cadre(0.0, 0.0, w, h_dessin, ep, rayon, BLANC, MARRON))
        balises.extend(_dessin(image, ep, ep, w - 2.0 * ep, h_dessin - 2.0 * ep, hc))
        panneaux.append((w, h_dessin))
        y = h_dessin + ECART_REGISTRES * hc

    h = hauteurs[0]
    balises.extend(_cadre(0.0, y, w, h, ep, rayon, MARRON, BLANC))
    # Sans distance, l'idéogramme et le nom restent ensemble au milieu du registre élargi.
    dx = 0.0 if l_dist else (w - (x_nom + w_nom + 0.6 * hc)) / 2.0
    if chemin_ideo:
        balises.extend(_dessiner_ideogramme(chemin_ideo, 0.70 * hc + dx, y + (h - cote) / 2.0, cote))
    bloc = hc + INTERLIGNE_H30 * hc * (len(lignes) - 1)
    base = y + (h - bloc) / 2.0 + hc
    for i, ligne in enumerate(lignes):
        x = x_nom + dx if ideogramme or l_dist else (w - w_nom) / 2.0
        balises.append(_poser(ligne, x, base + INTERLIGNE_H30 * hc * i, NOIR))
    if l_dist:
        balises.append(_poser(l_dist, w - 0.58 * hc - l_dist[2], y + (h + hc) / 2.0, NOIR))
    panneaux.append((w, h))
    y += h
    if morceaux:
        y += ECART_REGISTRES * hc
        h = hauteurs[1]
        balises.extend(_cadre(0.0, y, w, h, ep, rayon, MARRON, BLANC))
        x = (w - w_dir) / 2.0
        for morceau in morceaux:
            balises.append(_poser(morceau, x, y + (h + hc) / 2.0, NOIR))
            x += morceau[2] + 1.15 * hc
        panneaux.append((w, h))
        y += h

    surface = w * y / UNITES_PAR_MM_REEL**2 / 1e6
    if surface > SURFACE_MAX_H30 + 1e-6:
        raise ValueError(f"{type_iisr} : surface de {surface:.2f} m², 5 m² au plus (IISR-5, art. 88-2) : réduire --hb.")
    return _sortie(type_iisr, w, y, balises, hb_mm, polices, panneaux)
