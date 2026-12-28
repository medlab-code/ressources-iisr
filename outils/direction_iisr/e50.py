# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Bornes et plaquettes de repérage E51, E52, E53, E54 et E57.

Arrêté du 24/11/1967, art. 5-7 § C ; IISR-5, art. 99-5 et annexe 25.

L'IISR dit les bornes et plaquettes « normalisées » (art. 99-1) sans cote ni référence de norme. Les modèles de
`signaux/localisation/e/` sont au 1:10 dans l'original du Cerema (`width` / `height` ramenées au 1:5 dans le dépôt,
`viewBox` inchangée) : borne de 350 × 650 mm (500 × 650 sur autoroute),
plaquettes de 350 × 250 et 250 × 250 mm, comme aux catalogues des fabricants (BFC Signaux, Signaux Girod, Isosign). Le modèle de
l'E51 n'est à aucune échelle utile : 300 mm de large par défaut, d'après les mêmes catalogues.
`--largeur` (mm réels) met tout le dessin à l'échelle. Cotes ci-dessous en unités des modèles (10 = 1 mm réel, sauf E51).
"""

from __future__ import annotations

import re

from .constantes import BLANC, CONTOUR, CYAN, JAUNE, NOIR, ROUGE, UNITES_PAR_MM_REEL
from .symboles import dessiner_symbole
from .texte import vectoriser_ligne
from .trace import assembler_svg, chemin_rect_arrondi

REFERENCE = "arrêté du 24/11/1967, art. 5-7 § C ; IISR-5, art. 99-5 et annexe 25"

# Réseau : couleur, couleur et police du numéro, lettres admises (les mêmes que sur les cartouches E40),
# mot qui précède l'altitude et sa hauteur de capitale, hauteur du bandeau d'une plaquette horizontale.
RESEAUX: dict[str, dict] = {
    "E52": {"fond": ROUGE, "texte": BLANC, "police": "L2", "lettres": "AN", "alt": ("altitude", 550.0), "bandeau": 800.0},
    "E53": {"fond": JAUNE, "texte": NOIR, "police": "L1", "lettres": "D", "alt": ("alt.", 627.0), "bandeau": 1240.0},
    "E54": {"fond": BLANC, "texte": NOIR, "police": "L1", "lettres": "CRV", "alt": ("alt.", 627.0), "bandeau": 1240.0},
    "E57": {"fond": CYAN, "texte": BLANC, "police": "L2", "lettres": "M", "alt": ("alt.", 627.0), "bandeau": 1240.0},
}
TYPES_E50 = tuple(f"{reseau}{variante}" for reseau in RESEAUX for variante in "abc")
ROCADE_SENS = {"interieur": "INTÉRIEUR", "exterieur": "EXTÉRIEUR"}

# Borne (`E52a_ex1.svg`) : demi-cercle puis corps de 1,355 fois la largeur.
L_BORNE = 3504.0
H_BORNE = L_BORNE / 2.0 + 1.355 * L_BORNE
# Borne d'autoroute (`E52a_ex2.svg`) : 500 mm de large pour la même hauteur.
L_BORNE_AUTOROUTE = 5004.0
# Vue de côté et son écart avec la face (`E52a_ex3.svg`).
L_COTE, ECART_COTE = 2504.0, 1838.0
# Plaquette (`E52c_ex2.svg`, `E53c_ex1.svg`), plaquette carrée (`E52c_ex1.svg`) et E51 (`E51.svg`).
L_PLAQUETTE, H_BLANC, L_CARRE = 3504.0, 1700.0, 2500.0
L_E51, H_E51 = 10560.0, 5130.0

# Blanc entre deux lettres voisines et entre deux mots, en hauteur de capitale (modèles plus serrés que la police).
SERRE_ROUTE, SERRE_MENTION, ESPACE = 0.14, 0.16, 0.5

# Échelle par défaut : unités SVG (20 = 1 mm réel) par unité d'un modèle (viewBox lue au 1:10), et largeur de l'E51 en mm.
ECHELLE_MODELES = 2.0
LARGEUR_E51_MM = 300.0

Ligne = tuple[list[tuple[str, float]], float]


def _naturelle(police: str, texte: str, cap: float) -> Ligne:
    """Ligne à l'approche de la police : [(tracé, abscisse depuis le bord gauche du dessin)] et largeur."""
    d, (xmin, _, xmax, _), _ = vectoriser_ligne(police, texte, cap)
    return [(d, -xmin)], xmax - xmin


