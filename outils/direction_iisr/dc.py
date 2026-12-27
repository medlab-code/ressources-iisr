# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Ensembles de panneaux d'information locale Dc29 et Dc43, et panneaux piétons Dp29 et Dp43.

Arrêté du 24/11/1967, art. 5-4 et 5-5 § B ; IISR-5, art. 94 à 95-4 ; IISR-1, art. 5-3 § 2 et art. 11.

Un ensemble compte 1 à 6 panneaux de mêmes dimensions, dont 4 au plus par direction, empilés dans l'ordre
donné avec un écart de 0,12 H. Un panneau porte une mention. La hauteur des caractères (Hc = Hb) ne dépend
pas de la couleur du fond (IISR-5, art. 94-1). Proportions relevées sur `signaux/direction/dc/*_dc.svg` ;
les Dp29 et Dp43 n'ont pas d'autre modèle que l'annexe 21 de l'IISR.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
import math
import re
import unicodedata

from .constantes import BLANC, BLEU, CONTOUR, DOSSIER_SIGNAUX, JAUNE, NOIR, UNITES_PAR_MM_REEL, VERT
from .d43 import chemin_fleche_d43
from .dimensions import dimensions_panneaux
from .symboles import dessiner_fichier
from .texte import vectoriser_ligne
from .trace import assembler_svg, chemin_rect_arrondi

# Longueurs admises par hauteur, en mm : cases cochées des tableaux de l'IISR (1re partie, art. 5-3 § 2).
LONGUEURS_DC: dict[int, tuple[int, ...]] = {
    80: (800,),
    100: (800, 1000),
    120: (800, 1000, 1300),
    150: (800, 1000, 1300, 1600),
    200: (800, 1000, 1300, 1600),
    250: (800, 1000, 1300, 1600),
    300: (800, 1000, 1300, 1600),
}
LONGUEURS_DP: dict[int, tuple[int, ...]] = {
    80: (800, 1000),
    **{h: (800, 1000, 1300) for h in (100, 120, 150, 200, 250, 300)},
}

POSITION = ("droite", "gauche")
PRESIGNALISATION = ("droite", "gauche", "haut", "haut-droite", "haut-gauche")
TYPES_LOCAUX: dict[str, dict] = {
    "Dc29": {"hb": 80.0, "hbs": (62.5, 80.0, 100.0), "directions": POSITION, "pieton": False},
    "Dc43": {"hb": 80.0, "hbs": (62.5, 80.0, 100.0), "directions": PRESIGNALISATION, "pieton": False},
    "Dp29": {"hb": 50.0, "hbs": (40.0, 50.0, 62.5, 80.0), "directions": POSITION, "pieton": True},
    "Dp43": {"hb": 50.0, "hbs": (40.0, 50.0, 62.5, 80.0), "directions": PRESIGNALISATION, "pieton": True},
}

# Fonds des modèles et de l'annexe 21 : couleur et couleur du texte relevées.
FONDS: dict[str, tuple[str, str]] = {
    "violet": ("#8265ab", BLANC),
    "gris bleu": ("#cad5e4", NOIR),
    "magenta": ("#ff00ff", BLANC),
    "vert gris": ("#405e5f", BLANC),
    "vert pale": ("#bbdfaa", NOIR),
    "rose": ("#ea8cea", BLANC),
    "moutarde": ("#d3d36e", NOIR),
    "taupe": ("#b0a6a6", NOIR),
    "bleu fonce": ("#103a5b", BLANC),
    "brun fonce": ("#371e28", BLANC),
}
# Couleurs de la signalisation de direction, avec les teintes voisines des modèles du Cerema.
COULEURS_DIRECTION: dict[str, tuple[str, ...]] = {
    "bleu": (BLEU, "#0000ff"),
    "vert": (VERT, "#35b135"),
    "blanc": (BLANC, "#ffffff"),
    "jaune": (JAUNE, "#ffff00"),
}
ECART_COULEUR = 60.0  # distance RVB en deçà de laquelle un fond est refusé

