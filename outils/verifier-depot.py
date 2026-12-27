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
   absence de résidus LibreOffice / Inkscape / Sodipodi / BoundingBox).
3. Validité `%PDF-` et empreintes SHA-256 de tous les PDF listés dans
   `reglementation/SOURCES.md`.
4. Présence des fichiers attendus dans `polices/typoroute/`.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

RACINE = Path(__file__).resolve().parent.parent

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
    for e in entrees:
        chemin = RACINE / e["chemin"]
        if not chemin.exists():
            continue
        contenu = chemin.read_bytes()
        sha = hashlib.sha256(contenu).hexdigest()
        if sha != e["sha256"]:
            erreurs.append(f"SHA-256 différent pour {e['chemin']}")
            continue
        texte = contenu.decode("utf-8")
        marqueurs = [m for m in MARQUEURS_INTERDITS if m in texte]
        if marqueurs:
            erreurs.append(f"Résidu(s) interdit(s) dans {e['chemin']} : {marqueurs}")
            continue
        try:
            root = ET.fromstring(contenu)
        except ET.ParseError as exc:
            erreurs.append(f"XML invalide dans {e['chemin']} : {exc}")
            continue
        if root.attrib.get("version") != "1.1":
            erreurs.append(f"Attribut version != '1.1' dans {e['chemin']} ({root.attrib.get('version')!r})")
            continue
        vb = root.attrib.get("viewBox", "")
        nombres_vb = vb.replace(",", " ").split()
        if len(nombres_vb) != 4:
            erreurs.append(f"viewBox invalide dans {e['chemin']} : {vb!r}")
            continue
        try:
            _, _, w_vb, h_vb = (float(x) for x in nombres_vb)
            if w_vb <= 0 or h_vb <= 0:
                raise ValueError("dimensions non positives")
        except ValueError:
            erreurs.append(f"viewBox numérique invalide dans {e['chemin']} : {vb!r}")
            continue
        nb_prim = sum(
            1
            for elem in root.iter()
            if nom_local(elem.tag) in BALISES_PRIMITIVES
        )
        if nb_prim < 1:
            erreurs.append(f"Aucune primitive graphique dans {e['chemin']}")
            continue
        nb_ok += 1

    print(f"[SVG] {nb_ok}/{len(entrees)} signaux valides et conformes au catalogue.")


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


def main() -> int:
    erreurs: list[str] = []
    jsons = verifier_json(erreurs)
    verifier_signaux(jsons.get("catalogue-signaux.json"), erreurs)
    verifier_pdf(erreurs)
    verifier_polices(erreurs)

    if erreurs:
        print(f"\nÉCHEC : {len(erreurs)} erreur(s) détectée(s) :", file=sys.stderr)
        for err in erreurs:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print("\nContrôle complet réussi : aucune erreur.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
