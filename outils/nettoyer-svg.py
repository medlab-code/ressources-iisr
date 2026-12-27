#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Nettoie et classe les signaux SVG officiels du Cerema sans perte géométrique.

Usage :
    python3 outils/nettoyer-svg.py [--entree brut/cerema-svg] [--sortie signaux]
        [--catalogue donnees/catalogue-signaux.json]

Règles de nettoyage :
- Conserve intégralement les couleurs, coordonnées de tracés, viewBox et dimensions.
- Supprime les métadonnées LibreOffice / Inkscape / Sodipodi / OpenOffice.
- Supprime les clipPath pleine page A4 hérités de LibreOffice et les BoundingBox vides.
- Supprime les groupes vides et aplatit les groupes purement structurels sans attribut
  géométrique ni visuel.
- Vérifie strictement que le nombre de primitives graphiques visibles est identique
  avant et après nettoyage pour chaque fichier.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys
import time
import xml.etree.ElementTree as ET

NS_SVG = "http://www.w3.org/2000/svg"
NS_XLINK = "http://www.w3.org/1999/xlink"

PREFIXES_A_SUPPRIMER = (
    "{http://www.inkscape.org/namespaces/inkscape}",
    "{http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd}",
    "{http://xml.openoffice.org/svg/export}",
)

BALISES_PRIMITIVES = {
    "path",
    "polygon",
    "polyline",
    "rect",
    "circle",
    "ellipse",
    "line",
    "use",
    "image",
    "text",
}

ATTRIBUTS_GROUPE_SIGNIFICATIFS = {
    "transform",
    "clip-path",
    "mask",
    "filter",
    "opacity",
    "style",
    "fill",
    "stroke",
    "fill-rule",
    "fill-opacity",
    "stroke-width",
    "stroke-opacity",
    "stroke-linejoin",
    "stroke-linecap",
    "stroke-dasharray",
    "stroke-dashoffset",
    "stroke-miterlimit",
    "display",
    "visibility",
    "color",
    "font-family",
    "font-size",
    "font-weight",
    "text-anchor",
}

CLASSEMENT_DOSSIERS: dict[str, str] = {
    "Panneaux_A": "danger",
    "Panneaux_AB": "intersections-priorite",
    "Panneaux_B/Interdiction": "prescription/interdiction",
    "Panneaux_B/Fin_interdiction": "prescription/fin-interdiction",
    "Panneaux_B/Obligation": "prescription/obligation",
    "Panneaux_B/Fin_obligation": "prescription/fin-obligation",
    "Panneaux_B/Prescription_zonale": "prescription/prescription-zonale",
    "Panneaux_C": "indication",
    "Panneaux_CE": "services",
    "Panneaux_D/Signaux_D": "direction/d",
    "Panneaux_D/Signaux_Da": "direction/da",
    "Panneaux_D/Signaux_Dc": "direction/dc",
    "Panneaux_D/Signaux_Dp": "direction/dp",
    "Panneaux_D/Signaux_Dv": "direction/dv",
    "Panneaux_E_EB/Signaux_E": "localisation/e",
    "Panneaux_E_EB/Signaux_EB": "localisation/eb",
    "Panneaux_G_balises_J/Signaux_G": "passages-niveau",
    "Panneaux_G_balises_J/Balises_J": "balises",
    "Panneaux_H": "information",
    "Panneaux_SR": "securite-routiere",
    "panneaux_K/Signaux_AK": "temporaire/ak",
    "panneaux_K/signaux_K": "temporaire/k",
    "panneaux_K/Signaux_KC": "temporaire/kc",
    "panneaux_K/Signaux_KD": "temporaire/kd",
    "panneaux_K/Signaux_KM": "temporaire/km",
    "panneaux_K/Signaux_KR": "temporaire/kr",
    "panneaux_K/Signaux_KX": "temporaire/kx",
    "Panonceaux_M/Type_M1": "panonceaux/m1",
    "Panonceaux_M/Type_M2": "panonceaux/m2",
    "Panonceaux_M/Type_M3": "panonceaux/m3",
    "Panonceaux_M/Type_M4": "panonceaux/m4",
    "Panonceaux_M/Type_M5": "panonceaux/m5",
    "Panonceaux_M/Type_M6": "panonceaux/m6",
    "Panonceaux_M/Type_M7": "panonceaux/m7",
    "Panonceaux_M/Type_M8": "panonceaux/m8",
    "Panonceaux_M/Type_M9": "panonceaux/m9",
    "Panonceaux_M/Type_M10": "panonceaux/m10",
    "Panonceaux_M/Type_M11": "panonceaux/m11",
    "Panonceaux_M/Type_M12": "panonceaux/m12",
    "Ideogrammes_ID": "ideogrammes",
    "Symboles_SC": "symboles/sc",
    "Symboles_SI": "symboles/si",
    "Symboles_SU_SE": "symboles/su-se",
}

