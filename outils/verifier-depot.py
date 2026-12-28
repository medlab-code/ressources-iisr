#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Vérifie l'intégrité complète du dépôt ressources-iisr.

Usage :
    python3 outils/verifier-depot.py

Contrôles réalisés :
1. Validité syntaxique de tous les fichiers JSON dans `donnees/`.
2. Cohérence exacte entre `signaux/**/*.svg` et `donnees/catalogue-signaux.json`
   (présence, SHA-256, XML valide, `version="1.1"`, `viewBox`, au moins 1 primitive,
   absence de résidus LibreOffice / Inkscape / Sodipodi / BoundingBox), aucun espace
   d'indentation dans les `<text>`, fonds blancs ajoutés conformes aux tables et au catalogue.
3. Validité `%PDF-` et empreintes SHA-256 de tous les PDF listés dans
   `reglementation/SOURCES.md`.
4. Présence des fichiers attendus dans `polices/typoroute/`.
5. Aucun dessin ne dépasse de sa `viewBox` (contours compris, tolérance de 0,3 %). Une forme taillée
   exactement au bord n'est pas détectée.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

RACINE = Path(__file__).resolve().parent.parent


def _charger_nettoyer_svg():
    chemin = Path(__file__).resolve().parent / "nettoyer-svg.py"
    spec = importlib.util.spec_from_file_location("nettoyer_svg", chemin)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Impossible de charger {chemin}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_NETTOYER = _charger_nettoyer_svg()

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

MARQUEURS_INTERDITS = (
    "sodipodi",
    "inkscape",
    "xml.openoffice.org",
    "EmbeddedBulletChars",
    "TextShapeIndex",
    'class="BoundingBox"',
    "presentation_clip_path",
)

FICHIERS_TYPOROUTE_ATTENDUS = [
    "LICENSE.md",
    "README.md",
    "ttf/Typoroute2002-L1_100.ttf",
    "ttf/Typoroute2002-L11.ttf",
    "ttf/Typoroute2002-L12.ttf",
    "ttf/Typoroute88-7R.ttf",
    "ttf/Typoroute88-7U.ttf",
    "svg/Typoroute88_7.svg",
    "dxf/Typoroute88_7R.dxf",
    "dxf/Typoroute88_7U.dxf",
]


