# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Panneaux d'avertissement D51c, D51cr, D51d, D51dr, D52a, D52b, D52c, Da51b, Da51br, Da52a et Da52b.

Arrêté du 24/11/1967, art. 5-3 § F et G ; IISR-5, art. 83-6 et 83-7, annexes 13 et 14 (p. 100 et 101).

De haut en bas : dénomination facultative (D51c et Da51b), registre du schéma, « dernière sortie avant
péage » facultatif (D51c et Da51b), registre de distance. Il n'y a pas de cartouche posé.

Le schéma est composé d'un tronc à gauche, de branches (D) ou d'une voie séparée (Da), et de blocs à
droite (symbole de sortie, aire, direction). Les cotes du schéma sont en multiples du Hc du panneau,
mesurées depuis le coin haut-gauche de l'intérieur du registre. La sortie à gauche (`cote="gauche"`)
est le miroir du schéma, textes non retournés, avec le symbole SE2c ; elle n'a pas de modèle officiel.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from .cartouches import construire_cartouche_elements, detecter_type_cartouche, ordonner_cartouches
from .constantes import BLANC, BLEU, ORDRE_COULEURS, STYLES_FOND, UNITES_PAR_MM_REEL
from .d31 import controler_cartouches, registre_italique
from .d32 import registre_aire
from .d41 import dessiner_registre_distance, mesurer_registre_distance
from .d42 import BlocD42, dessiner_pile_blocs_d42, mesurer_pile_blocs_d42
from .d60 import RegistreD60, controler_registres, dessiner_cadre, dessiner_registre, mesurer_registre
from .dimensions import dimensions_panneaux, hc_pour_fond, normaliser_panneaux
from .mentions import dessiner_ligne_mention, mesurer_mention, parser_mention
from .sortie import dessiner_sortie, mesurer_sortie
from .symboles import dessiner_fichier
from .texte import vectoriser_ligne
from .trace import assembler_svg, chemin_rect_arrondi

REFERENCE = "arrêté du 24/11/1967, art. 5-3 § F et G ; IISR-5, art. 83-6 et 83-7, annexes 13 et 14"
TEXTE_PEAGE = "dernière sortie\navant péage"

# `da` : voie de sortie séparée ; `aire` : encart d'aire ; `extra` : dénomination et avant péage admis.
TYPES_D51: dict[str, dict] = {
    "D51c": {"da": False, "sorties": 1, "aire": False, "extra": True, "hb": 250.0},
    "D51cr": {"da": False, "sorties": 1, "aire": True, "extra": False, "hb": 250.0},
    "D51d": {"da": False, "sorties": 2, "aire": False, "extra": False, "hb": 250.0},
    "D51dr": {"da": False, "sorties": 2, "aire": True, "extra": False, "hb": 250.0},
    "Da51b": {"da": True, "sorties": 1, "aire": False, "extra": True, "hb": 250.0},
    "Da51br": {"da": True, "sorties": 1, "aire": True, "extra": False, "hb": 250.0},
}
# `fond` : fond des deux registres ; `encarts` : mentions dans un encart ; `numero` : sortie en bas (D52c).
TYPES_D52: dict[str, dict] = {
    "D52a": {"da": False, "fond": "bleu", "encarts": False, "numero": False, "cartouches": ("E42",), "hb": 250.0},
    "D52b": {"da": False, "fond": "blanc", "encarts": True, "numero": False,
             "cartouches": ("E42", "E43", "E44"), "hb": 250.0},
    "D52c": {"da": False, "fond": "bleu", "encarts": False, "numero": True, "cartouches": ("E42",), "hb": 250.0},
    "Da52a": {"da": True, "fond": "bleu", "encarts": False, "numero": False, "cartouches": ("E42",), "hb": 250.0},
    "Da52b": {"da": True, "fond": "blanc", "encarts": True, "numero": False,
              "cartouches": ("E42", "E43"), "hb": 250.0},
}  # fmt: skip
# Signal dynamique incorporé (IISR-9, art. 180) : fichiers de `signaux/`, diamètre minimal en mm (IISR-1,
# art. 5-3 : grande gamme sur autoroute, gamme normale ailleurs) et part du disque dans le caisson noir (figure).
SIGNAUX_INCORPORES = {
    "B0": "prescription/interdiction/B0.svg",
    "B1": "prescription/interdiction/B1.svg",
    **{code: f"../signaux-generes/dynamiques/{code}.svg" for code in ("XB8", "XB12", "XB13")},
}
DIAMETRES_SIGNAL_MM = {"bleu": 1050.0, "blanc": 850.0}
PART_DISQUE = 0.92
TYPES_D50: dict[str, dict] = {**TYPES_D51, **TYPES_D52}