COULEUR_RE = re.compile(r"#[0-9a-fA-F]{3,6}|rgb\(\s*\d+\s*,\s*\d+\s*,\s*\d+\s*\)")
URL_CLIP_RE = re.compile(r"^url\(#([^)]+)\)$")
DIM_MM_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*mm\s*$", re.I)

ET.register_namespace("", NS_SVG)
ET.register_namespace("xlink", NS_XLINK)


def nom_local(tag: str) -> str:
    """Retourne le nom local d'une balise XML sans espace de noms."""
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def est_namespace_a_supprimer(nom: str) -> bool:
    """Indique si une balise ou un attribut appartient à un espace d'éditeur à retirer."""
    return nom.startswith(PREFIXES_A_SUPPRIMER)


def est_bounding_box_vide(elem: ET.Element) -> bool:
    """Détecte les rectangles `BoundingBox` invisibles générés par LibreOffice."""
    if nom_local(elem.tag) != "rect":
        return False
    return (
        elem.attrib.get("class") == "BoundingBox"
        and elem.attrib.get("fill", "").strip().lower() == "none"
        and elem.attrib.get("stroke", "").strip().lower() == "none"
    )


def compter_primitives_visibles(root: ET.Element) -> dict[str, int]:
    """Compte les primitives graphiques hors `<defs>` et hors `BoundingBox` vides."""
    comptes: dict[str, int] = {}

    def parcourir(elem: ET.Element) -> None:
        loc = nom_local(elem.tag)
        if loc in ("defs", "clipPath", "mask", "pattern", "metadata", "title", "desc"):
            return
        if est_namespace_a_supprimer(elem.tag):
            return
        if loc in BALISES_PRIMITIVES and not est_bounding_box_vide(elem):
            comptes[loc] = comptes.get(loc, 0) + 1
        for enfant in elem:
            parcourir(enfant)

    parcourir(root)
    return comptes


def est_clip_pleine_page_a4(clip_elem: ET.Element) -> bool:
    """Reconnaît les `clipPath` pleine page (A4 ou US Letter, portrait/paysage) de LibreOffice."""
    cid = clip_elem.attrib.get("id", "")
    if cid not in ("presentation_clip_path", "presentation_clip_path_shrink"):
        return False
    enfants = list(clip_elem)
    if len(enfants) != 1 or nom_local(enfants[0].tag) != "rect":
        return False
    rect = enfants[0]
    try:
        largeur = float(rect.attrib.get("width", "0"))
        hauteur = float(rect.attrib.get("height", "0"))
    except ValueError:
        return False
    petit, grand = sorted((largeur, hauteur))
    return (petit >= 20900 and grand >= 29600) or (petit >= 21400 and grand >= 27800)


def nettoyer_attributs(elem: ET.Element) -> None:
    """Retire les attributs d'éditeurs (Inkscape, Sodipodi, OpenOffice)."""
    for cle in list(elem.attrib):
        if est_namespace_a_supprimer(cle):
            del elem.attrib[cle]


def contient_element_graphique(elem: ET.Element) -> bool:
    """Indique si un sous-arbre contient au moins une primitive graphique."""
    for noeud in elem.iter():
        loc = nom_local(noeud.tag)
        if loc in BALISES_PRIMITIVES and not est_bounding_box_vide(noeud):
            return True
    return False