def nom_local(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def sha256_fichier(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def verifier_json(erreurs: list[str]) -> dict[str, dict]:
    dossier = RACINE / "donnees"
    charges: dict[str, dict] = {}
    fichiers = sorted(dossier.glob("*.json"))
    if not fichiers:
        erreurs.append("Aucun fichier JSON trouvé dans donnees/.")
        return charges
    for f in fichiers:
        try:
            charges[f.name] = json.loads(f.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            erreurs.append(f"JSON invalide : donnees/{f.name} ({exc})")
    print(f"[JSON] {len(charges)} fichier(s) valide(s).")
    return charges


def _controler_svg_commun(chemin: Path, rel: str, sha_attendu: str, interdire_texte: bool, erreurs: list[str]) -> ET.Element | None:
    contenu = chemin.read_bytes()
    if hashlib.sha256(contenu).hexdigest() != sha_attendu:
        erreurs.append(f"SHA-256 différent pour {rel}")
        return None
    texte = contenu.decode("utf-8")
    marqueurs = [m for m in MARQUEURS_INTERDITS if m in texte]
    if marqueurs:
        erreurs.append(f"Résidu(s) interdit(s) dans {rel} : {marqueurs}")
        return None
    try:
        root = ET.fromstring(contenu)
    except ET.ParseError as exc:
        erreurs.append(f"XML invalide dans {rel} : {exc}")
        return None
    if root.attrib.get("version") != "1.1":
        erreurs.append(f"Attribut version != '1.1' dans {rel} ({root.attrib.get('version')!r})")
        return None
    vb = root.attrib.get("viewBox", "")
    nombres_vb = vb.replace(",", " ").split()
    if len(nombres_vb) != 4:
        erreurs.append(f"viewBox invalide dans {rel} : {vb!r}")
        return None
    try:
        _, _, w_vb, h_vb = (float(x) for x in nombres_vb)
        if w_vb <= 0 or h_vb <= 0:
            raise ValueError("dimensions non positives")
    except ValueError:
        erreurs.append(f"viewBox numérique invalide dans {rel} : {vb!r}")
        return None
    nb_prim = sum(1 for elem in root.iter() if nom_local(elem.tag) in BALISES_PRIMITIVES)
    if nb_prim < 1:
        erreurs.append(f"Aucune primitive graphique dans {rel}")
        return None
    if interdire_texte and any(nom_local(elem.tag) == "text" for elem in root.iter()):
        erreurs.append(f"Balise <text> non vectorisée dans {rel}")
        return None
    return root


def texte_indente(root: ET.Element) -> bool:
    """Indique si un `<text>` contient des nœuds d'espaces avec retour à la ligne (indentation)."""

    def parasite(contenu: str | None) -> bool:
        return contenu is not None and "\n" in contenu and not contenu.strip()

    return any(
        parasite(noeud.text) or (noeud is not texte and parasite(noeud.tail))
        for texte in root.iter()
        if nom_local(texte.tag) == "text"
        for noeud in texte.iter()
    )


def controler_complements(root: ET.Element, entree: dict, erreurs: list[str]) -> bool:
    """Compare les fonds blancs ajoutés d'un SVG aux tables de nettoyage et au catalogue."""
    rel = entree["chemin"]
    cle = rel.removeprefix("signaux/")
    attendu = len(_NETTOYER.CONTOURS_A_REMPLIR.get(cle, ())) + len(_NETTOYER.TRACES_A_REMPLIR.get(cle, ()))
    trouve = sum(e.get("id", "").startswith(_NETTOYER.PREFIXE_COMPLEMENT) for e in root.iter())
    signale = entree.get("complete_hors_cerema", False)
    ids = {e.get("id") for e in root.iter()}
    restants = [i for i in _NETTOYER.RECTANGLES_A_RETIRER.get(cle, ()) if i in ids]
    if restants:
        erreurs.append(f"Rectangle(s) de fond parasite(s) restant(s) dans {rel} : {restants}")
        return False
    if any(nom_local(e.tag) == "text" for e in root.iter()):
        erreurs.append(f"<text> non converti en tracés dans {rel}")
        return False
    a_retirer = _NETTOYER.corrections_signaux.ELEMENTS_A_RETIRER.get(cle, ())
    if any(i in ids for i in a_retirer):
        erreurs.append(f"Élément(s) à retirer encore présent(s) dans {rel}")
        return False
    if entree.get("corrige_hors_cerema", False) != (cle in _NETTOYER.CLES_CORRIGEES):
        erreurs.append(f"corrige_hors_cerema incohérent dans {rel}")
        return False
    cadre = _NETTOYER.CADRES_A_CORRIGER.get(cle)
    if cadre is not None and root.attrib.get("viewBox") != cadre:
        erreurs.append(f"Cadre inattendu dans {rel} : {root.attrib.get('viewBox')!r}, attendu {cadre!r}")
        return False
    if trouve != attendu or signale != (attendu > 0):
        erreurs.append(
            f"Compléments incohérents dans {rel} : attendu={attendu}, trouvé={trouve}, "
            f"complete_hors_cerema={signale}"
        )
        return False
    return True


def verifier_signaux(catalogue: dict | None, erreurs: list[str]) -> None:
    dossier_signaux = RACINE / "signaux"
    svg_disque = sorted(p.relative_to(RACINE).as_posix() for p in dossier_signaux.rglob("*.svg"))
    if not catalogue:
        erreurs.append("Catalogue donnees/catalogue-signaux.json absent ou invalide.")
        return

    entrees = catalogue.get("signaux", [])
    if catalogue.get("nombre_signaux") != len(entrees):
        erreurs.append(
            f"nombre_signaux ({catalogue.get('nombre_signaux')}) != len(signaux) ({len(entrees)})"
        )
    chemins_cat = [e["chemin"] for e in entrees]
    if sorted(chemins_cat) != svg_disque:
        manquants = set(chemins_cat) - set(svg_disque)
        en_trop = set(svg_disque) - set(chemins_cat)
        if manquants:
            erreurs.append(f"SVG absents du disque ({len(manquants)}) : {sorted(manquants)[:5]}")
        if en_trop:
            erreurs.append(f"SVG non catalogués ({len(en_trop)}) : {sorted(en_trop)[:5]}")

    nb_ok = 0
    nb_fonds_blancs = 0
    for e in entrees:
        chemin = RACINE / e["chemin"]
        if not chemin.exists():
            continue
        root = _controler_svg_commun(chemin, e["chemin"], e["sha256"], False, erreurs)
        if root is None:
            continue
        declare = e["chemin"].removeprefix("signaux/") in _NETTOYER.RECTANGLES_A_RETIRER
        if not declare and _NETTOYER.est_fond_blanc_parasite(root) is not None:
            nb_fonds_blancs += 1
            erreurs.append(f"Fond blanc rectangulaire parasite restant dans {e['chemin']}")
            continue
        if texte_indente(root):
            erreurs.append(f"Espaces d'indentation dans un <text> de {e['chemin']}")
            continue
        if not controler_complements(root, e, erreurs):
            continue
        nb_ok += 1

    print(f"[SVG] {nb_ok}/{len(entrees)} signaux valides, {nb_fonds_blancs} fond(s) blanc(s) parasite(s).")


def verifier_signaux_generes(catalogue: dict | None, erreurs: list[str]) -> None:
    dossier = RACINE / "signaux-generes"
    svg_disque = sorted(p.relative_to(RACINE).as_posix() for p in dossier.rglob("*.svg")) if dossier.exists() else []
    if not catalogue:
        erreurs.append("Catalogue donnees/catalogue-signaux-generes.json absent ou invalide.")
        return

    entrees = catalogue.get("signaux", [])
    if catalogue.get("nombre_signaux") != len(entrees):
        erreurs.append(
            f"catalogue-signaux-generes : nombre_signaux ({catalogue.get('nombre_signaux')}) != len(signaux) ({len(entrees)})"
        )
    chemins_cat = [e["chemin"] for e in entrees]
    if sorted(chemins_cat) != svg_disque:
        manquants = set(chemins_cat) - set(svg_disque)
        en_trop = set(svg_disque) - set(chemins_cat)
        if manquants:
            erreurs.append(f"SVG générés absents du disque ({len(manquants)}) : {sorted(manquants)[:5]}")
        if en_trop:
            erreurs.append(f"SVG générés non catalogués ({len(en_trop)}) : {sorted(en_trop)[:5]}")

    nb_ok = 0
    for e in entrees:
        chemin = RACINE / e["chemin"]
        if not chemin.exists():
            continue
        root = _controler_svg_commun(chemin, e["chemin"], e["sha256"], True, erreurs)
        if root is not None:
            nb_ok += 1
    print(f"[SVG générés] {nb_ok}/{len(entrees)} fichiers vectoriels valides (zéro <text>).")


def _verifier_catalogue_svg(
    dossier_nom: str,
    catalogue: dict | None,
    nom_catalogue: str,
    cle_liste: str,
    cle_nombre: str,
    libelle: str,
    erreurs: list[str],
) -> None:
    dossier = RACINE / dossier_nom
    svg_disque = sorted(p.relative_to(RACINE).as_posix() for p in dossier.rglob("*.svg")) if dossier.exists() else []
    if not catalogue:
        erreurs.append(f"Catalogue donnees/{nom_catalogue} absent ou invalide.")
        return

    entrees = catalogue.get(cle_liste, [])
    if catalogue.get(cle_nombre) != len(entrees):
        erreurs.append(
            f"{nom_catalogue} : {cle_nombre} ({catalogue.get(cle_nombre)}) != len({cle_liste}) ({len(entrees)})"
        )
    chemins_cat = [e["chemin"] for e in entrees]
    if sorted(chemins_cat) != svg_disque:
        manquants = set(chemins_cat) - set(svg_disque)
        en_trop = set(svg_disque) - set(chemins_cat)
        if manquants:
            erreurs.append(f"{libelle} absents du disque ({len(manquants)}) : {sorted(manquants)[:5]}")
        if en_trop:
            erreurs.append(f"{libelle} non catalogués ({len(en_trop)}) : {sorted(en_trop)[:5]}")

    nb_ok = 0
    for e in entrees:
        chemin = RACINE / e["chemin"]
        if not chemin.exists():
            continue
        root = _controler_svg_commun(chemin, e["chemin"], e["sha256"], True, erreurs)
        if root is not None:
            nb_ok += 1
    print(f"[{libelle}] {nb_ok}/{len(entrees)} fichiers vectoriels valides (zéro <text>).")


def verifier_marquage(catalogue: dict | None, erreurs: list[str]) -> None:
    _verifier_catalogue_svg(
        "marquage",
        catalogue,
        "catalogue-marquage.json",
        "motifs",
        "nombre_motifs",
        "Marquage",
        erreurs,
    )


def verifier_supports(catalogue: dict | None, erreurs: list[str]) -> None:
    _verifier_catalogue_svg(
        "supports",
        catalogue,
        "catalogue-supports.json",
        "supports",
        "nombre_supports",
        "Supports",
        erreurs,
    )


def verifier_donnees_lot2(jsons: dict[str, dict], erreurs: list[str]) -> None:
    materiaux = jsons.get("materiaux-marquage.json")
    if not materiaux:
        erreurs.append("Fichier donnees/materiaux-marquage.json absent ou invalide.")
    else:
        for cle in ("sources", "familles_produits", "classes_nf_en_1436", "preregles_rendu_photo"):
            if cle not in materiaux:
                erreurs.append(f"Clé manquante dans donnees/materiaux-marquage.json : {cle}")
        ids = {f.get("id") for f in materiaux.get("familles_produits", [])}
        for attendu in ("peinture", "thermocolle_prefabrique", "enduit_a_chaud", "enduit_a_froid"):
            if attendu not in ids:
                erreurs.append(f"Famille produit manquante dans materiaux-marquage.json : {attendu}")

    supports = jsons.get("supports-mats-iisr.json")
    if not supports:
        erreurs.append("Fichier donnees/supports-mats-iisr.json absent ou invalide.")
    else:
        for cle in ("reglementaire_iisr", "pratique_usuelle_marche_francais"):
            if cle not in supports:
                erreurs.append(f"Clé manquante dans donnees/supports-mats-iisr.json : {cle}")
    print("[Données Lot 2] Structure de materiaux-marquage.json et supports-mats-iisr.json contrôlée.")


def verifier_direction(catalogue: dict | None, erreurs: list[str]) -> None:
    _verifier_catalogue_svg(
        "direction",
        catalogue,
        "catalogue-direction.json",
        "panneaux",
        "nombre_panneaux",
        "Direction",
        erreurs,
    )


def verifier_donnees_lot3(jsons: dict[str, dict], erreurs: list[str]) -> None:
    direction = jsons.get("signalisation-directionnelle-iisr.json")
    if not direction:
        erreurs.append("Fichier donnees/signalisation-directionnelle-iisr.json absent ou invalide.")
    else:
        for cle in (
            "sources",
            "gammes_hauteurs_caracteres",
            "couleurs_fonds_et_polices",
            "cartouches_e40",
            "geometrie_composition_reference",
        ):
            if cle not in direction:
                erreurs.append(f"Clé manquante dans donnees/signalisation-directionnelle-iisr.json : {cle}")
        types = direction.get("cartouches_e40", {}).get("types", {})
        for attendu in ("E41", "E42", "E43", "E44", "E45", "E46", "E47"):
            if attendu not in types:
                erreurs.append(f"Cartouche manquant dans signalisation-directionnelle-iisr.json : {attendu}")
    print("[Données Lot 3] Structure de signalisation-directionnelle-iisr.json contrôlée.")


def verifier_pdf(erreurs: list[str]) -> None:
    sources_md = RACINE / "reglementation" / "SOURCES.md"
    if not sources_md.exists():
        erreurs.append("Fichier reglementation/SOURCES.md absent.")
        return
    texte = sources_md.read_text(encoding="utf-8")
    lignes = re.findall(r"^\|\s*`([^`]+\.pdf)`\s*\|[^|]*\|[^|]*\|[^|]*\|\s*`([0-9a-f]{64})`\s*\|", texte, re.M)
    if not lignes:
        erreurs.append("Aucune entrée PDF avec SHA-256 trouvée dans reglementation/SOURCES.md.")
        return
    pdf_disque = sorted(
        p.relative_to(RACINE / "reglementation").as_posix()
        for p in (RACINE / "reglementation").rglob("*.pdf")
    )
    pdf_listes = sorted(nom for nom, _ in lignes)
    if pdf_disque != pdf_listes:
        erreurs.append(f"PDF sur disque ({len(pdf_disque)}) != SOURCES.md ({len(pdf_listes)})")

    nb_ok = 0
    for rel, sha_attendu in lignes:
        chemin = RACINE / "reglementation" / rel
        if not chemin.exists():
            erreurs.append(f"PDF manquant : reglementation/{rel}")
            continue
        contenu = chemin.read_bytes()
        if not contenu.startswith(b"%PDF-"):
            erreurs.append(f"En-tête PDF invalide : reglementation/{rel}")
            continue
        sha_reel = hashlib.sha256(contenu).hexdigest()
        if sha_reel != sha_attendu:
            erreurs.append(f"SHA-256 différent pour reglementation/{rel}")
            continue
        nb_ok += 1
    print(f"[PDF] {nb_ok}/{len(lignes)} documents valides et conformes à SOURCES.md.")


FICHIERS_PROVISOIRES_ATTENDUS = [
    "LISEZMOI.md",
    "IISR2002-L2-provisoire.ttf",
    "IISR2002-L4-clair-provisoire.ttf",
    "IISR2002-L4-fonce-provisoire.ttf",
    "IISR2002-L5-provisoire.ttf",
]


TOLERANCE_HAUTEUR = 4  # unités de police (capitale = 1433)


def _lire_upm_ttf(contenu: bytes) -> int | None:
    """Lit `unitsPerEm` dans la table `head` d'un TTF sans dépendance externe."""
    import struct

    if len(contenu) < 12 or contenu[:4] != b"\x00\x01\x00\x00":
        return None
    nb_tables = struct.unpack(">H", contenu[4:6])[0]
    for i in range(nb_tables):
        pos = 12 + i * 16
        if pos + 16 > len(contenu):
            return None
        tag = contenu[pos : pos + 4]
        offset = struct.unpack(">I", contenu[pos + 8 : pos + 12])[0]
        if tag == b"head" and offset + 20 <= len(contenu):
            return struct.unpack(">H", contenu[offset + 18 : offset + 20])[0]
    return None


def verifier_polices(erreurs: list[str]) -> None:
    dossier = RACINE / "polices" / "typoroute"
    nb_ok = 0
    for rel in FICHIERS_TYPOROUTE_ATTENDUS:
        chemin = dossier / rel
        if not chemin.exists() or chemin.stat().st_size == 0:
            erreurs.append(f"Fichier Typoroute manquant ou vide : polices/typoroute/{rel}")
        else:
            nb_ok += 1
    print(f"[Polices] {nb_ok}/{len(FICHIERS_TYPOROUTE_ATTENDUS)} fichiers Typoroute présents.")


def controler_hauteurs_police(tt, police: str) -> list[str]:
    """Caractères dont le pied ou le sommet s'écarte des hauteurs communes de la police."""
    from fontTools.pens.boundsPen import BoundsPen  # type: ignore[import-not-found]

    sys.path.insert(0, str(RACINE / "outils"))
    import glyphes_cerema as ref

    x, hampe, rond = ref.SOMMET_X[police], ref.SOMMET_HAMPE[police], ref.DEBORD_HAUT
    pieds = {0: "ABDEFHIKLMNPRTVWXYZÆÀÂÄÉÈÊËÎÏŸ1247fhiklmnrvwxzîï", -ref.DEBORD: "CGJOSUŒÔÖÙÛÜ035689€abcdeostuæœàâäéèêëôöùûü"}
    sommets = {
        ref.CAPITALE: "ABDEFHIJKLMNPRTUVWXYZÆ1457",
        ref.CAPITALE + rond: "CGOQSŒÇ023689€",
        x: "uvwxyz",
        x + rond: "acegmnopqrsæœç",
        hampe: "bdhkl",
        hampe + rond: "f",
    }
    glyphes, cmap = tt.getGlyphSet(), tt.getBestCmap()
    ecarts = []
    for nom, rang, attendus in (("pied", 1, pieds), ("sommet", 3, sommets)):
        for hauteur, caracteres in attendus.items():
            for car in caracteres:
                if ord(car) not in cmap:
                    continue
                pen = BoundsPen(glyphes)
                glyphes[cmap[ord(car)]].draw(pen)
                if abs(pen.bounds[rang] - hauteur) > TOLERANCE_HAUTEUR:
                    ecarts.append(f"{car} ({nom} {pen.bounds[rang]:.0f}, attendu {hauteur})")
    return ecarts


def verifier_polices_provisoires(erreurs: list[str]) -> None:
    dossier = RACINE / "polices" / "provisoires-iisr"
    try:
        from fontTools.ttLib import TTFont  # type: ignore[import-not-found]
    except ImportError:
        TTFont = None

    nb_ok = 0
    for rel in FICHIERS_PROVISOIRES_ATTENDUS:
        chemin = dossier / rel
        if not chemin.exists() or chemin.stat().st_size == 0:
            erreurs.append(f"Fichier manquant ou vide : polices/provisoires-iisr/{rel}")
            continue
        if rel.endswith(".ttf"):
            contenu = chemin.read_bytes()
            upm = _lire_upm_ttf(contenu)
            if upm != 2048:
                erreurs.append(f"TTF invalide ou UPM != 2048 ({upm}) : polices/provisoires-iisr/{rel}")
                continue
            if TTFont is not None:
                tt = TTFont(str(chemin))
                cmap = tt.getBestCmap() or {}
                accents = "ÀÂÄÇÉÈÊËÎÏÔÖŒÙÛÜŸ"
                attendus = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789€" + accents
                if "-L2-" not in rel:  # L2 : majuscules seulement
                    attendus += "abcdefghijklmnopqrstuvwxyz" + accents.lower()
                manquants = [c for c in attendus if ord(c) not in cmap]
                if manquants:
                    erreurs.append(f"Glyphes manquants dans {rel} : {''.join(manquants)}")
                    continue
                ecarts = controler_hauteurs_police(tt, rel.split("-")[1])
                if ecarts:
                    erreurs.append(f"Hauteurs irrégulières dans {rel} : {', '.join(ecarts)}")
                    continue
        nb_ok += 1
    detail = " (avec contrôle des caractères et des hauteurs)" if TTFont is not None else " (en-tête et UPM)"
    print(f"[Polices provisoires] {nb_ok}/{len(FICHIERS_PROVISOIRES_ATTENDUS)} fichiers valides{detail}.")


def verifier_textes_signaux(erreurs: list[str]) -> None:
    """Les textes recomposés de `signaux/` doivent correspondre aux polices actuelles."""
    try:
        import fontTools  # type: ignore[import-not-found]  # noqa: F401
    except ImportError:
        print("[Textes de signaux/] non contrôlés (fontTools absent).")
        return
    sys.path.insert(0, str(RACINE / "outils"))
    spec = importlib.util.spec_from_file_location("recomposer", RACINE / "outils" / "recomposer-textes-signaux.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    try:
        perimes = module.fichiers_perimes()
    except (OSError, RuntimeError, ET.ParseError) as exc:
        erreurs.append(f"Textes de signaux/ non contrôlables : {exc}")
        return
    for chemin in perimes:
        erreurs.append(f"Texte périmé dans {chemin} : lancer outils/recomposer-textes-signaux.py")
    print(f"[Textes de signaux/] {len(module.textes_a_recomposer())} fichiers contrôlés, {len(perimes)} périmé(s).")


DOSSIERS_SVG = ("signaux", "signaux-generes", "direction", "marquage", "supports")
TOLERANCE_BORD = 0.003  # part du plus grand côté


def _emprise(elem: ET.Element, repere, trait: tuple[str, float]) -> list[tuple[float, float, float, float]]:
    """Emprises, dans le repère du document, des formes visibles de `elem` ; `trait` : contour hérité (couleur, largeur)."""
    from fontTools.pens.boundsPen import BoundsPen
    from fontTools.pens.recordingPen import RecordingPen
    from fontTools.pens.transformPen import TransformPen
    from fontTools.svgLib.path import parse_path
    from fontTools.svgLib.path.shapes import PathBuilder

    balise = nom_local(elem.tag)
    if balise in ("defs", "clipPath", "title", "desc"):
        return []
    for nom, valeurs in re.findall(r"(\w+)\(([^)]*)\)", elem.get("transform", "")):
        v = [float(x) for x in re.split(r"[\s,]+", valeurs.strip())]
        if nom == "translate":
            repere = repere.translate(v[0], v[1] if len(v) > 1 else 0.0)
        elif nom == "scale":
            repere = repere.scale(v[0], v[-1])
        elif nom == "rotate":
            cx, cy = v[1:] if len(v) == 3 else (0.0, 0.0)
            repere = repere.translate(cx, cy).rotate(math.radians(v[0])).translate(-cx, -cy)
        elif nom == "matrix":
            repere = repere.transform(v)
        else:
            raise ValueError(f"transformation {nom} non prévue")
    trait = (elem.get("stroke", trait[0]), float(elem.get("stroke-width", trait[1])))
    emprises = [e for enfant in elem for e in _emprise(enfant, repere, trait)]
    if balise in ("svg", "g"):
        return emprises
    if elem.get("fill") == "none" and trait[0] == "none":
        return emprises
    formes = PathBuilder()
    formes.add_path_from_element(ET.Element(f"{{http://www.w3.org/2000/svg}}{balise}", {k: v for k, v in elem.items() if k != "transform"}))
    if not formes.paths:
        raise ValueError(f"forme <{balise}> non prévue")
    marge = 0.0
    if trait[0] != "none":
        marge = trait[1] / 2.0 * math.sqrt(abs(repere[0] * repere[3] - repere[1] * repere[2]))
    plat = elem.get("stroke-linecap", "butt") == "butt"
    for d in formes.paths:
        releve = RecordingPen()
        parse_path(d, TransformPen(releve, repere))
        operations = releve.value
        debut = courant = (0.0, 0.0)
        for rang, (nom, points) in enumerate(operations):
            if nom == "moveTo":
                debut = courant = points[0]
                continue
            if nom == "endPath":
                continue
            suivant = debut if nom == "closePath" else points[-1]
            if nom in ("lineTo", "closePath"):
                # Un trait droit ne s'étend que sur ses côtés ; ses bouts ronds ou joints sont ajoutés ensuite.
                (ax, ay), (bx, by) = courant, suivant
                longueur = math.hypot(bx - ax, by - ay) or 1.0
                mx, my = marge * abs(by - ay) / longueur, marge * abs(bx - ax) / longueur
                emprises.append((min(ax, bx) - mx, min(ay, by) - my, max(ax, bx) + mx, max(ay, by) + my))
            else:
                stylo = BoundsPen(None)
                stylo.moveTo(courant)
                getattr(stylo, nom)(*points)
                x0, y0, x1, y1 = stylo.bounds
                emprises.append((x0 - marge, y0 - marge, x1 + marge, y1 + marge))
            if not plat or nom == "closePath" or operations[rang + 1][0] != "endPath":
                x, y = suivant
                emprises.append((x - marge, y - marge, x + marge, y + marge))
            courant = suivant
    return emprises


def verifier_bords(erreurs: list[str]) -> None:
    """Contrôle qu'aucun dessin n'est coupé par le bord de son fichier."""
    try:
        from fontTools.misc.transform import Identity
    except ImportError:
        print("[Bords] non contrôlés (fontTools absent).")
        return

    fichiers = [c for dossier in DOSSIERS_SVG for c in sorted((RACINE / dossier).rglob("*.svg"))]
    coupes = 0
    for chemin in fichiers:
        rel = chemin.relative_to(RACINE).as_posix()
        try:
            root = ET.parse(chemin).getroot()
            x, y, w, h = (float(v) for v in re.split(r"[\s,]+", root.get("viewBox", "").strip()))
            emprises = _emprise(root, Identity, ("none", 1.0))
        except (ET.ParseError, ValueError) as exc:
            erreurs.append(f"Bords non contrôlables dans {rel} : {exc}")
            continue
        depassement = max((max(x - a, y - b, c - x - w, d - y - h) for a, b, c, d in emprises), default=0.0)
        if depassement > TOLERANCE_BORD * max(w, h):
            erreurs.append(f"Dessin coupé par le bord dans {rel} : dépasse de {depassement / max(w, h):.1%}")
            coupes += 1
    print(f"[Bords] {len(fichiers)} fichiers contrôlés, {coupes} dessin(s) coupé(s).")


def main() -> int:
    erreurs: list[str] = []
    jsons = verifier_json(erreurs)
    verifier_signaux(jsons.get("catalogue-signaux.json"), erreurs)
    verifier_signaux_generes(jsons.get("catalogue-signaux-generes.json"), erreurs)
    verifier_marquage(jsons.get("catalogue-marquage.json"), erreurs)
    verifier_supports(jsons.get("catalogue-supports.json"), erreurs)
    verifier_donnees_lot2(jsons, erreurs)
    verifier_direction(jsons.get("catalogue-direction.json"), erreurs)
    verifier_donnees_lot3(jsons, erreurs)
    verifier_pdf(erreurs)
    verifier_polices(erreurs)
    verifier_polices_provisoires(erreurs)
    verifier_textes_signaux(erreurs)
    verifier_bords(erreurs)

    if erreurs:
        print(f"\nÉCHEC : {len(erreurs)} erreur(s) détectée(s) :", file=sys.stderr)
        for err in erreurs:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print("\nContrôle complet réussi : aucune erreur.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