# Cotes en multiples de Hb, sauf mention contraire.
MARGE = 0.5
IDEOGRAMME = 1.5  # côté, liseré blanc du fichier compris
ECART_IDEOGRAMMES = 0.3
ECART_TEXTE = 0.5  # entre idéogramme et texte
ECART_TEMPS = 0.8
ECART_FLECHE = 0.8
COLONNE_FLECHE = 1.5  # largeur de la flèche gauche ou droite ; les autres sont centrées dans la colonne
HC_FLECHE = 0.75  # `chemin_fleche_d43` à cette échelle donne les flèches des modèles Dc43
# Étoiles (`Dc43_ex1_dc.svg`) : hauteur, pas, élévation au-dessus de la ligne de base, blanc avant la première.
ETOILE_H, ETOILE_PAS, ETOILE_BAS, ETOILE_ECART = 0.54, 0.70, 0.07, 1.0
# En multiples de la hauteur H du panneau.
ECART_PANNEAUX = 0.12
RAYON = 0.08
PROFONDEUR_POINTE = 0.62
FILET = 10


@dataclass
class PanneauLocal:
    direction: str
    mention: str
    ideogrammes: list[str] = field(default_factory=list)
    fond: str | None = None
    etoiles: int = 0
    temps: str | None = None
    accessible: bool = True


def lire_panneau(spec: str) -> PanneauLocal:
    """Analyse « direction:mention|ID1a|fond=violet|etoiles=3|temps=10 min|non-accessible »."""
    champs = [c.strip() for c in spec.split("|")]
    direction, sep, mention = champs[0].partition(":")
    if not sep or not mention.strip():
        raise ValueError(f"Panneau invalide {spec!r} (attendu « direction:mention|ID1a|fond=violet »).")
    panneau = PanneauLocal(direction.strip().lower(), mention.strip())
    for champ in champs[1:]:
        cle, sep, valeur = (p.strip() for p in champ.partition("="))
        cle = _sans_accent(cle)
        if not sep and cle.startswith("id"):
            panneau.ideogrammes.append(champ)
        elif not sep and cle == "non accessible":
            panneau.accessible = False
        elif cle == "fond" and valeur:
            panneau.fond = valeur
        elif cle == "etoiles" and re.fullmatch(r"\d+", valeur):
            panneau.etoiles = int(valeur)
            if not 1 <= panneau.etoiles <= 5:
                raise ValueError(f"Nombre d'étoiles invalide : {valeur} (1 à 5).")
        elif cle in ("temps", "distance") and valeur and panneau.temps is None:
            panneau.temps = valeur
        else:
            raise ValueError(f"Champ inconnu ou répété dans {spec!r} : {champ!r}")
    return panneau


def _sans_accent(texte: str) -> str:
    decompose = unicodedata.normalize("NFD", texte.lower())
    return " ".join("".join(c for c in decompose if not unicodedata.combining(c)).replace("-", " ").split())


def _rvb(couleur: str) -> tuple[int, int, int]:
    return tuple(int(couleur[i : i + 2], 16) for i in (1, 3, 5))


def couleur_fond(nom: str) -> tuple[str, str]:
    """Couleur du fond et du texte pour un nom de `FONDS` ou une valeur « #rrggbb »."""
    if _sans_accent(nom) in FONDS:
        return FONDS[_sans_accent(nom)]
    for famille, teintes in COULEURS_DIRECTION.items():
        proche = nom.lower() == famille or (
            re.fullmatch(r"#[0-9a-fA-F]{6}", nom) and any(math.dist(_rvb(nom), _rvb(t)) < ECART_COULEUR for t in teintes)
        )
        if proche:
            raise ValueError(f"Fond {nom!r} refusé : le {famille} est réservé à la signalisation de direction.")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", nom):
        raise ValueError(f"Fond inconnu : {nom!r} (attendu : {', '.join(FONDS)} ou #rrggbb).")
    fond = nom.lower()
    for hexa, texte in FONDS.values():
        if hexa == fond:
            return hexa, texte
    r, v, b = _rvb(fond)
    return fond, NOIR if 0.299 * r + 0.587 * v + 0.114 * b > 150 else BLANC