def _serree(police: str, texte: str, cap: float, blanc: float) -> Ligne:
    """Ligne composée lettre à lettre avec un blanc constant entre les dessins."""
    pieces: list[tuple[str, float]] = []
    x = 0.0
    for caractere in texte.strip():
        if caractere.isspace():
            x += (ESPACE - blanc) * cap
            continue
        d, (xmin, _, xmax, _), _ = vectoriser_ligne(police, caractere, cap)
        pieces.append((d, x - xmin))
        x += xmax - xmin + blanc * cap
    return pieces, x - blanc * cap


def _espacee(police: str, texte: str, cap: float, approche: float) -> Ligne:
    """Ligne aux lettres écartées de `approche` hauteurs de capitale (altitude des modèles)."""
    pieces: list[tuple[str, float]] = []
    x, droite, gauche = 0.0, 0.0, None
    for caractere in texte:
        d, (xmin, _, xmax, _), avance = vectoriser_ligne(police, caractere, cap)
        gauche = xmin if gauche is None else gauche
        pieces.append((d, x - gauche))
        droite = x - gauche + xmax
        x += avance + approche * cap
    return pieces, droite


def _pr(pr: str, cap: float, reduction: float = 0.76, blanc: float = 0.1) -> Ligne:
    """Point de repère ; virgule et décimales plus petites et serrées, sur la même ligne de base."""
    entier, _, decimales = pr.partition(",")
    pieces, largeur = _naturelle("L1", entier, cap)
    if decimales:
        for texte in (",", decimales):
            morceau, l_texte = _serree("L1", texte, cap * reduction, 0.14)
            pieces += [(d, largeur + blanc * cap + dx) for d, dx in morceau]
            largeur += blanc * cap + l_texte
    return pieces, largeur


def _ajuster(composer, cap: float, maxi: float) -> tuple[Ligne, float]:
    """Compose avec `composer(cap)` et réduit la capitale si la ligne dépasse `maxi`."""
    ligne = composer(cap)
    if ligne[1] > maxi:
        cap *= maxi / ligne[1]
        ligne = composer(cap)
    return ligne, cap


def _poser(ligne: Ligne, x: float, base: float, couleur: str = NOIR) -> list[str]:
    return [
        f'  <path fill="{couleur}" stroke="none" transform="translate({x + dx:.1f},{base:.1f})" d="{d}" />'
        for d, dx in ligne[0]
    ]


def _centrer(ligne: Ligne, centre: float, base: float, couleur: str = NOIR) -> list[str]:
    return _poser(ligne, centre - ligne[1] / 2.0, base, couleur)


def _rect(x: float, y: float, w: float, h: float, fond: str) -> str:
    return (
        f'  <path fill="{fond}" stroke="{CONTOUR}" stroke-width="10" d="{chemin_rect_arrondi(x, y, w, h, 0.0)}" />'
    )


def _fleche(x: float, y: float, cote: float, sens: str, couleur: str) -> str:
    """Triangle du sens des PR croissants, inscrit dans un carré dont le coin haut gauche est en (x, y)."""
    pointe, base = (x, x + cote) if sens == "gauche" else (x + cote, x)
    return (
        f'  <path fill="{couleur}" stroke="none" d="M {pointe:.1f},{y + cote / 2.0:.1f} '
        f'L {base:.1f},{y:.1f} V {y + cote:.1f} Z" />'
    )


def _element_su4(x: float, y: float, cote: float) -> list[str]:
    """Élément de rocade : carré blanc au symbole SU4, sous la borne ou la plaquette."""
    return [_rect(x, y, cote, cote, BLANC), *dessiner_symbole("SU4", x + 0.1 * cote, y + 0.1 * cote, 0.8 * cote)]


def _lire_pr(type_iisr: str, pr: str) -> str:
    texte = str(pr).strip().replace(".", ",")
    if not re.fullmatch(r"\d{1,4}(,\d{1,3})?", texte):
        raise ValueError(f"{type_iisr} : point de repère invalide {pr!r} (« 12 » ou « 14,200 »).")
    return texte