def nettoyer_arbre(root: ET.Element) -> None:
    """Applique les règles de nettoyage sans perte sur un arbre SVG."""
    nettoyer_attributs(root)
    if root.attrib.get("version") == "1.2":
        root.attrib["version"] = "1.1"

    clips_supprimes: set[str] = set()

    def passe_suppression(parent: ET.Element) -> None:
        for enfant in list(parent):
            if est_namespace_a_supprimer(enfant.tag):
                parent.remove(enfant)
                continue
            loc = nom_local(enfant.tag)
            if loc == "metadata":
                parent.remove(enfant)
                continue
            if loc == "defs":
                classe = enfant.attrib.get("class", "")
                if classe in ("TextShapeIndex", "EmbeddedBulletChars"):
                    parent.remove(enfant)
                    continue
                if classe == "ClipPathGroup":
                    for sous in list(enfant):
                        if nom_local(sous.tag) == "clipPath" and est_clip_pleine_page_a4(sous):
                            clips_supprimes.add(sous.attrib["id"])
                            enfant.remove(sous)
                if len(enfant) == 0:
                    parent.remove(enfant)
                    continue
                nettoyer_attributs(enfant)
                continue
            if est_bounding_box_vide(enfant):
                parent.remove(enfant)
                continue
            nettoyer_attributs(enfant)
            passe_suppression(enfant)
            if loc == "g" and not contient_element_graphique(enfant):
                parent.remove(enfant)

    passe_suppression(root)

    # Retirer uniquement les références aux clipPath pleine page effectivement supprimés.
    if clips_supprimes:
        for elem in root.iter():
            clip_val = elem.attrib.get("clip-path", "").strip()
            corresp = URL_CLIP_RE.match(clip_val)
            if corresp and corresp.group(1) in clips_supprimes:
                del elem.attrib["clip-path"]

    # Supprimer les attributs id/class purement internes LibreOffice sur <g> et aplatir
    # les <g> sans aucun attribut géométrique ou visuel.
    def passe_aplatissement(parent: ET.Element) -> None:
        i = 0
        while i < len(parent):
            enfant = parent[i]
            loc = nom_local(enfant.tag)
            if loc in ("defs", "clipPath", "mask", "pattern"):
                i += 1
                continue
            passe_aplatissement(enfant)
            if loc == "g" and not (set(enfant.attrib.keys()) & ATTRIBUTS_GROUPE_SIGNIFICATIFS):
                # Remplacer le groupe inutile par ses enfants dans le même ordre.
                sous_elements = list(enfant)
                parent.remove(enfant)
                for j, sous in enumerate(sous_elements):
                    parent.insert(i + j, sous)
                continue
            i += 1

    passe_aplatissement(root)
    return supprimer_fond_blanc_parasite(root)


def bbox_rectangle_simple(d: str) -> tuple[float, float, float, float] | None:
    """Retourne (xmin, ymin, xmax, ymax) si `d` est un rectangle axial simple sans courbe."""
    if re.search(r"[CcQqAaSsTt]", d):
        return None
    jetons = re.findall(r"[A-Za-z]|-?\d+(?:\.\d+)?", d)
    pts: list[tuple[float, float]] = []
    x = 0.0
    y = 0.0
    cmd: str | None = None
    i = 0
    while i < len(jetons):
        j = jetons[i]
        if j.isalpha():
            cmd = j
            i += 1
            if cmd in ("Z", "z"):
                continue
        if cmd in ("M", "L"):
            x, y = float(jetons[i]), float(jetons[i + 1])
            i += 2
            pts.append((x, y))
        elif cmd in ("m", "l"):
            x += float(jetons[i])
            y += float(jetons[i + 1])
            i += 2
            pts.append((x, y))
            if cmd == "m":
                cmd = "l"
        elif cmd == "H":
            x = float(jetons[i])
            i += 1
            pts.append((x, y))
        elif cmd == "h":
            x += float(jetons[i])
            i += 1
            pts.append((x, y))
        elif cmd == "V":
            y = float(jetons[i])
            i += 1
            pts.append((x, y))
        elif cmd == "v":
            y += float(jetons[i])
            i += 1
            pts.append((x, y))
        else:
            return None
    if not (4 <= len(pts) <= 5):
        return None
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    xmin, xmax = min(xs), max(xs)
    ymin, ymax = min(ys), max(ys)
    for px, py in pts:
        if (abs(px - xmin) > 1.0 and abs(px - xmax) > 1.0) or (
            abs(py - ymin) > 1.0 and abs(py - ymax) > 1.0
        ):
            return None
    return (xmin, ymin, xmax, ymax)