# Tracés du schéma, en multiples de Hc.
TRONC_GAUCHE, TRONC_DROITE = 1.0, 2.0
HAUTEUR_POINTE = 0.5
# Branche D : x depuis le bord droit du tronc, y depuis le coin le plus à droite (T).
BRANCHE_D = [(0.0, 0.50), (1.02, -0.12), (1.50, 0.0), (1.38, 0.41), (0.0, 1.31)]
# Voie séparée Da : x depuis le bord droit de la bande, y depuis T.
ECART_VOIE, LARGEUR_VOIE = 0.2, 0.7
VOIE_DA = [(-0.70, 0.60), (0.55, -0.13), (1.03, 0.0), (0.90, 0.48), (0.0, 1.00)]
SOUS_T_D, SOUS_T_DA = 2.31, 2.0  # hauteur minimale sous le T de la dernière branche


@dataclass
class DirectionD52:
    routes: list[str]
    registres: list[RegistreD60]


@dataclass
class Bloc:
    """Contenu mesuré, en unités SVG ; `t` : ordonnée du coin de sa branche depuis le haut du bloc."""

    w: float
    h: float
    dessiner: Callable[[float, float], list[str]]  # coin haut-gauche (x, y)
    t: float = 0.0
    y: float = 0.0


def _bloc_sortie(sortie: dict, hc_u: float, gauche: bool, aire: Bloc | None) -> Bloc:
    """Symbole de sortie, avec éventuellement l'encart d'aire 0,5 Hc au-dessous."""
    if aire is None:
        return Bloc(sortie["w"], sortie["h"], lambda x, y: dessiner_sortie(sortie, x, y, gauche), 1.49 * hc_u)
    w = max(sortie["w"], aire.w)
    decalage = sortie["h"] + 0.5 * hc_u

    def dessiner(x: float, y: float) -> list[str]:
        # En miroir, les deux éléments sont alignés à droite.
        dx_s, dx_a = (w - sortie["w"], w - aire.w) if gauche else (0.0, 0.0)
        return dessiner_sortie(sortie, x + dx_s, y, gauche) + aire.dessiner(x + dx_a, y + decalage)

    return Bloc(w, decalage + aire.h, dessiner, sortie["h"] + 0.25 * hc_u)


def _bloc_aire(type_iisr: str, texte: str, hb_mm: float, polices: set[str]) -> Bloc:
    """Encart bleu « aire de … », texte italique à la gamme supérieure, aligné à gauche."""
    reg = registre_aire(type_iisr, "bleu", texte, REFERENCE)
    hb_u = hb_mm * UNITES_PAR_MM_REEL
    hc_u = hc_pour_fond(hb_mm, "bleu") * UNITES_PAR_MM_REEL
    police = str(STYLES_FOND["bleu"]["police_italique"])
    lignes = [vectoriser_ligne(police, m.lstrip("~"), hc_u) for m in reg.mentions]
    polices.add(police)
    w = max(b[2] - b[0] for _, b, _ in lignes) + 1.0 * hb_u
    descente = lignes[-1][1][3]
    h = 0.45 * hb_u + len(lignes) * hc_u + 0.5 * hc_u * (len(lignes) - 1) + max(0.45 * hb_u, descente)

    def dessiner(x: float, y: float) -> list[str]:
        balises = [f'  <path fill="{BLEU}" stroke="none" d="{chemin_rect_arrondi(x, y, w, h, 0.0)}" />']
        base = y + 0.45 * hb_u + hc_u
        for d, (xmin, _, _, _), _ in lignes:
            balises.append(
                f'  <path fill="{BLANC}" stroke="none" '
                f'transform="translate({x + 0.5 * hb_u - xmin:.1f},{base:.1f})" d="{d}" />'
            )
            base += 1.5 * hc_u
        return balises

    return Bloc(w, h, dessiner)