def _fichier_ideogramme(code: str) -> str:
    for chemin in (DOSSIER_SIGNAUX / "ideogrammes").glob("ID*.svg"):
        if chemin.stem.lower() == code.lower():
            return f"ideogrammes/{chemin.name}"
    raise ValueError(f"Idéogramme inconnu : {code!r} (voir signaux/ideogrammes/).")


def _ligne(police: str, texte: str, hb_u: float, couleur: str) -> tuple[float, Callable[[float, float], str]]:
    """Largeur d'une ligne et fonction de dessin depuis son bord gauche et sa ligne de base."""
    d, (xmin, _, xmax, _), _ = vectoriser_ligne(police, texte, hb_u)

    def dessiner(x: float, base: float) -> str:
        return f'  <path fill="{couleur}" stroke="none" transform="translate({x - xmin:.1f},{base:.1f})" d="{d}" />'

    return xmax - xmin, dessiner


def _etoile(x: float, base: float, hb_u: float, couleur: str) -> str:
    """Étoile pleine à cinq branches dont le bord gauche est en `x`."""
    rayon = ETOILE_H * hb_u / (1.0 + math.cos(math.pi / 5.0))
    cx = x + rayon * math.sin(2.0 * math.pi / 5.0)
    cy = base - ETOILE_BAS * hb_u - rayon * math.cos(math.pi / 5.0)
    points = []
    for i in range(10):
        r = rayon if i % 2 == 0 else 0.382 * rayon
        angle = i * math.pi / 5.0
        points.append(f"{cx + r * math.sin(angle):.1f},{cy - r * math.cos(angle):.1f}")
    return f'  <path fill="{couleur}" stroke="none" d="M {" L ".join(points)} Z" />'


def _mesurer(type_iisr: str, panneau: PanneauLocal, fond: str | None, hb_u: float) -> dict:
    """Contrôle un panneau et mesure son contenu (idéogrammes, mention, étoiles, temps)."""
    regles = TYPES_LOCAUX[type_iisr]
    if panneau.direction not in regles["directions"]:
        raise ValueError(f"{type_iisr} : direction {panneau.direction!r} (attendu : {', '.join(regles['directions'])}).")
    codes = list(panneau.ideogrammes)
    if len(codes) > 2:
        raise ValueError(f"{type_iisr} : deux idéogrammes au plus par panneau ({', '.join(codes)}).")
    if regles["pieton"]:
        if panneau.etoiles:
            raise ValueError(f"{type_iisr} : pas d'étoiles sur un panneau piéton.")
        if any(c.lower().startswith("id34") for c in codes):
            raise ValueError(f"{type_iisr} : l'idéogramme ID34 est ajouté d'office (option « non-accessible » : ID34b).")
        codes.insert(0, "ID34a" if panneau.accessible else "ID34b")
    else:
        if panneau.temps:
            raise ValueError(f"{type_iisr} : ni temps ni distance sur un panneau Dc.")
        if not panneau.accessible:
            raise ValueError(f"{type_iisr} : l'option « non-accessible » est réservée aux panneaux piétons.")
    if not 0 <= panneau.etoiles <= 5:
        raise ValueError(f"{type_iisr} : 1 à 5 étoiles.")

    defaut = "bleu fonce" if regles["pieton"] else "violet"
    hex_fond, couleur = couleur_fond(panneau.fond or fond or defaut)
    police = "L5" if regles["pieton"] else ("L4-fonce" if couleur == BLANC else "L4-clair")

    # Éléments de gauche à droite : (blanc avant, largeur, dessin depuis le bord gauche).
    elements: list[tuple[float, float, Callable]] = []
    cote = IDEOGRAMME * hb_u
    for rang, code in enumerate(codes):
        fichier = _fichier_ideogramme(code)

        def poser(x: float, y: float, h: float, base: float, fichier: str = fichier) -> list[str]:
            return dessiner_fichier(fichier, x, y + (h - cote) / 2.0, cote)

        elements.append((ECART_IDEOGRAMMES * hb_u if rang else 0.0, cote, poser))
    largeur, ecrire = _ligne(police, panneau.mention, hb_u, couleur)
    elements.append((ECART_TEXTE * hb_u if codes else 0.0, largeur, lambda x, y, h, base, f=ecrire: [f(x, base)]))
    for rang in range(panneau.etoiles):
        blanc = (ETOILE_ECART if rang == 0 else ETOILE_PAS - ETOILE_H * 1.05146) * hb_u
        elements.append((blanc, ETOILE_H * 1.05146 * hb_u, lambda x, y, h, base: [_etoile(x, base, hb_u, couleur)]))

    temps = _ligne(police, panneau.temps, hb_u, couleur) if panneau.temps else None
    contenu = sum(blanc + w for blanc, w, _ in elements)
    utile = 2.0 * MARGE * hb_u + contenu + (ECART_TEMPS * hb_u + temps[0] if temps else 0.0)
    return {
        "panneau": panneau,
        "fond": hex_fond,
        "couleur": couleur,
        "police": police,
        "elements": elements,
        "contenu": contenu,
        "temps": temps,
        "utile": utile,
    }