def emprise_approchee_chemin(d: str) -> tuple[float, float]:
    """Estime (largeur, hauteur) d'un chemin SVG d'après ses points d'ancrage."""
    jetons = re.findall(r"[A-Za-z]|-?\d+(?:\.\d+)?", d)
    xs: list[float] = []
    ys: list[float] = []
    x = 0.0
    y = 0.0
    cmd: str | None = None
    i = 0
    while i < len(jetons):
        j = jetons[i]
        if j.isalpha():
            cmd = j
            i += 1
            if cmd in ("Z", "z"):
                continue
        try:
            if cmd in ("M", "L", "T"):
                x, y = float(jetons[i]), float(jetons[i + 1])
                i += 2
            elif cmd in ("m", "l", "t"):
                x += float(jetons[i])
                y += float(jetons[i + 1])
                i += 2
                if cmd == "m":
                    cmd = "l"
            elif cmd == "H":
                x = float(jetons[i])
                i += 1
            elif cmd == "h":
                x += float(jetons[i])
                i += 1
            elif cmd == "V":
                y = float(jetons[i])
                i += 1
            elif cmd == "v":
                y += float(jetons[i])
                i += 1
            elif cmd == "C":
                x, y = float(jetons[i + 4]), float(jetons[i + 5])
                i += 6
            elif cmd == "c":
                x += float(jetons[i + 4])
                y += float(jetons[i + 5])
                i += 6
            elif cmd in ("S", "Q"):
                x, y = float(jetons[i + 2]), float(jetons[i + 3])
                i += 4
            elif cmd in ("s", "q"):
                x += float(jetons[i + 2])
                y += float(jetons[i + 3])
                i += 4
            elif cmd == "A":
                x, y = float(jetons[i + 5]), float(jetons[i + 6])
                i += 7
            elif cmd == "a":
                x += float(jetons[i + 5])
                y += float(jetons[i + 6])
                i += 7
            else:
                break
            xs.append(x)
            ys.append(y)
        except (IndexError, ValueError):
            break
    if not xs:
        return (0.0, 0.0)
    return (max(xs) - min(xs), max(ys) - min(ys))


def est_fond_blanc_parasite(root: ET.Element) -> tuple[ET.Element, ET.Element] | None:
    """Identifie un premier `<path>` blanc rectangulaire opaque couvrant le panneau courbe."""
    vb = root.attrib.get("viewBox", "").replace(",", " ").split()
    if len(vb) != 4:
        return None
    try:
        vw = float(vb[2])
        vh = float(vb[3])
    except ValueError:
        return None
    if vw <= 0 or vh <= 0:
        return None

    paths_visibles: list[tuple[ET.Element, ET.Element]] = []

    def parcourir(parent: ET.Element) -> None:
        for enfant in parent:
            loc = nom_local(enfant.tag)
            if loc in ("defs", "clipPath", "mask", "pattern", "metadata", "title", "desc"):
                continue
            if loc == "path":
                paths_visibles.append((parent, enfant))
                if len(paths_visibles) >= 2:
                    return
            else:
                parcourir(enfant)
                if len(paths_visibles) >= 2:
                    return

    parcourir(root)
    if len(paths_visibles) < 2:
        return None

    parent0, p0 = paths_visibles[0]
    _, p1 = paths_visibles[1]
    fond = p0.attrib.get("fill", "").strip().lower()
    contour = p0.attrib.get("stroke", "none").strip().lower()
    if fond not in ("#ffffff", "#fefefe") or contour not in ("none", ""):
        return None

    bb = bbox_rectangle_simple(p0.attrib.get("d", ""))
    if not bb:
        return None
    rw = bb[2] - bb[0]
    rh = bb[3] - bb[1]
    if rw < 0.97 * vw or rh < 0.97 * vh:
        return None

    d1 = p1.attrib.get("d", "")
    if not re.search(r"[CcAa]", d1):
        return None
    w1, h1 = emprise_approchee_chemin(d1)
    if w1 < 0.85 * vw or h1 < 0.85 * vh:
        return None

    return (parent0, p0)


def supprimer_fond_blanc_parasite(root: ET.Element) -> bool:
    """Supprime le rectangle blanc opaque d'arrière-plan s'il est détecté avec certitude."""
    cible = est_fond_blanc_parasite(root)
    if cible is None:
        return False
    parent0, p0 = cible
    parent0.remove(p0)
    return True