def _bloc_sortie_sur_blanc(sortie: dict, hc_u: float, gauche: bool) -> Bloc:
    """Symbole de sortie, composé à Hc, sur un rectangle blanc débordant de 0,25 Hc (`D52C.svg`)."""
    marge = 0.25 * hc_u
    w, h = sortie["w"] + 2 * marge, sortie["h"] + 2 * marge

    def dessiner(x: float, y: float) -> list[str]:
        cadre = f'  <path fill="{BLANC}" stroke="none" d="{chemin_rect_arrondi(x, y, w, h, 0.0)}" />'
        return [cadre, *dessiner_sortie(sortie, x + marge, y + marge, gauche)]

    return Bloc(w, h, dessiner, h / 2.0)


def _rangee_encarts(routes: list[str], hb_mm: float, polices: set[str]) -> Bloc:
    """Rangée de cartouches à angles droits, composés à Hb ; E41 toujours à gauche."""
    gap = 0.5 * hb_mm * UNITES_PAR_MM_REEL
    encarts = []
    for numero, code in ordonner_cartouches(routes):
        _, w, h, _, police = construire_cartouche_elements(
            numero, hb_mm, type_force=code, mode="registre"
        )
        polices.add(police)
        encarts.append((numero, code, w, h))

    def dessiner(x: float, y: float) -> list[str]:
        balises: list[str] = []
        for numero, code, w, _ in encarts:
            b, *_ = construire_cartouche_elements(
                numero, hb_mm, x0=x, y0=y, type_force=code, mode="registre"
            )
            balises.extend(b)
            x += w + gap
        return balises

    return Bloc(sum(e[2] for e in encarts) + gap * (len(encarts) - 1), max(e[3] for e in encarts), dessiner)


def _mentions_sur_fond(registres: list[RegistreD60], fond: str, hb_mm: float, gauche: bool, polices: set[str]) -> Bloc:
    """Mentions posées directement sur le fond du registre."""
    hc_mm = hc_pour_fond(hb_mm, fond)
    inter = 0.42 * hc_mm * UNITES_PAR_MM_REEL
    lignes = []
    for reg in registres:
        for brut in reg.mentions:
            largeur, hauteur, _, data = mesurer_mention(parser_mention(brut), fond, hc_mm)
            polices.update(data["polices"])
            lignes.append((largeur, hauteur, data))
    w = max(l[0] for l in lignes)

    def dessiner(x: float, y: float) -> list[str]:
        balises: list[str] = []
        for largeur, hauteur, data in lignes:
            x_ligne = x + w - largeur if gauche else x
            balises.extend(dessiner_ligne_mention(data, fond, x_ligne, None, y + hauteur / 2.0))
            y += hauteur + inter
        return balises

    return Bloc(w, sum(l[1] for l in lignes) + inter * (len(lignes) - 1), dessiner)


def _mentions_en_encarts(registres: list[RegistreD60], hb_mm: float, gauche: bool, polices: set[str]) -> Bloc:
    """Mentions en encarts bleus ou verts, composés comme ceux des D42."""
    blocs = [BlocD42(r.fond, r.mentions) for r in sorted(registres, key=lambda r: ORDRE_COULEURS[r.fond])]
    infos, w, h, p = mesurer_pile_blocs_d42(blocs, hb_mm)
    polices.update(p)
    alignement = "droite" if gauche else "gauche"
    return Bloc(w, h, lambda x, y: dessiner_pile_blocs_d42(infos, hb_mm, x, y, w, alignement))


def _bloc_direction(
    type_iisr: str, direction: DirectionD52, hb_mm: float, hc_u: float, gauche: bool, polices: set[str]
) -> Bloc:
    """Cartouches puis mentions d'une direction ; le T de sa branche est au milieu du blanc entre les deux."""
    regles = TYPES_D52[type_iisr]
    fond = regles["fond"]
    cartouches = _rangee_encarts(direction.routes, hb_mm, polices)
    if regles["encarts"]:
        blanc = 0.18 * hc_u
        mentions = _mentions_en_encarts(direction.registres, hb_mm, gauche, polices)
    else:
        blanc = 0.28 * hc_u
        mentions = _mentions_sur_fond(direction.registres, fond, hb_mm, gauche, polices)
    w = max(cartouches.w, mentions.w)

    def dessiner(x: float, y: float) -> list[str]:
        dx_c, dx_m = (w - cartouches.w, w - mentions.w) if gauche else (0.0, 0.0)
        return cartouches.dessiner(x + dx_c, y) + mentions.dessiner(x + dx_m, y + cartouches.h + blanc)

    return Bloc(w, cartouches.h + blanc + mentions.h, dessiner, cartouches.h + blanc / 2.0)