def _lire_route(type_iisr: str, route: str | None) -> str:
    lettres = RESEAUX[type_iisr[:3]]["lettres"]
    texte = " ".join((route or "").upper().split())
    if not re.fullmatch(rf"[{lettres}] ?\d{{1,4}}[A-Z]?", texte):
        raise ValueError(
            f"{type_iisr} : numéro de route {route!r} non admis (lettre {' ou '.join(lettres)} puis un numéro)."
        )
    return texte


def _document(type_iisr: str, w: float, h: float, largeur_reference: float, largeur: float | None,
              balises: list[str], polices: set[str]) -> tuple[str, dict]:
    """Met le dessin à l'échelle demandée (`largeur` en mm de l'élément principal) et l'enveloppe."""
    if largeur is not None and not 20.0 <= largeur <= 5000.0:
        raise ValueError(f"{type_iisr} : largeur {largeur:g} mm hors limites (20 à 5000).")
    echelle = ECHELLE_MODELES if largeur is None else largeur * UNITES_PAR_MM_REEL / largeur_reference
    if echelle != 1.0:
        balises = [f'  <g transform="scale({echelle:.6f})">', *balises, "  </g>"]
    dimensions = [round(v * echelle / UNITES_PAR_MM_REEL, 1) for v in (w, h)]
    svg = assembler_svg(w * echelle / UNITES_PAR_MM_REEL, h * echelle / UNITES_PAR_MM_REEL, balises)
    return svg, {
        "type_iisr": type_iisr,
        "reference": REFERENCE,
        "dimensions_reelles_mm": dimensions,
        "polices": sorted(polices),
    }


def generer_e51(pr: str, largeur: float | None = None) -> tuple[str, dict]:
    """Génère la plaquette E51, qui ne porte que le point de repère."""
    texte = _lire_pr("E51", pr)
    ligne, cap = _ajuster(lambda c: _pr(texte, c, 0.795, 0.13), 3232.0, 0.85 * L_E51)
    balises = [_rect(0.0, 0.0, L_E51, H_E51, BLANC), *_centrer(ligne, L_E51 / 2.0, (H_E51 + cap) / 2.0)]
    return _document("E51", L_E51, H_E51, L_E51, LARGEUR_E51_MM if largeur is None else largeur, balises, {"L1"})