def extraire_mm(valeur: str | None) -> float | None:
    """Extrait une dimension numérique en millimètres depuis un attribut SVG."""
    if not valeur:
        return None
    m = DIM_MM_RE.match(valeur)
    if not m:
        return None
    return round(float(m.group(1)), 3)


def extraire_couleurs(texte_svg: str) -> list[str]:
    """Recense les couleurs hexadécimales et rgb() distinctes d'un SVG."""
    trouvees: set[str] = set()
    for c in COULEUR_RE.findall(texte_svg):
        norm = c.lower()
        if re.fullmatch(r"#[0-9a-f]{3}", norm):
            norm = "#" + "".join(ch * 2 for ch in norm[1:])
        trouvees.add(norm)
    return sorted(trouvees)


def normaliser_xml(root: ET.Element) -> bytes:
    """Sérialise l'arbre XML nettoyé avec une indentation propre en UTF-8."""
    # Nettoyer les retours/espaces parasites hérités des entités &#10; de LibreOffice.
    for elem in root.iter():
        if nom_local(elem.tag) not in ("text", "tspan"):
            if elem.text is not None and elem.text.strip() == "":
                elem.text = None
            if elem.tail is not None and elem.tail.strip() == "":
                elem.tail = None
    ET.indent(root, space="  ")
    corps = ET.tostring(root, encoding="unicode")
    return ('<?xml version="1.0" encoding="UTF-8"?>\n' + corps + "\n").encode("utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="Nettoie et classe les signaux SVG du Cerema.")
    parser.add_argument("--entree", type=Path, default=Path("brut/cerema-svg"))
    parser.add_argument("--sortie", type=Path, default=Path("signaux"))
    parser.add_argument("--catalogue", type=Path, default=Path("donnees/catalogue-signaux.json"))
    parser.add_argument(
        "--en-place",
        action="store_true",
        help="Re-nettoie directement les SVG déjà classés dans --sortie en conservant le catalogue.",
    )
    args = parser.parse_args()

    dossier_entree: Path = args.entree
    dossier_sortie: Path = args.sortie
    chemin_catalogue: Path = args.catalogue

    entrees_existantes: dict[str, dict] = {}
    if args.en_place:
        if not chemin_catalogue.exists():
            raise RuntimeError(f"Catalogue existant introuvable pour --en-place : {chemin_catalogue}")
        cat_existant = json.loads(chemin_catalogue.read_text(encoding="utf-8"))
        source_meta = cat_existant.get("source", {})
        taille_brute_totale = cat_existant.get("taille_brute_octets", 0)
        for e in cat_existant.get("signaux", []):
            entrees_existantes[e["chemin"]] = e
        taches = [
            (Path(e["chemin"]), Path(e["chemin"]), e["source_cerema"])
            for e in cat_existant.get("signaux", [])
        ]
    else:
        manifeste_path = dossier_entree / "manifeste-brut.json"
        if not manifeste_path.exists():
            raise RuntimeError(f"Manifeste brut introuvable : {manifeste_path}")
        manifeste = json.loads(manifeste_path.read_text(encoding="utf-8"))
        source_meta = {
            "organisme": "Cerema — Équipements des routes et des rues",
            "page": manifeste.get("source_page"),
            "depot_box": manifeste.get("source_box"),
            "licence": "Etalab-2.0",
            "date_recuperation": manifeste.get("date_recuperation", time.strftime("%Y-%m-%d")),
        }
        taille_brute_totale = 0

        fichiers_svg = sorted(p for p in dossier_entree.rglob("*.svg") if p.is_file())
        if not fichiers_svg:
            raise RuntimeError(f"Aucun SVG trouvé dans {dossier_entree}")

        dossiers_inconnus: set[str] = set()
        for p in fichiers_svg:
            dossier_rel = p.parent.relative_to(dossier_entree).as_posix()
            if dossier_rel not in CLASSEMENT_DOSSIERS:
                dossiers_inconnus.add(dossier_rel)
        if dossiers_inconnus:
            raise RuntimeError(
                f"Dossier(s) Cerema inconnu(s) dans {dossier_entree} : {sorted(dossiers_inconnus)}"
            )

        taches = []
        destinations_vues: dict[Path, str] = {}
        for p in fichiers_svg:
            dossier_rel = p.parent.relative_to(dossier_entree).as_posix()
            sous_dossier_cible = CLASSEMENT_DOSSIERS[dossier_rel]
            cible = dossier_sortie / sous_dossier_cible / p.name
            if cible in destinations_vues:
                raise RuntimeError(
                    f"Collision de nom vers {cible} : {destinations_vues[cible]} et {dossier_rel}/{p.name}"
                )
            destinations_vues[cible] = f"{dossier_rel}/{p.name}"
            taches.append((p, cible, f"{dossier_rel}/{p.name}"))

    entrees_catalogue: list[dict] = []
    octets_avant = 0
    octets_apres = 0
    nb_fonds_blancs = 0

    for src, cible, source_cerema in taches:
        brut = src.read_bytes()
        octets_avant += len(brut)
        try:
            root = ET.fromstring(brut)
        except ET.ParseError as exc:
            raise RuntimeError(f"XML invalide dans {source_cerema} : {exc}") from exc

        avant = compter_primitives_visibles(root)
        total_avant = sum(avant.values())
        if total_avant < 1:
            raise RuntimeError(f"Aucune primitive graphique visible dans {source_cerema}")

        fond_supprime = nettoyer_arbre(root)
        if fond_supprime:
            nb_fonds_blancs += 1
        apres = compter_primitives_visibles(root)

        attendu = dict(avant)
        if fond_supprime:
            attendu["path"] = attendu.get("path", 0) - 1
            if attendu["path"] == 0:
                del attendu["path"]
        if apres != attendu:
            raise RuntimeError(
                f"Divergence de primitives pour {source_cerema} : "
                f"attendu={attendu}, apres={apres} (fond_supprime={fond_supprime})"
            )

        propre = normaliser_xml(root)
        octets_apres += len(propre)
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_bytes(propre)

        texte_propre = propre.decode("utf-8")
        sous_dossier_cible = cible.parent.relative_to(dossier_sortie).as_posix()
        parties_cat = sous_dossier_cible.split("/", 1)
        categorie = parties_cat[0]
        sous_categorie = parties_cat[1] if len(parties_cat) > 1 else None

        largeur_mm = extraire_mm(root.attrib.get("width"))
        hauteur_mm = extraire_mm(root.attrib.get("height"))
        couleurs = extraire_couleurs(texte_propre)
        contient_texte = apres.get("text", 0) > 0
        contient_image = apres.get("image", 0) > 0

        note = None
        if cible.name == "auou.svg":
            note = "Nom d'origine Cerema conservé dans le dossier Panneaux_A ; identité visuelle à vérifier."

        entree: dict = {
            "code": cible.stem,
            "categorie": categorie,
            "sous_categorie": sous_categorie,
            "chemin": cible.as_posix(),
            "source_cerema": source_cerema,
            "largeur_mm_svg": largeur_mm,
            "hauteur_mm_svg": hauteur_mm,
            "viewbox": root.attrib.get("viewBox"),
            "couleurs": couleurs,
            "contient_texte": contient_texte,
            "contient_image_matricielle": contient_image,
            "taille_octets": len(propre),
            "sha256": hashlib.sha256(propre).hexdigest(),
        }
        if note:
            entree["note"] = note
        entrees_catalogue.append(entree)

    entrees_catalogue.sort(key=lambda e: e["chemin"])
    taille_brute_finale = taille_brute_totale if args.en_place and taille_brute_totale else octets_avant
    catalogue = {
        "source": source_meta,
        "nombre_signaux": len(entrees_catalogue),
        "taille_brute_octets": taille_brute_finale,
        "taille_nettoyee_octets": octets_apres,
        "signaux": entrees_catalogue,
    }
    chemin_catalogue.parent.mkdir(parents=True, exist_ok=True)
    chemin_catalogue.write_text(
        json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    gain = (1.0 - octets_apres / taille_brute_finale) * 100.0 if taille_brute_finale else 0.0
    print(
        f"Nettoyage réussi : {len(entrees_catalogue)} signaux SVG, "
        f"{nb_fonds_blancs} fond(s) blanc(s) parasite(s) retiré(s), "
        f"{taille_brute_finale / 1e6:.2f} Mo → {octets_apres / 1e6:.2f} Mo (−{gain:.1f} %)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