def _avec_signal(bloc: Bloc, signal: str, fond: str, hc_u: float, gauche: bool) -> Bloc:
    """Direction suivie, 0,75 Hc plus bas, du signal dynamique dans son caisson noir (IISR-9, annexe 2)."""
    diametre = DIAMETRES_SIGNAL_MM[fond] * UNITES_PAR_MM_REEL
    cote = diametre / PART_DISQUE
    w, haut = max(bloc.w, cote), bloc.h + 0.75 * hc_u

    def dessiner(x: float, y: float) -> list[str]:
        dx_b, dx_s = (w - bloc.w, w - cote) if gauche else (0.0, 0.0)
        marge = (cote - diametre) / 2.0
        caisson = chemin_rect_arrondi(x + dx_s, y + haut, cote, cote, 0.0)
        return [
            *bloc.dessiner(x + dx_b, y),
            f'  <path fill="#000000" stroke="none" d="{caisson}" />',
            *dessiner_fichier(SIGNAUX_INCORPORES[signal], x + dx_s + marge, y + haut + marge, diametre),
        ]

    return Bloc(w, haut + cote, dessiner, bloc.t)


def _chemin_schema(
    point: Callable[[float, float], str], hc_u: float, haut: float, bas: float, ts: list[float], da: bool, fleche: bool
) -> str:
    """Tronc et branches (ou voies séparées) en un seul tracé ; `point` place (x en Hc, y en unités SVG)."""

    def polygone(points: list[tuple[float, float]]) -> str:
        return "M " + " L ".join(point(x, y) for x, y in points) + " Z"

    tronc = [(TRONC_GAUCHE, bas)]
    if fleche:
        base = haut + HAUTEUR_POINTE * hc_u
        tronc += [(TRONC_GAUCHE, base), ((TRONC_GAUCHE + TRONC_DROITE) / 2.0, haut), (TRONC_DROITE, base)]
    else:
        tronc += [(TRONC_GAUCHE, haut), (TRONC_DROITE, haut)]
    if not da:
        for t in ts:
            tronc += [(TRONC_DROITE + u, t + v * hc_u) for u, v in BRANCHE_D]
    tronc.append((TRONC_DROITE, bas))
    chemins = [polygone(tronc)]
    if da:
        gauche = TRONC_DROITE + ECART_VOIE
        droite = gauche + LARGEUR_VOIE
        for t in ts:
            voie = [(droite + u, t + v * hc_u) for u, v in VOIE_DA]
            chemins.append(polygone([(gauche, bas), *voie, (droite, bas)]))
    return " ".join(chemins)


def _abscisse_contenus(da: bool) -> float:
    """Bord gauche des blocs de droite : 0,5 Hc après la pointe la plus à droite."""
    base = TRONC_DROITE + ECART_VOIE + LARGEUR_VOIE if da else TRONC_DROITE
    return base + max(u for u, _ in (VOIE_DA if da else BRANCHE_D)) + 0.5


