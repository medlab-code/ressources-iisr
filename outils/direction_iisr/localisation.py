# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Panneaux de localisation E31, E32, E33, E34, E36 et E38."""

from __future__ import annotations

from pathlib import Path
import re
import xml.etree.ElementTree as ET

from fontTools.pens.boundsPen import BoundsPen
from fontTools.svgLib.path import parse_path

from .cartouches import dessiner_rangee_cartouches, detecter_type_cartouche
from .constantes import BLANC, BLEU, CONTOUR, DOSSIER_SIGNAUX, JAUNE, MARRON, NOIR, STYLES_FOND, UNITES_PAR_MM_REEL
from .dimensions import dimensions_panneaux, gamme_inferieure, hc_pour_fond, normaliser_panneaux
from .mentions import dessiner_ligne_mention, mesurer_mention, parser_mention
from .symboles import SYMBOLES_E31, dessiner_symbole, fichier_ideogramme, lire_symbole
from .texte import vectoriser_ligne
from .trace import assembler_svg, barre_de_sortie, chemin_rect_arrondi

# Vagues du panneau E32 : trois tracés de `E32.svg` et leur boîte.
VAGUES_E32 = ("localisation/e/E32.svg", ("path15", "path16", "path17"), (2701.0, 11262.0, 2386.0, 1530.0))


def _charger_vagues_e32() -> list[str]:
    """Tracés des vagues du panneau E32, extrait du modèle du Cerema."""
    fichier, identifiants, _ = VAGUES_E32
    racine = ET.parse(DOSSIER_SIGNAUX / fichier).getroot()
    traces = {e.attrib.get("id"): e.attrib.get("d", "") for e in racine.iter()}
    return [traces[i] for i in identifiants]


# Coins des E31 et E32, en multiples de Hc : ceux des EB10, plus ronds que sur les SVG du Cerema (0,16), pour
# l'homogénéité des panneaux (choix de l'auteur).
RAYON_E30 = 0.40