def contour_pointe(
    y: float, w: float, h: float, gauche: bool, profondeur: float = PROFONDEUR_POINTE, rayon: float = RAYON
) -> str:
    """Fond d'un Dc29, Dp29 ou D29 : coins arrondis côté talon, pointe au sommet adouci de l'autre.

    `profondeur` de la pointe et `rayon` des coins en multiples de `h`.
    """
    r = rayon * h
    base = w - profondeur * h  # début des obliques, sur les bords
    tangente = w - 0.053 * h  # raccord des obliques et de l'arrondi du sommet

    def mx(x: float) -> str:
        return f"{w - x if gauche else x:.1f}"

    sens = 0 if gauche else 1
    return (
        f"M {mx(r)},{y:.1f} L {mx(base)},{y:.1f} L {mx(tangente)},{y + 0.425 * h:.1f} "
        f"Q {mx(w + 0.003 * h)},{y + 0.5 * h:.1f} {mx(tangente)},{y + 0.575 * h:.1f} "
        f"L {mx(base)},{y + h:.1f} L {mx(r)},{y + h:.1f} A {r:.1f},{r:.1f} 0 0 {sens} {mx(0.0)},{y + h - r:.1f} "
        f"L {mx(0.0)},{y + r:.1f} A {r:.1f},{r:.1f} 0 0 {sens} {mx(r)},{y:.1f} Z"
    )