def _composer(
    type_iisr: str,
    fond: str,
    da: bool,
    hb_mm: float,
    blocs: list[Bloc],
    principale: Bloc | None,
    y_tronc: float,
    distance: str,
    denomination: str | None,
    avant_peage: bool,
    gauche: bool,
    ajuste: bool,
    polices: set[str],
) -> tuple[str, dict]:
    """Cœur commun : empile les registres et dessine le schéma.

    Les `y` et `t` des blocs sont déjà placés ; `y_tronc` est le haut du tronc (la pointe sur un D52).
    """
    hc_mm = hc_pour_fond(hb_mm, fond)
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    ep = 0.10 * hc_u  # listel et rayon communs à tous les registres
    r_ext = 0.20 * hc_u
    x_contenu = _abscisse_contenus(da) * hc_u

    w_schema = x_contenu + max(b.w for b in blocs) + 0.5 * hc_u
    if principale:
        w_schema = max(w_schema, principale.w + 1.0 * hc_u)
    w_schema += 2.0 * ep
    dernier = blocs[-1]
    sous_t = SOUS_T_DA if da else SOUS_T_D
    h_int = max(dernier.y + dernier.h + 0.5 * hc_u, dernier.y + dernier.t + sous_t * hc_u)

    schema = {"w_min": w_schema, "h_reg": 2.0 * ep + h_int, "ajout": 0.0, "hc_mm": hc_mm}
    registre_distance = mesurer_registre_distance(type_iisr, distance, fond, hc_mm, ep, polices)
    infos = [schema]
    if denomination is not None:
        reg = registre_italique(type_iisr, "blanc", denomination, REFERENCE)
        infos.insert(0, mesurer_registre(reg, hb_mm, ep, polices))
    if avant_peage:
        reg = registre_italique(type_iisr, "blanc", TEXTE_PEAGE, REFERENCE)
        infos.append(mesurer_registre(reg, hb_mm, ep, polices))
    infos.append(registre_distance)

    w_total = max(i["w_min"] for i in infos)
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
    for idx, info in enumerate(infos):
        if idx > 0:
            y_cur += 0.27 * hc_u
        if info is schema:
            balises.extend(dessiner_cadre(fond, y_cur, w_total, info["h_reg"], ep, r_ext))
            # Le supplément de largeur est partagé à droite et à gauche, celui de hauteur en haut et en bas.
            x0 = ep + (w_total - w_schema) / 2.0
            y0 = y_cur + ep + info["ajout"] / 2.0
            bas = y_cur + info["h_reg"] - ep

            def point(x: float, y: float) -> str:
                px = x0 + x * hc_u
                return f"{w_total - px if gauche else px:.1f},{y:.1f}"

            d = _chemin_schema(
                point, hc_u, y0 + y_tronc, bas, [y0 + b.y + b.t for b in blocs], da, principale is not None
            )
            balises.append(f'  <path fill="{STYLES_FOND[fond]["texte"]}" stroke="none" d="{d}" />')
            places = [(b, x0 + x_contenu) for b in blocs]
            if principale:
                places.insert(0, (principale, x0 + 0.5 * hc_u))
            for bloc, x in places:
                balises.extend(bloc.dessiner(w_total - x - bloc.w if gauche else x, y0 + bloc.y))
        elif info is registre_distance:
            balises.extend(dessiner_registre_distance(info, y_cur, w_total, ep, r_ext))
        else:
            balises.extend(dessiner_registre(info, y_cur, w_total, ep, r_ext, centre=True))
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


def _controler_communs(type_iisr: str, distance: str | None, cote: str) -> None:
    if cote not in ("droite", "gauche"):
        raise ValueError(f"{type_iisr} : côté inconnu {cote!r} (droite ou gauche).")
    if distance is None:
        raise ValueError(f"{type_iisr} : la distance est obligatoire ({REFERENCE}).")