def generer_e30(
    type_iisr: str,
    lignes: list[str],
    hb_mm: float = 100.0,
    symbole: str | None = None,
    alignement: str | None = None,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau de localisation E31 (lieu) ou E32 (cours d'eau), blanc sur fond noir."""
    if not lignes:
        raise ValueError(f"Un panneau {type_iisr} porte au moins une ligne de texte.")
    if symbole is not None:
        symbole = symbole.upper()
        if type_iisr != "E31" or symbole not in SYMBOLES_E31:
            raise ValueError(f"Symbole {symbole} non admis sur un {type_iisr} (E31 : {', '.join(SYMBOLES_E31)}).")

    # Exception de l'art. 99-1 de l'IISR-5 : Hc = Hb malgré le fond foncé.
    hc_u = hb_mm * UNITES_PAR_MM_REEL
    marge = 0.38 * hc_u
    mesures = []
    polices: set[str] = set()
    for brut in lignes:
        spec = parser_mention(brut)
        if spec.distance or spec.avant or spec.apres:
            raise ValueError(f"{type_iisr} : ni distance, ni encart, ni symbole dans le texte ({brut!r}).")
        spec.italique = True
        largeur, hauteur, _, data = mesurer_mention(spec, "noir", hb_mm)
        polices.update(data["polices"])
        mesures.append((largeur, hauteur, data))
    h_bloc = sum(m[1] for m in mesures) + 0.50 * hc_u * (len(mesures) - 1)
    w_texte = max(m[0] for m in mesures)
    h = h_bloc + 2.0 * marge

    def debut_texte(haut: float) -> float:
        """Abscisse du bloc de texte, après les vagues ou le symbole, pour un panneau de hauteur `haut`."""
        if type_iisr == "E32":
            _, _, l0, h0 = VAGUES_E32[2]
            return 0.19 * hc_u + l0 * (1.22 * hc_u / h0) + 0.59 * hc_u
        if symbole:
            return 0.20 * hc_u + (haut - 0.40 * hc_u) + 0.38 * hc_u
        return marge

    w = debut_texte(h) + w_texte + marge
    h_nat = h
    if not ajuste:
        longueur, hauteurs = normaliser_panneaux(
            [h / UNITES_PAR_MM_REEL],
            lambda hs: (debut_texte(hs[0] * UNITES_PAR_MM_REEL) + w_texte + marge) / UNITES_PAR_MM_REEL,
        )
        w, h = longueur * UNITES_PAR_MM_REEL, hauteurs[0] * UNITES_PAR_MM_REEL

    balises: list[str] = []
    x_texte = debut_texte(h)
    # Espace ajouté : le contenu reste centré (à droite du symbole quand il y en a un).
    dx = 0.0 if ajuste else (w - (x_texte + w_texte + marge)) / 2.0
    dy = (h - h_nat) / 2.0
    if type_iisr == "E32":
        x0, y0, _, h0 = VAGUES_E32[2]
        ech = 1.22 * hc_u / h0
        transformation = f"translate({0.19 * hc_u + dx:.1f},{(h - 1.22 * hc_u) / 2.0:.1f}) scale({ech:.6f}) translate({-x0:g},{-y0:g})"
        for d in _charger_vagues_e32():
            balises.append(f'  <path fill="{BLANC}" stroke="none" transform="{transformation}" d="{d}" />')
    elif symbole:
        balises.extend(dessiner_symbole(symbole, 0.20 * hc_u, 0.20 * hc_u, h - 0.40 * hc_u))
    x_texte += dx

    # Texte centré, ou aligné à gauche à côté d'un symbole.
    alignement = alignement or ("gauche" if symbole or type_iisr == "E32" else "centre")
    y = marge + dy
    for largeur, hauteur, data in mesures:
        x = x_texte + ((w_texte - largeur) / 2.0 if alignement == "centre" else 0.0)
        balises.extend(dessiner_ligne_mention(data, "noir", x, None, y + hauteur / 2.0))
        y += hauteur + 0.50 * hc_u

    fond = f'  <path fill="{NOIR}" stroke="{CONTOUR}" stroke-width="10" d="{chemin_rect_arrondi(0.0, 0.0, w, h, RAYON_E30 * hc_u)}" />'
    larg_mm = w / UNITES_PAR_MM_REEL
    haut_mm = h / UNITES_PAR_MM_REEL
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": sorted(polices),
        "hb_mm": hb_mm,
        "hc_mm": [hb_mm],
        "dimensions_panneaux_mm": dimensions_panneaux([(w, h)]),
    }
    return assembler_svg(larg_mm, haut_mm, [fond, *balises]), meta


# Idéogrammes des espaces protégés (E33) : parcs naturels régionaux ID15a1 à ID15a48 (Morvan : ID15a22),
# parc national ID15b, réserve naturelle ID15c, Conservatoire du littoral ID15d, Grand Site de France ID15f.
IDEOGRAMME_E33_RE = re.compile(r"ID15(a\d{1,2}|[bcdf])", re.IGNORECASE)
PETITS_MOTS_RE = re.compile(r"_([^_]+)_")


def _est_cadre_id15(trace: str) -> bool:
    """Vrai pour le cadre d'un idéogramme isolé (fond blanc, filet, bordure marron), que la case du panneau remplace."""
    if 'fill="none" stroke="#1b1918"' in trace:
        return True
    pen = BoundsPen(None)
    parse_path(re.search(r' d="([^"]+)"', trace)[1], pen)
    if pen.bounds is None:
        return False
    # Le cadre touche la bordure (x < 4300 ou x > 16000) ; aucun emblème ne va aussi loin.
    return pen.bounds[0] < 4300.0 or pen.bounds[2] > 16000.0


def _charger_ideogramme_e33(code: str) -> tuple[float, tuple[float, float], list[str]]:
    """Retourne (échelle pour une case de hauteur 1, centre, tracés) de l'emblème d'un idéogramme ID15, sans son cadre."""
    if not IDEOGRAMME_E33_RE.fullmatch(code):
        raise ValueError(f"Idéogramme {code!r} non admis sur un E33 (ID15a1 à ID15a48, ID15b, ID15c, ID15d ou ID15f).")
    code = "ID15" + code[4:].lower()
    larg, haut, translation, traces = lire_symbole(DOSSIER_SIGNAUX / fichier_ideogramme(code))
    tx, ty = (float(v) for v in re.fullmatch(r"translate\(([-\d.]+),([-\d.]+)\)", translation).groups())
    # Ovale des parcs régionaux : 14 000 unités pour 0,765 ; autres : carré blanc de 12 000 unités pour 0,84.
    # ID15f, au cadre plus fin : même côté hors tout que les autres (0,98), soit 15 000 unités.
    if code.startswith("ID15a"):
        echelle = 0.765 / 14000.0
    else:
        echelle = 0.98 / 15000.0 if code == "ID15f" else 0.84 / 12000.0
    return echelle, (larg / 2.0 - tx, haut / 2.0 - ty), [t for t in traces if not _est_cadre_id15(t)]


def _habiller_panneau_a_case(
    w: float, h: float, ep: float, rayon: float, fond: str, listel: str, contenu: list[str] | None
) -> list[str]:
    """Fond et listel d'un panneau E33 ou E36, avec sa case carrée à gauche quand `contenu` est fourni."""
    r_int = rayon - ep
    balises = [
        f'  <path fill="{listel}" stroke="{CONTOUR}" stroke-width="10" d="{chemin_rect_arrondi(0.0, 0.0, w, h, rayon)}" />'
    ]
    if contenu is None:
        d = chemin_rect_arrondi(ep, ep, w - 2.0 * ep, h - 2.0 * ep, r_int)
        return [*balises, f'  <path fill="{fond}" stroke="none" d="{d}" />']
    return [
        *balises,
        f'  <path fill="{fond}" stroke="none" '
        f'd="{chemin_rect_arrondi(ep, ep, h - 2.0 * ep, h - 2.0 * ep, r_int, 0.0, 0.0, r_int)}" />',
        f'  <path fill="{BLANC}" stroke="none" d="{chemin_rect_arrondi(0.08 * h, 0.08 * h, 0.84 * h, 0.84 * h, 0.0)}" />',
        *contenu,
        f'  <path fill="{fond}" stroke="none" '
        f'd="{chemin_rect_arrondi(h, ep, w - h - ep, h - 2.0 * ep, 0.0, r_int, r_int, 0.0)}" />',
    ]


def generer_e33(
    type_iisr: str,
    lignes: list[str],
    ideogramme: str,
    hb_mm: float = 100.0,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau E33a (espace protégé) ou E33b (commune d'un espace protégé), blanc sur fond marron."""
    if not lignes:
        raise ValueError(f"Un panneau {type_iisr} porte au moins une ligne de texte.")
    if type_iisr == "E33b" and not lignes[0].lower().startswith("commune d"):
        raise ValueError("Un E33b commence par « Commune du », « Commune de »… ; pour l'espace lui-même, utiliser E33a.")
    echelle, (cx, cy), traces = _charger_ideogramme_e33(ideogramme)

    hc_mm = hc_pour_fond(hb_mm, "marron")
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    # Lignes centrées ; un petit mot de liaison `_DU_` est réduit de deux gammes, sur la même ligne de base.
    petit_u = gamme_inferieure(gamme_inferieure(hc_mm)) * UNITES_PAR_MM_REEL
    # Grand Site de France (annexe de l'arrêté, p. 37) : nom en capitales droites, label en italique plus petit.
    label = len(lignes) > 1 and lignes[-1] == "Grand Site de France"
    tailles = [hc_u] * len(lignes)
    if label:
        tailles[-1] = gamme_inferieure(hc_mm) * UNITES_PAR_MM_REEL
    composees = []
    for numero, ligne in enumerate(lignes):
        police = "L2" if label and numero < len(lignes) - 1 else "L4-fonce"
        morceaux, x = [], 0.0
        for rang, texte in enumerate(PETITS_MOTS_RE.split(ligne)):
            if not texte.strip():
                continue
            d, (xmin, _, xmax, _), _ = vectoriser_ligne(police, texte.strip(), petit_u if rang % 2 else tailles[numero])
            x += 0.85 * hc_u if morceaux else 0.0
            morceaux.append((d, x - xmin))
            x += xmax - xmin
        composees.append((x, morceaux))

    # Proportions relevées sur `E33a_ex1.svg`, `E33a_ex2.svg` et `E33b.svg` ; la case de l'idéogramme est carrée.
    h = (sum(tailles) + (len(lignes) - 1) * 0.35 * hc_u + hc_u) / 0.93
    ep = 0.035 * h
    w_texte = max(c[0] for c in composees)
    w = h + w_texte + hc_u + ep
    rayon = 0.095 * h
    h_nat = h
    if not ajuste:
        # La case carrée suit la hauteur : la longueur en dépend ; listel et rayon ne changent pas.
        longueur, hauteurs = normaliser_panneaux(
            [h / UNITES_PAR_MM_REEL],
            lambda hs: (hs[0] * UNITES_PAR_MM_REEL + w_texte + hc_u + ep) / UNITES_PAR_MM_REEL,
        )
        w, h = longueur * UNITES_PAR_MM_REEL, hauteurs[0] * UNITES_PAR_MM_REEL
    balises = _habiller_panneau_a_case(w, h, ep, rayon, MARRON, BLANC, [
        f'  <g transform="translate({h / 2.0:.1f},{h / 2.0:.1f}) scale({echelle * h:.6f}) '
        f'translate({-cx:g},{-cy:g})" stroke-width="28.222">',
        *traces,
        "  </g>",
    ])
    y = ep + 0.50 * hc_u + hc_u + (h - h_nat) / 2.0
    for numero, (largeur, morceaux) in enumerate(composees):
        if numero:
            y += 0.35 * hc_u + tailles[numero]
        x0 = h + (w - h - ep - largeur) / 2.0
        for d, dx in morceaux:
            balises.append(f'  <path fill="{BLANC}" stroke="none" transform="translate({x0 + dx:.1f},{y:.1f})" d="{d}" />')

    larg_mm = w / UNITES_PAR_MM_REEL
    haut_mm = h / UNITES_PAR_MM_REEL
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": ["L2", "L4-fonce"] if label else ["L4-fonce"],
        "hb_mm": hb_mm,
        "hc_mm": [hc_mm],
        "dimensions_panneaux_mm": dimensions_panneaux([(w, h)]),
    }
    return assembler_svg(larg_mm, haut_mm, balises), meta


# Aires E34 : fond, et cartouches dont l'un doit surmonter le panneau de sortie (IISR-5, art. 99-3 et 99-4).
TYPES_E34: dict[str, tuple[str, tuple[str, ...]]] = {
    "E34a": ("noir", ()),
    "E34b": ("noir", ("E42", "E43", "E47")),
    "E34c": ("bleu", ()),
    "E34d": ("bleu", ("E42",)),
}


def generer_e34(
    type_iisr: str,
    lignes: list[str],
    hb_mm: float = 100.0,
    cartouche: str | None = None,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau d'entrée (E34a, E34c) ou de sortie barrée (E34b, E34d) d'une aire."""
    if not lignes:
        raise ValueError(f"Un panneau {type_iisr} porte au moins une ligne de texte.")
    fond, admis = TYPES_E34[type_iisr]
    if admis and cartouche is None:
        raise ValueError(f"Un {type_iisr} est surmonté d'un cartouche {' ou '.join(admis)} (IISR-5, art. 99-4).")
    if cartouche is not None and detecter_type_cartouche(cartouche) not in admis:
        raise ValueError(
            f"Cartouche {cartouche!r} non admis sur un {type_iisr} "
            f"({' ou '.join(admis) if admis else 'aucun cartouche'} ; IISR-5, art. 99-4)."
        )

    # L'exception Hc = Hb de l'art. 99-1 ne vise que E31 et E32.
    hc_mm = hc_pour_fond(hb_mm, fond)
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    composees = [vectoriser_ligne("L4-fonce", ligne, hc_u) for ligne in lignes]

    # Proportions relevées sur `E34A.svg` (une ligne) et `E35A.svg` (deux lignes, ancien nom du E34c).
    marge_v = (0.38 if len(lignes) == 1 else 0.55) * hc_u
    w = max(b[2] - b[0] for _, b, _ in composees) + 0.76 * hc_u
    h = (len(lignes) + 0.67 * (len(lignes) - 1)) * hc_u + 2.0 * marge_v
    rayon = 0.16 * hc_u
    h_nat = h
    if not ajuste:
        longueur, hauteurs = normaliser_panneaux([h / UNITES_PAR_MM_REEL], lambda _: w / UNITES_PAR_MM_REEL)
        w, h = longueur * UNITES_PAR_MM_REEL, hauteurs[0] * UNITES_PAR_MM_REEL
    polices = {"L4-fonce"}
    balises: list[str] = []
    x_p, y_p, w_total = 0.0, 0.0, w
    if cartouche is not None:
        hc_cart_mm = gamme_inferieure(hc_mm)
        _, w_cart, _, _ = dessiner_rangee_cartouches([cartouche], hc_cart_mm, 0.0, 0.0)
        w_total = max(w, w_cart)
        x_p = (w_total - w) / 2.0
        balises, _, h_cart, p_cart = dessiner_rangee_cartouches([cartouche], hc_cart_mm, w_total / 2.0, 0.0)
        polices |= p_cart
        y_p = h_cart + 0.02 * hc_u

    balises.append(
        f'  <path fill="{STYLES_FOND[fond]["fond"]}" stroke="{CONTOUR}" stroke-width="10" '
        f'd="{chemin_rect_arrondi(x_p, y_p, w, h, rayon)}" />'
    )
    y = y_p + marge_v + hc_u + (h - h_nat) / 2.0
    for d, (xmin, _, xmax, _), _ in composees:
        x = x_p + (w - (xmax - xmin)) / 2.0 - xmin
        balises.append(f'  <path fill="{BLANC}" stroke="none" transform="translate({x:.1f},{y:.1f})" d="{d}" />')
        y += 1.67 * hc_u
    if admis:
        balises.append(barre_de_sortie(x_p, y_p, w, h, 0.28 * hc_u, rayon))

    larg_mm = w_total / UNITES_PAR_MM_REEL
    haut_mm = (y_p + h) / UNITES_PAR_MM_REEL
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": sorted(polices),
        "hb_mm": hb_mm,
        "hc_mm": [hc_mm],
        "dimensions_panneaux_mm": dimensions_panneaux([(w, h)]),
    }
    return assembler_svg(larg_mm, haut_mm, balises), meta


ESPACE_SVG = "http://www.w3.org/2000/svg"
BALISES_LOGO_REFUSEES = {"text", "image", "script", "foreignObject"}


def inserer_logo(chemin: Path, x: float, y: float, cote: float, hauteur: float | None = None) -> str:
    """Insère un SVG fourni par l'utilisateur (logotype, dessin), centré dans un cadre, sans le déformer.

    Le cadre est un carré de côté `cote`, ou un rectangle de largeur `cote` quand `hauteur` est donnée.
    """
    try:
        racine = ET.parse(chemin).getroot()
    except (OSError, ET.ParseError) as err:
        raise ValueError(f"SVG fourni illisible : {chemin} ({err}).") from err
    if racine.tag != f"{{{ESPACE_SVG}}}svg":
        raise ValueError(f"Le fichier {chemin.name} n'est pas un fichier SVG.")
    refusees = {e.tag.rsplit("}", 1)[-1] for e in racine.iter() if isinstance(e.tag, str)} & BALISES_LOGO_REFUSEES
    if refusees:
        raise ValueError(f"Fichier {chemin.name} : tracés vectoriels seulement (trouvé : {', '.join(sorted(refusees))}).")
    if "viewBox" not in racine.attrib:
        try:
            larg, haut = (float(racine.attrib[k].removesuffix("px")) for k in ("width", "height"))
        except (KeyError, ValueError) as err:
            raise ValueError(f"Fichier {chemin.name} : attribut viewBox absent.") from err
        racine.set("viewBox", f"0 0 {larg:g} {haut:g}")
    for nom, valeur in (("x", x), ("y", y), ("width", cote), ("height", cote if hauteur is None else hauteur)):
        racine.set(nom, f"{valeur:.1f}")
    racine.set("preserveAspectRatio", "xMidYMid meet")
    # Valeurs par défaut du SVG : sans elles, le fichier inséré hériterait des réglages du panneau.
    for nom, valeur in (("fill-rule", "nonzero"), ("stroke-width", "1"), ("stroke-linejoin", "miter")):
        racine.attrib.setdefault(nom, valeur)
    ET.register_namespace("", ESPACE_SVG)
    return "  " + ET.tostring(racine, encoding="unicode").strip()


def generer_e36(
    type_iisr: str,
    lignes: list[str],
    hb_mm: float = 100.0,
    logo: Path | None = None,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau E36a (département) ou E36b (région), jaune sur fond bleu, logotype facultatif."""
    if not lignes:
        raise ValueError(f"Un panneau {type_iisr} porte au moins une ligne de texte.")
    hc_mm = hc_pour_fond(hb_mm, "bleu")
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    composees = [vectoriser_ligne("L5", ligne, hc_u) for ligne in lignes]

    # Proportions relevées sur `E36a-exemple.svg` et `E36b-exemple.svg` ; la case du logotype est carrée.
    n = len(lignes)
    h = (n + 0.67 * (n - 1) + 1.41) * hc_u / 0.924
    ep = 0.038 * h
    x_zone = h if logo else ep
    w_texte = max(b[2] - b[0] for _, b, _ in composees)
    w = x_zone + w_texte + 2.40 * hc_u + ep
    rayon = 0.107 * h
    h_nat = h
    if not ajuste:
        # La case du logotype suit la hauteur : la longueur en dépend ; listel et rayon ne changent pas.
        longueur, hauteurs = normaliser_panneaux(
            [h / UNITES_PAR_MM_REEL],
            lambda hs: ((hs[0] * UNITES_PAR_MM_REEL if logo else ep) + w_texte + 2.40 * hc_u + ep) / UNITES_PAR_MM_REEL,
        )
        w, h = longueur * UNITES_PAR_MM_REEL, hauteurs[0] * UNITES_PAR_MM_REEL
        x_zone = h if logo else ep
    contenu = [inserer_logo(logo, 0.12 * h, 0.12 * h, 0.76 * h)] if logo else None
    balises = _habiller_panneau_a_case(w, h, ep, rayon, BLEU, JAUNE, contenu)
    y = ep + 1.705 * hc_u + (h - h_nat) / 2.0
    for d, (xmin, _, xmax, _), _ in composees:
        x = x_zone + (w - x_zone - ep - (xmax - xmin)) / 2.0 - xmin
        balises.append(f'  <path fill="{JAUNE}" stroke="none" transform="translate({x:.1f},{y:.1f})" d="{d}" />')
        y += 1.67 * hc_u

    larg_mm = w / UNITES_PAR_MM_REEL
    haut_mm = h / UNITES_PAR_MM_REEL
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": ["L5"],
        "hb_mm": hb_mm,
        "hc_mm": [hc_mm],
        "dimensions_panneaux_mm": dimensions_panneaux([(w, h)]),
    }
    return assembler_svg(larg_mm, haut_mm, balises), meta


# Cotes du E38 en multiples de Hc : listel, rayon et écart entre registres comme les ensembles D (`d60.py`),
# marges et interligne comme le E36 ; hauteur du registre à case relevée sur l'annexe 23 de l'IISR.
LISTEL_E38, RAYON_E38, ECART_E38 = 0.10, 0.20, 0.27
MARGE_V_E38, MARGE_H_E38, INTERLIGNE_E38 = 0.705, 1.2, 0.67
HAUTEUR_CASE_E38 = 3.5


def generer_e38(
    lignes: list[str],
    message: str,
    hb_mm: float = 100.0,
    logo: Path | None = None,
    case: bool = True,
    ajuste: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau E38 (limite de gestion d'une autoroute) : deux registres blancs sur bleu.

    `lignes` : 1 à 3 lignes du premier registre ; `message` : texte du second, à droite de la case du logotype.
    Sans `logo`, la case reste un carré blanc à remplir ; `case` à False la supprime.
    """
    if not 1 <= len(lignes) <= 3:
        raise ValueError(f"E38 : 1 à 3 lignes au premier registre ({len(lignes)} données).")
    message = message.strip()
    if not message or "\n" in message or "\\n" in message:
        raise ValueError("E38 : une ligne de texte au second registre.")
    if logo and not case:
        raise ValueError("E38 : --logo et --sans-case ne vont pas ensemble.")
    # Italique L4 (IISR 1re partie, art. 11) ; fond foncé : Hc de la gamme supérieure (IISR 5e partie, art. 99-1).
    hc_mm = hc_pour_fond(hb_mm, "bleu")
    hc_u = hc_mm * UNITES_PAR_MM_REEL
    composees = [vectoriser_ligne("L4-fonce", ligne, hc_u) for ligne in [*lignes, message]]
    largeurs = [b[2] - b[0] for _, b, _ in composees]

    ep, rayon = LISTEL_E38 * hc_u, RAYON_E38 * hc_u
    n = len(lignes)
    hauteur_une = 2.0 * ep + (1.0 + 2.0 * MARGE_V_E38) * hc_u
    naturelles = [
        hauteur_une + (n - 1) * (1.0 + INTERLIGNE_E38) * hc_u,
        max(hauteur_une, HAUTEUR_CASE_E38 * hc_u if case else 0.0),
    ]
    bords = 2.0 * ep + 2.0 * MARGE_H_E38 * hc_u
    w1 = max(largeurs[:-1]) + bords

    def largeur_pour(hauteurs: list[float]) -> float:
        """Longueur minimale en unités SVG : la case carrée suit la hauteur du second registre."""
        zone = hauteurs[1] - ep if case else 0.0
        return max(w1, zone + largeurs[-1] + bords)

    hauteurs = list(naturelles)
    w = largeur_pour(hauteurs)
    if not ajuste:
        longueur, normales = normaliser_panneaux(
            [v / UNITES_PAR_MM_REEL for v in naturelles],
            lambda hs: largeur_pour([v * UNITES_PAR_MM_REEL for v in hs]) / UNITES_PAR_MM_REEL,
        )
        w = longueur * UNITES_PAR_MM_REEL
        hauteurs = [v * UNITES_PAR_MM_REEL for v in normales]

    h1, h2 = hauteurs
    y2 = h1 + ECART_E38 * hc_u
    balises = _habiller_panneau_a_case(w, h1, ep, rayon, BLEU, BLANC, None)
    contenu = None
    if case:
        contenu = [inserer_logo(logo, 0.12 * h2, 0.12 * h2, 0.76 * h2)] if logo else []
    balises += [f'  <g transform="translate(0,{y2:.1f})">', *_habiller_panneau_a_case(w, h2, ep, rayon, BLEU, BLANC, contenu), "  </g>"]

    def ecrire(rang: int, x: float, largeur: float, base: float) -> None:
        d, (xmin, _, xmax, _), _ = composees[rang]
        tx = x + (largeur - (xmax - xmin)) / 2.0 - xmin
        balises.append(f'  <path fill="{BLANC}" stroke="none" transform="translate({tx:.1f},{base:.1f})" d="{d}" />')

    base = ep + (MARGE_V_E38 + 1.0) * hc_u + (h1 - naturelles[0]) / 2.0
    for rang in range(n):
        ecrire(rang, 0.0, w, base + rang * (1.0 + INTERLIGNE_E38) * hc_u)
    x_zone = h2 if case else ep
    ecrire(n, x_zone, w - x_zone - ep, y2 + (h2 + hc_u) / 2.0)

    larg_mm = w / UNITES_PAR_MM_REEL
    haut_mm = (y2 + h2) / UNITES_PAR_MM_REEL
    meta = {
        "type_iisr": "E38",
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": ["L4-fonce"],
        "hb_mm": hb_mm,
        "hc_mm": [hc_mm],
        "dimensions_panneaux_mm": dimensions_panneaux([(w, h1), (w, h2)]),
    }
    return assembler_svg(larg_mm, haut_mm, balises), meta