def _borne(type_iisr, route, pr, sens, mot_rocade, altitude, cote, fleche, localite, rocade, autoroute):
    """Dessin d'une borne (variantes a et b) : (balises, largeur, hauteur, polices)."""
    reseau = RESEAUX[type_iisr[:3]]
    w = L_BORNE_AUTOROUTE if autoroute else L_BORNE
    r = w / 2.0
    x0 = L_COTE + ECART_COTE if cote else 0.0
    centre = x0 + r
    polices = {"L1", reseau["police"]}

    dome = f"M {x0:.1f},{r:.1f} A {r:.1f},{r:.1f} 0 0 1 {x0 + w:.1f},{r:.1f} Z"
    balises = [
        _rect(x0, r, w, H_BORNE - r, BLANC),
        f'  <path fill="{reseau["fond"]}" stroke="{CONTOUR}" stroke-width="10" d="{dome}" />',
    ]
    cap_route, blanc = (0.252 * w, 0.2) if autoroute else (0.233 * w, SERRE_ROUTE)
    numero, _ = _ajuster(lambda c: _serree(reseau["police"], route, c, blanc), cap_route, 0.76 * w)
    balises += _centrer(numero, centre, 0.417 * w, reseau["texte"])

    if mot_rocade:
        mot, _ = _ajuster(lambda c: _serree("L1", mot_rocade, c, SERRE_MENTION), 409.0, 0.86 * w)
        balises += _centrer(mot, centre, r + 608.0)

    if autoroute:
        base_pr, cap_pr = (3850.0, 1001.0) if altitude else (5505.0, 2018.0)
    else:
        base_pr, cap_pr = (3612.0, 1001.0) if altitude else (4754.0, 1265.0)
    if not cote:
        ligne, _ = _ajuster(lambda c: _pr(pr, c), cap_pr, 0.8 * w)
        balises += _centrer(ligne, centre, base_pr)
        if sens:
            lettre = _naturelle("L1", sens, 504.0)
            # Avec l'altitude, le bas est occupé : le sens passe sur la ligne du PR.
            x_sens = x0 + w - (100.0 if altitude else 307.0) - lettre[1]
            if altitude and x_sens < centre + ligne[1] / 2.0 + 100.0:
                raise ValueError(f"{type_iisr} : PR, sens et altitude ne tiennent pas ensemble ; ajouter --cote.")
            balises += _poser(lettre, x_sens, base_pr if altitude else 6250.0 if autoroute else 6107.0)

    if localite:
        # « GAP 5,3 » : la localité et la distance sont écartées comme sur `E52a_ex3.svg`.
        m = re.fullmatch(r"(.*?)\s+(\d+(?:,\d+)?)", localite.strip())
        parties = [m[1], m[2]] if m else [localite.strip()]

        def composer(c: float) -> Ligne:
            pieces, x = [], 0.0
            for rang, partie in enumerate(parties):
                p, l_partie = _serree("L1", partie, c, 0.2)
                x += 2.46 * c if rang else 0.0
                pieces += [(d, x + dx) for d, dx in p]
                x += l_partie
            return pieces, x

        ligne, _ = _ajuster(composer, 389.0, 0.86 * w)
        base = 3554.0 if cote else (4200.0 if altitude else 5560.0)
        balises += _centrer(ligne, centre, base)

    if altitude:
        polices.add("L4-clair")
        mot, cap = reseau["alt"]
        for texte, base in ((mot, 5070.0), (f"{altitude}m", 6125.0)):
            ligne, _ = _ajuster(lambda c, t=texte: _espacee("L4-clair", t, c, 0.1), cap, 0.9 * w)
            balises += _centrer(ligne, centre, base)

    h = H_BORNE
    if cote:
        balises.append(_rect(0.0, r, L_COTE, H_BORNE - r, BLANC))
        balises.append(_rect(0.0, 0.0, L_COTE, r, reseau["fond"]))
        balises.append(_fleche((L_COTE - 501.0) / 2.0, 2228.0, 501.0, fleche or "gauche", NOIR))
        ligne, _ = _ajuster(lambda c: _pr(pr, c), 1001.0, 0.88 * L_COTE)
        balises += _centrer(ligne, L_COTE / 2.0, 4121.0)
        if sens:
            balises += _centrer(_naturelle("L1", sens, 1001.0), L_COTE / 2.0, 5768.0)
    if rocade:
        balises += _element_su4(x0, h, w)
        h += w
    return balises, x0 + w, h, polices


def _plaquette(type_iisr, route, pr, sens, mot_rocade, fleche, rocade):
    """Dessin d'une plaquette (variante c) : (balises, largeur, hauteur, largeur de référence, polices)."""
    reseau = RESEAUX[type_iisr[:3]]
    # Avec INTÉRIEUR ou EXTÉRIEUR, disposition carrée.
    if mot_rocade:
        w, bandeau, cap_route, cap_fleche, marge = L_CARRE, 801.0, 507.0, 400.0, 150.0
    else:
        w, bandeau, cap_route, cap_fleche, marge = L_PLAQUETTE, reseau["bandeau"], 500.0, 502.0, 473.0
    h = bandeau + H_BLANC
    balises = [_rect(0.0, bandeau, w, H_BLANC, BLANC), _rect(0.0, 0.0, w, bandeau, reseau["fond"])]

    x_fleche = w - marge - cap_fleche
    place = x_fleche if fleche else w
    numero, cap = _ajuster(
        lambda c: _serree(reseau["police"], route, c, SERRE_ROUTE), cap_route, place - (150.0 if fleche else 0.16 * w)
    )
    balises += _centrer(numero, place / 2.0, (bandeau + cap) / 2.0, reseau["texte"])
    if fleche:
        balises.append(_fleche(x_fleche, (bandeau - cap_fleche) / 2.0, cap_fleche, fleche, reseau["texte"]))

    if mot_rocade:
        mot, _ = _ajuster(lambda c: _serree("L1", mot_rocade, c, SERRE_MENTION), 263.0, 0.9 * w)
        balises += _centrer(mot, w / 2.0, bandeau + 431.0)
        ligne, _ = _ajuster(lambda c: _pr(pr, c), 520.0, 0.88 * w)
        balises += _centrer(ligne, w / 2.0, bandeau + 1126.0)
        if sens:
            lettre = _naturelle("L1", sens, 300.0)
            balises += _poser(lettre, w - 160.0 - lettre[1], bandeau + 1550.0)
    else:
        # PR et sens sur la même ligne, réduits ensemble s'ils débordent.
        def composer(c: float) -> Ligne:
            pieces, largeur = _pr(pr, c)
            if sens:
                p, l_sens = _naturelle("L1", sens, c)
                pieces = pieces + [(d, largeur + 0.69 * c + dx) for d, dx in p]
                largeur += 0.69 * c + l_sens
            return pieces, largeur

        ligne, cap = _ajuster(composer, 996.0, 0.84 * w)
        balises += _centrer(ligne, w / 2.0, bandeau + (H_BLANC + cap) / 2.0)

    reference = w
    if rocade:
        balises += _element_su4(0.0, h, w)
        h += w
    return balises, w, h, reference, {"L1", reseau["police"]}


