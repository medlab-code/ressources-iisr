#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Recompose les textes corrigés de `signaux/` après une modification des polices.

Seuls les tracés `correction-…` déclarés dans `corrections_signaux.TEXTES` sont
redessinés, sans repasser par les fichiers bruts du Cerema. Les tailles et
empreintes de `donnees/catalogue-signaux.json` sont mises à jour.

    python3 outils/recomposer-textes-signaux.py              # recompose
    python3 outils/recomposer-textes-signaux.py --verifier   # signale sans écrire (code 1 si périmé)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import corrections_signaux as corrections

RACINE = Path(__file__).resolve().parent.parent
CATALOGUE = RACINE / "donnees" / "catalogue-signaux.json"
TRANSLATION = re.compile(r"translate\((-?[\d.]+)[ ,]+(-?[\d.]+)\)")


def textes_a_recomposer() -> dict[str, dict]:
    """Textes composés avec nos polices (les textes « exacts » viennent du fichier lui-même)."""
    resultat = {}
    for cle, textes in corrections.TEXTES.items():
        retenus = {i: lignes for i, lignes in textes.items() if not isinstance(lignes, str)}
        if retenus:
            resultat[cle] = retenus
    return resultat


def recomposer(contenu: str, cle: str, textes: dict) -> str:
    root = ET.fromstring(contenu.encode())
    parents = {enfant: parent for parent in root.iter() for enfant in parent}
    par_id = {e.get("id"): e for e in root.iter()}
    for ident, lignes in textes.items():
        for n, ligne in enumerate(lignes, 1):
            id_trace = f"{corrections.PREFIXE_AJOUT}{ident}-{n}"
            if id_trace not in par_id:
                raise RuntimeError(f"{id_trace} introuvable dans {cle}")
            m = TRANSLATION.fullmatch(parents[par_id[id_trace]].get("transform", ""))
            if not m:
                raise RuntimeError(f"Groupe parent de {id_trace} sans translation simple dans {cle}")
            d, gauche, droite, _ = corrections._texte_police(ligne)
            ancre, x, base = ligne[3:6]
            x -= {"debut": gauche, "fin": droite, "milieu": (gauche + droite) / 2}[ancre]
            neuf = f'd="{d}" transform="translate({x - float(m[1]):.0f},{base - float(m[2]):.0f})" id="{id_trace}"'
            motif = rf'd="[^"]*" transform="[^"]*" id="{re.escape(id_trace)}"'
            contenu, nb = re.subn(motif, lambda _: neuf, contenu)
            if nb != 1:
                raise RuntimeError(f"{id_trace} : {nb} tracé(s) remplacé(s) dans {cle}, 1 attendu")
    return contenu


def fichiers_perimes() -> dict[str, bytes]:
    """Fichiers dont les textes ne correspondent plus aux polices, avec leur contenu recomposé."""
    changes = {}
    for cle, textes in textes_a_recomposer().items():
        ancien = (RACINE / "signaux" / cle).read_text(encoding="utf-8")
        neuf = recomposer(ancien, cle, textes)
        if neuf != ancien:
            changes[f"signaux/{cle}"] = neuf.encode()
    return changes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--verifier", action="store_true", help="signaler les fichiers périmés sans écrire")
    args = parser.parse_args()

    textes = textes_a_recomposer()
    changes = fichiers_perimes()

    if args.verifier:
        for chemin in changes:
            print(f"périmé : {chemin}")
        print(f"{len(textes)} fichiers contrôlés, {len(changes)} à recomposer.")
        return 1 if changes else 0

    if changes:
        brut = CATALOGUE.read_text(encoding="utf-8")
        catalogue = json.loads(brut)
        entrees = {e["chemin"]: e for e in catalogue["signaux"]}
        for chemin, contenu in changes.items():
            entree = entrees[chemin]
            catalogue["taille_nettoyee_octets"] += len(contenu) - entree["taille_octets"]
            entree["taille_octets"] = len(contenu)
            entree["sha256"] = hashlib.sha256(contenu).hexdigest()
            (RACINE / chemin).write_bytes(contenu)
        fin = "\n" if brut.endswith("\n") else ""
        CATALOGUE.write_text(json.dumps(catalogue, indent=2, ensure_ascii=False) + fin, encoding="utf-8")
    print(f"{len(textes)} fichiers contrôlés, {len(changes)} recomposés.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