def generer_local(
    type_iisr: str,
    panneaux: list[PanneauLocal],
    hb_mm: float | None = None,
    fond: str | None = None,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un ensemble Dc29, Dc43, Dp29 ou Dp43 ; `fond` : couleur des panneaux qui n'en donnent pas."""
    regles = TYPES_LOCAUX[type_iisr]
    hb_mm = regles["hb"] if hb_mm is None else hb_mm
    if hb_mm not in regles["hbs"]:
        raise ValueError(f"{type_iisr} : Hb = {hb_mm:g} mm non admis ({', '.join(f'{v:g}' for v in regles['hbs'])}).")
    if not 1 <= len(panneaux) <= 6:
        raise ValueError(f"{type_iisr} : 1 à 6 panneaux par ensemble ({len(panneaux)} donnés).")
    for direction in regles["directions"]:
        if sum(p.direction == direction for p in panneaux) > 4:
            raise ValueError(f"{type_iisr} : quatre panneaux au plus vers la même direction ({direction}).")

    hb_u = hb_mm * UNITES_PAR_MM_REEL
    infos = [_mesurer(type_iisr, p, fond, hb_u) for p in panneaux]

    table = LONGUEURS_DP if regles["pieton"] else LONGUEURS_DC
    haut_mm = next(h for h in table if h >= 1.85 * hb_mm - 0.01)
    h = haut_mm * UNITES_PAR_MM_REEL
    a_pointe = type_iisr.endswith("29")
    cote_signe = PROFONDEUR_POINTE * h if a_pointe else (ECART_FLECHE - MARGE + COLONNE_FLECHE + MARGE) * hb_u
    besoin = max(i["utile"] for i in infos) + cote_signe
    if ajuste:
        w = besoin
    else:
        longueur = next((v for v in table[haut_mm] if v * UNITES_PAR_MM_REEL >= besoin - 0.01), None)
        if longueur is None:
            long_mention = max(infos, key=lambda i: i["utile"])["panneau"].mention
            raise ValueError(
                f"{type_iisr} : « {long_mention} » demande {besoin / UNITES_PAR_MM_REEL:.0f} mm, mais un panneau de "
                f"{haut_mm} mm de haut a {table[haut_mm][-1]} mm de long au plus (raccourcir la mention ou réduire Hb)."
            )
        w = longueur * UNITES_PAR_MM_REEL

    balises: list[str] = []
    polices: set[str] = set()
    y = 0.0
    marge = MARGE * hb_u
    for rang, info in enumerate(infos):
        if rang:
            y += ECART_PANNEAUX * h
        direction = info["panneau"].direction
        couleur = info["couleur"]
        polices.add(info["police"])
        base = y + (h + hb_u) / 2.0
        cadre = chemin_rect_arrondi(0.0, y, w, h, RAYON * h)
        filet = f'stroke="{CONTOUR}" stroke-width="{FILET}"'
        # `vers_gauche` : flèche ou pointe à gauche, contenu aligné à droite.
        vers_gauche = direction in ("gauche", "haut-gauche")
        if a_pointe:
            balises.append(f'  <path fill="{couleur}" {filet} d="{cadre}" />')
            balises.append(f'  <path fill="{info["fond"]}" {filet} d="{contour_pointe(y, w, h, vers_gauche)}" />')
            reserve = PROFONDEUR_POINTE * h + marge  # du bord à signe jusqu'au contenu
        else:
            balises.append(f'  <path fill="{info["fond"]}" {filet} d="{cadre}" />')
            hc_fleche = HC_FLECHE * hb_u
            _, fw, fh = chemin_fleche_d43(0.0, 0.0, hc_fleche, direction, couleur)
            colonne = marge if vers_gauche else w - marge - COLONNE_FLECHE * hb_u
            x_fleche = colonne + (COLONNE_FLECHE * hb_u - fw) / 2.0
            balises.append(chemin_fleche_d43(x_fleche, y + (h - fh) / 2.0, hc_fleche, direction, couleur)[0])
            reserve = marge + (COLONNE_FLECHE + ECART_FLECHE) * hb_u

        x = w - marge - info["contenu"] if vers_gauche else marge
        for blanc, largeur, poser in info["elements"]:
            x += blanc
            balises.extend(poser(x, y, h, base))
            x += largeur
        if info["temps"]:
            largeur, ecrire = info["temps"]
            balises.append(ecrire(reserve if vers_gauche else w - reserve - largeur, base))
        y += h

    larg_mm = w / UNITES_PAR_MM_REEL
    haut_total = y / UNITES_PAR_MM_REEL
    svg = assembler_svg(larg_mm, haut_total, balises)
    return svg, {
        "type_iisr": f"Ensemble {type_iisr}" if len(panneaux) > 1 else type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_total, 1)],
        "polices": sorted(polices),
        "hb_mm": hb_mm,
        "hc_mm": [hb_mm],
        "dimensions_panneaux_mm": dimensions_panneaux([(w, h)] * len(panneaux)),
    }
