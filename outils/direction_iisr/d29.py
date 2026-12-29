# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Panneaux de position D29a (avec distance) et D29b (sans distance) : hameaux, fermes et lieux-dits.

Arrêté du 24/11/1967, art. 5-3 ; IISR-5, art. 83-1 et annexe 8 ; IISR-1, art. 5-3 § 2 (dimensions).

Rectangle blanc sans listel, dont la pointe de flèche est dessinée par deux coins noirs. Il n'y a pas de
modèle Cerema : les proportions sont relevées sur l'annexe 8 de l'IISR.
"""

from __future__ import annotations

from dataclasses import dataclass

from .constantes import BLANC, CONTOUR, NOIR, UNITES_PAR_MM_REEL
from .dc import ECART_PANNEAUX, FILET, contour_pointe
from .dimensions import dimensions_panneaux
from .dv import dessiner_distance_dv, largeurs_distances, mesurer_distance
from .mentions import parser_mention
from .texte import vectoriser_ligne
from .trace import assembler_svg, chemin_rect_arrondi

# Longueurs admises par hauteur, en mm (tableau des D29, IISR 1re partie, art. 5-3 § 2).
LONGUEURS_D29: dict[int, tuple[int, ...]] = {
    120: (400, 600, 800, 1000, 1200),
    250: (800, 1000, 1200),
}
HB_D29 = (62.5, 100.0, 125.0)

# En multiples de la hauteur H du panneau.
# Coins : ceux des Dc29, plus ronds que sur l'annexe 8 (0,03), pour l'homogénéité des panneaux (choix de l'auteur).
PROFONDEUR_POINTE, RAYON = 0.6, 0.08
# En multiples de Hc.
MARGE = 0.5  # du talon au texte
ECART_POINTE = 0.3  # entre le texte et les coins noirs
ECART_DISTANCE = 1.0  # blanc minimal entre mention et distance
INTERLIGNE = 0.5  # blanc entre deux mentions
MARGE_VERTICALE = 0.3  # blanc minimal au-dessus et au-dessous du texte


@dataclass
class PanneauD29:
    """Un panneau : une direction et une ou deux mentions « texte|distance »."""

    mentions: list[str]
    direction: str = "droite"


def lire_panneau_d29(spec: str) -> PanneauD29:
    """Analyse « direction:mention|distance » ; une seconde mention suit un « \\n »."""
    direction, sep, reste = spec.partition(":")
    if not sep:
        raise ValueError(f"Format panneau invalide (attendu direction:mention|distance) : {spec!r}")
    mentions = [m.strip() for m in reste.replace("\\n", "\n").splitlines() if m.strip()]
    return PanneauD29(mentions, direction.strip().lower())


def _mesurer(type_iisr: str, panneau: PanneauD29, hc_u: float, capitales: bool, polices: set[str]) -> list[dict]:
    """Contrôle et mesure les mentions d'un panneau."""
    if panneau.direction not in ("droite", "gauche"):
        raise ValueError(f"{type_iisr} : une direction par panneau, droite ou gauche ({panneau.direction!r}).")
    if not 1 <= len(panneau.mentions) <= 2:
        raise ValueError(f"{type_iisr} : une ou deux mentions par panneau ({len(panneau.mentions)} données).")
    lignes = []
    for brut in panneau.mentions:
        texte, separateur, distance = (c.strip() for c in brut.partition("|"))
        spec = parser_mention(texte)
        distance = distance or spec.distance or ""
        if spec.avant or spec.apres or spec.secondaire or not spec.texte:
            raise ValueError(f"{type_iisr} : texte seul, sans encart, symbole ni mention secondaire ({brut!r}).")
        if type_iisr == "D29a" and not distance:
            raise ValueError(f"D29a : distance manquante pour {spec.texte!r} (« mention|2,5 »).")
        if type_iisr == "D29b" and (separateur or distance):
            raise ValueError(f"D29b : ce panneau ne comporte pas de distance ({brut!r}) ; utiliser d29a.")
        # Italique L4-clair comme l'annexe 8 ; capitales L1 sur demande pour les mentions sans « ~ ».
        police = "L1" if capitales and not spec.italique else "L4-clair"
        polices.add(police)
        d, (xmin, _, xmax, _), _ = vectoriser_ligne(police, spec.texte, hc_u, reduire_petits_mots=True)
        parties = mesurer_distance(type_iisr, distance, police, hc_u) if distance else None
        lignes.append({"texte": spec.texte, "d": d, "xmin": xmin, "w": xmax - xmin, "distance": parties})
    return lignes