def generer_e50(
    type_iisr: str,
    route: str,
    pr: str,
    sens: str | None = None,
    rocade_sens: str | None = None,
    altitude: str | int | None = None,
    cote: bool = False,
    fleche: str | None = None,
    localite: str | None = None,
    rocade: bool = False,
    largeur: float | None = None,
    autoroute: bool = False,
) -> tuple[str, dict]:
    """Génère une borne (a, b) ou une plaquette (c) E52, E53, E54 ou E57."""
    if type_iisr not in TYPES_E50:
        raise ValueError(f"Type E50 inconnu : {type_iisr!r} ({', '.join(TYPES_E50)}).")
    variante = type_iisr[-1]
    route = _lire_route(type_iisr, route)
    pr = _lire_pr(type_iisr, pr)
    if sens is not None:
        sens = sens.strip().upper()
        if sens not in ("D", "G"):
            raise ValueError(f"{type_iisr} : sens « {sens} » invalide (D ou G).")
    if rocade_sens is not None and rocade_sens not in ROCADE_SENS:
        raise ValueError(f"{type_iisr} : sens de rocade invalide {rocade_sens!r} (interieur ou exterieur).")
    if fleche is not None and fleche not in ("gauche", "droite"):
        raise ValueError(f"{type_iisr} : flèche invalide {fleche!r} (gauche ou droite).")
    if variante == "b":
        altitude = "" if altitude is None else str(altitude).strip()
        if not re.fullmatch(r"[1-9]\d{0,3}", altitude):
            raise ValueError(f"{type_iisr} : altitude obligatoire, en mètres sans unité (« 1050 »).")
    elif altitude is not None:
        raise ValueError(f"{type_iisr} : pas d'altitude (réservée aux bornes E52b, E53b, E54b et E57b).")
    mot_rocade = ROCADE_SENS.get(rocade_sens)
    if autoroute:
        if variante == "c" or not route.startswith("A"):
            raise ValueError(f"{type_iisr} : le format autoroute est réservé aux bornes E52a et E52b d'une route « A ».")
        if cote or localite or (altitude and mot_rocade):
            raise ValueError(
                f"{type_iisr} : format autoroute sans vue de côté ni localité, ni altitude avec un sens de rocade."
            )

    if variante == "c":
        if cote or localite:
            raise ValueError(f"{type_iisr} : ni vue de côté ni localité sur une plaquette.")
        balises, w, h, reference, polices = _plaquette(type_iisr, route, pr, sens, mot_rocade, fleche, rocade)
    else:
        if fleche and not cote:
            raise ValueError(f"{type_iisr} : la flèche d'une borne est sur la vue de côté (ajouter --cote).")
        balises, w, h, polices = _borne(
            type_iisr, route, pr, sens, mot_rocade, altitude, cote, fleche, localite, rocade, autoroute
        )
        reference = L_BORNE_AUTOROUTE if autoroute else L_BORNE
    return _document(type_iisr, w, h, reference, largeur, balises, polices)