def generer_d51(
    type_iisr: str,
    sorties: list[str],
    distance: str | None,
    hb_mm: float | None = None,
    aire: str | None = None,
    aire_sortie: int = 2,
    denomination: str | None = None,
    avant_peage: bool = False,
    cote: str = "droite",
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau D51c, D51cr, D51d, D51dr, Da51b ou Da51br.

    `sorties` : numéros de sortie de haut en bas. `aire_sortie` : rang (1 ou 2) de la sortie qui porte
    l'aire sur un D51dr.
    """
    regles = TYPES_D51[type_iisr]
    _controler_communs(type_iisr, distance, cote)
    if len(sorties) != regles["sorties"]:
        raise ValueError(f"{type_iisr} : il faut {regles['sorties']} numéro(s) de sortie ({REFERENCE}).")
    if regles["aire"] and aire is None:
        raise ValueError(f"{type_iisr} : le texte de l'aire est obligatoire ({REFERENCE}).")
    if not regles["aire"] and aire is not None:
        raise ValueError(f"{type_iisr} : ce panneau ne porte pas d'aire ({REFERENCE}).")
    if aire_sortie not in (1, 2):
        raise ValueError(f"{type_iisr} : la sortie qui porte l'aire est la 1 ou la 2, pas {aire_sortie!r}.")
    if (denomination is not None or avant_peage) and not regles["extra"]:
        raise ValueError(f"{type_iisr} : ni dénomination ni « avant péage » sur ce panneau ({REFERENCE}).")

    hb_mm = regles["hb"] if hb_mm is None else hb_mm
    hc_u = hc_pour_fond(hb_mm, "blanc") * UNITES_PAR_MM_REEL
    gauche = cote == "gauche"
    polices: set[str] = set()
    rang_aire = (aire_sortie if regles["sorties"] == 2 else 1) if regles["aire"] else 0
    blocs: list[Bloc] = []
    for rang, numero in enumerate(sorties, 1):
        symbole = mesurer_sortie(numero, hb_mm)
        polices.update(symbole["polices"])
        encart = _bloc_aire(type_iisr, aire, hb_mm, polices) if rang == rang_aire else None
        bloc = _bloc_sortie(symbole, hc_u, gauche, encart)
        bloc.y = blocs[-1].y + blocs[-1].h + 1.0 * hc_u if blocs else 0.7 * hc_u
        blocs.append(bloc)
    # Positions particulières relevées sur les modèles D51c et Da51b.
    if type_iisr == "D51c":
        blocs[0].y, blocs[0].t = 0.5 * hc_u, (2.19 - 0.5) * hc_u
    elif type_iisr == "Da51b":
        blocs[0].t = (2.0 - 0.7) * hc_u
    return _composer(
        type_iisr, "blanc", regles["da"], hb_mm, blocs, None, 0.5 * hc_u, distance,
        denomination, avant_peage, gauche, ajuste, polices,
    )  # fmt: skip


def _controler_direction(type_iisr: str, nom: str, direction: DirectionD52) -> None:
    regles = TYPES_D52[type_iisr]
    if not direction.routes:
        raise ValueError(f"{type_iisr} : au moins un cartouche pour la {nom} ({REFERENCE}).")
    controler_cartouches(type_iisr, direction.routes, ("E41", *regles["cartouches"]), "cartouche", REFERENCE)
    if all(detecter_type_cartouche(r) == "E41" for r in direction.routes):
        raise ValueError(f"{type_iisr} : E41 ne peut pas être utilisé seul (IISR-5, art. 99-4).")
    fonds = ("bleu", "vert") if regles["encarts"] else ("bleu",)
    controler_registres(type_iisr, direction.registres, fonds, distances=False)


def generer_d52(
    type_iisr: str,
    principale: DirectionD52,
    branche: DirectionD52,
    distance: str | None,
    sortie: str | None = None,
    hb_mm: float | None = None,
    cote: str = "droite",
    ajuste: bool = False,
    signal: str | None = None,
) -> tuple[str, dict]:
    """Génère un panneau D52a, D52b, D52c, Da52a ou Da52b ; `sortie` : numéro de sortie (D52c seulement).

    `signal` : signal dynamique de prescription incorporé sous la branche (IISR-9, art. 180).
    """
    regles = TYPES_D52[type_iisr]
    if signal is not None and signal not in SIGNAUX_INCORPORES:
        raise ValueError(
            f"{type_iisr} : signal incorporé inconnu {signal!r} ({', '.join(SIGNAUX_INCORPORES)} ; IISR-9, art. 180)."
        )
    _controler_communs(type_iisr, distance, cote)
    if regles["numero"] and sortie is None:
        raise ValueError(f"{type_iisr} : le numéro de sortie est obligatoire ({REFERENCE}).")
    if not regles["numero"] and sortie is not None:
        raise ValueError(f"{type_iisr} : ce panneau ne porte pas de numéro de sortie ({REFERENCE}).")
    _controler_direction(type_iisr, "direction principale", principale)
    _controler_direction(type_iisr, "branche", branche)

    hb_mm = regles["hb"] if hb_mm is None else hb_mm
    fond = regles["fond"]
    hc_u = hc_pour_fond(hb_mm, fond) * UNITES_PAR_MM_REEL
    gauche = cote == "gauche"
    polices: set[str] = set()
    haut = _bloc_direction(type_iisr, principale, hb_mm, hc_u, gauche, polices)
    haut.y = 0.5 * hc_u
    y_pointe = haut.y + haut.h + 0.5 * hc_u
    premier = _bloc_direction(type_iisr, branche, hb_mm, hc_u, gauche, polices)
    if signal is not None:
        premier = _avec_signal(premier, signal, fond, hc_u, gauche)
    premier.y = y_pointe + 0.33 * hc_u
    if not regles["da"]:  # la branche s'attache au tronc sous la base de sa pointe
        premier.y = max(premier.y, y_pointe - premier.t)
    blocs = [premier]
    if sortie is not None:
        symbole = mesurer_sortie(sortie, hc_pour_fond(hb_mm, fond))
        polices.update(symbole["polices"])
        bloc = _bloc_sortie_sur_blanc(symbole, hc_u, gauche)
        bloc.y = premier.y + premier.h + 0.6 * hc_u
        blocs.append(bloc)
    return _composer(
        type_iisr, fond, regles["da"], hb_mm, blocs, haut, y_pointe, distance, None, False, gauche, ajuste, polices,
    )  # fmt: skip