def generer_d29(
    type_iisr: str,
    panneaux: list[PanneauD29],
    hb_mm: float = 62.5,
    capitales: bool = False,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau D29a ou D29b, ou un ensemble de 2 à 4 panneaux de mêmes dimensions."""
    if hb_mm not in HB_D29:
        raise ValueError(f"{type_iisr} : Hb = {hb_mm:g} mm non admis ({', '.join(f'{v:g}' for v in HB_D29)}).")
    if not 1 <= len(panneaux) <= 4:
        raise ValueError(f"{type_iisr} : 1 à 4 panneaux par ensemble ({len(panneaux)} donnés).")
    hc_u = hb_mm * UNITES_PAR_MM_REEL  # fond clair : Hc = Hb
    polices: set[str] = set()
    infos = [_mesurer(type_iisr, p, hc_u, capitales, polices) for p in panneaux]

    nb_lignes = max(len(lignes) for lignes in infos)
    haut_mm = 120 if nb_lignes == 1 and hb_mm == HB_D29[0] else 250
    h = haut_mm * UNITES_PAR_MM_REEL
    h_texte = (nb_lignes + INTERLIGNE * (nb_lignes - 1)) * hc_u
    if h_texte + 2.0 * MARGE_VERTICALE * hc_u > h:
        raise ValueError(
            f"{type_iisr} : {nb_lignes} mentions avec Hb = {hb_mm:g} mm ne tiennent pas dans {haut_mm} mm de haut "
            "(réduire Hb ou mettre une mention par panneau)."
        )

    # Colonne des distances commune à l'ensemble.
    w_entier, w_distance = largeurs_distances([l["distance"] for i in infos for l in i if l["distance"]], hc_u)
    colonne = ECART_DISTANCE * hc_u + w_distance if w_distance else 0.0
    reserve = PROFONDEUR_POINTE * h + ECART_POINTE * hc_u  # du bord à pointe jusqu'au contenu
    plus_longue = max((l for i in infos for l in i), key=lambda l: l["w"])
    besoin = MARGE * hc_u + plus_longue["w"] + colonne + reserve
    if ajuste:
        w = besoin
    else:
        longueur = next((v for v in LONGUEURS_D29[haut_mm] if v * UNITES_PAR_MM_REEL >= besoin - 0.01), None)
        if longueur is None:
            raise ValueError(
                f"{type_iisr} : « {plus_longue['texte']} » demande {besoin / UNITES_PAR_MM_REEL:.0f} mm, mais un panneau "
                f"de {haut_mm} mm de haut a {LONGUEURS_D29[haut_mm][-1]} mm de long au plus (raccourcir la mention)."
            )
        w = longueur * UNITES_PAR_MM_REEL

    balises: list[str] = []
    y = 0.0
    filet = f'stroke="{CONTOUR}" stroke-width="{FILET}"'
    for rang, (panneau, lignes) in enumerate(zip(panneaux, infos)):
        if rang:
            y += ECART_PANNEAUX * h
        gauche = panneau.direction == "gauche"
        cadre = chemin_rect_arrondi(0.0, y, w, h, RAYON * h)
        fond = contour_pointe(y, w, h, gauche, PROFONDEUR_POINTE, RAYON)
        balises.append(f'  <path fill="{NOIR}" {filet} d="{cadre}" />')
        balises.append(f'  <path fill="{BLANC}" {filet} d="{fond}" />')
        haut = y + (h - (len(lignes) + INTERLIGNE * (len(lignes) - 1)) * hc_u) / 2.0
        for n, ligne in enumerate(lignes):
            base = haut + (1.0 + (1.0 + INTERLIGNE) * n) * hc_u
            # À gauche : composition en miroir, textes non retournés (mention contre le talon).
            x = w - MARGE * hc_u - ligne["w"] if gauche else MARGE * hc_u
            balises.append(
                f'  <path fill="{NOIR}" stroke="none" transform="translate({x - ligne["xmin"]:.1f},{base:.1f})" d="{ligne["d"]}" />'
            )
            if ligne["distance"]:
                x_colonne = reserve if gauche else w - reserve - w_distance
                balises.extend(dessiner_distance_dv(ligne["distance"], x_colonne + w_entier, base, hc_u, NOIR))
        y += h

    larg_mm = w / UNITES_PAR_MM_REEL
    haut_total = y / UNITES_PAR_MM_REEL
    meta = {
        "type_iisr": f"Ensemble {type_iisr}" if len(panneaux) > 1 else type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_total, 1)],
        "polices": sorted(polices),
        "hb_mm": hb_mm,
        "hc_mm": [hb_mm],
        "dimensions_panneaux_mm": dimensions_panneaux([(w, h)] * len(panneaux)),
    }
    return assembler_svg(larg_mm, haut_total, balises), meta
