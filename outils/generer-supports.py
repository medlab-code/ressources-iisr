#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Génère les profils SVG de supports et mâts standards en acier galvanisé (IISR 1re partie).

Chaque fichier est en vue de face à l'échelle `1 unité SVG = 1 mm`, hauteur hors sol 3 000 mm,
avec dégradé métallique acier galvanisé, bouchon obturateur en tête et deux colliers de fixation
représentatifs pour l'incrustation sur photo Panoramax.

Usage :
    python3 outils/generer-supports.py
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
HAUTEUR_MM = 3000.0
SOURCE_IISR1 = "reglementation/iisr/iisr-1-generalites-2025-09-04.pdf, art. 6 § B.1°, pp. 15-16"


def _generer_svg_support(
    titre: str,
    largeur_face_mm: float,
    profondeur_mm: float,
    circulaire: bool,
) -> str:
    marge_x = 12.0
    svg_w = largeur_face_mm + 2 * marge_x
    svg_h = HAUTEUR_MM
    x_tube = marge_x
    y_bouchon = 0.0
    h_bouchon = 12.0

    if circulaire:
        degrade = (
            '    <linearGradient id="galva" x1="0%" y1="0%" x2="100%" y2="0%">\n'
            '      <stop offset="0%" stop-color="#8b9196"/>\n'
            '      <stop offset="22%" stop-color="#c9cfd4"/>\n'
            '      <stop offset="48%" stop-color="#aeb4b9"/>\n'
            '      <stop offset="78%" stop-color="#80868b"/>\n'
            '      <stop offset="100%" stop-color="#9ca2a7"/>\n'
            "    </linearGradient>\n"
        )
    else:
        degrade = (
            '    <linearGradient id="galva" x1="0%" y1="0%" x2="100%" y2="0%">\n'
            '      <stop offset="0%" stop-color="#949a9f"/>\n'
            '      <stop offset="10%" stop-color="#c2c8cd"/>\n'
            '      <stop offset="88%" stop-color="#a8aeb3"/>\n'
            '      <stop offset="100%" stop-color="#7c8287"/>\n'
            "    </linearGradient>\n"
        )

    # Deux colliers de fixation typiques sur la partie haute (zone de fixation panneau).
    colliers = []
    for y_c in (240, 620):
        colliers.append(
            f'  <rect x="{x_tube - 5:.1f}" y="{y_c}" width="{largeur_face_mm + 10:.1f}" height="32" '
            'rx="2" fill="#8f959a" stroke="#5d6368" stroke-width="1"/>\n'
            f'  <circle cx="{x_tube - 1.5:.1f}" cy="{y_c + 16}" r="2.2" fill="#4f5458"/>\n'
            f'  <circle cx="{x_tube + largeur_face_mm + 1.5:.1f}" cy="{y_c + 16}" r="2.2" fill="#4f5458"/>'
        )

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" version="1.1" '
        f'width="{svg_w:.1f}mm" height="{svg_h:.1f}mm" viewBox="0 0 {svg_w:.1f} {svg_h:.1f}">\n'
        f"  <title>{titre}</title>\n"
        f"  <desc>Vue de face acier galvanisé ({largeur_face_mm:g} × {profondeur_mm:g} mm). "
        f"Source : {SOURCE_IISR1}. 1 unité SVG = 1 mm.</desc>\n"
        "  <defs>\n"
        f"{degrade}"
        "  </defs>\n"
        f'  <rect x="{x_tube:.1f}" y="{y_bouchon + h_bouchon:.1f}" '
        f'width="{largeur_face_mm:.1f}" height="{svg_h - h_bouchon:.1f}" fill="url(#galva)" '
        'stroke="#5e6469" stroke-width="0.8"/>\n'
        f'  <rect x="{x_tube - 1.0:.1f}" y="{y_bouchon:.1f}" '
        f'width="{largeur_face_mm + 2.0:.1f}" height="{h_bouchon:.1f}" rx="2" fill="#3b3e41"/>\n'
        + "\n".join(colliers)
        + "\n</svg>\n"
    )


def main() -> int:
    specs = [
        ("supports/support-carre-40x40-galva.svg", "40 × 40", 40.0, 40.0, "carrée", False),
        ("supports/support-rect-40x27-galva.svg", "40 × 27", 40.0, 27.0, "rectangulaire", False),
        ("supports/support-rect-80x40-galva.svg", "80 × 40", 80.0, 40.0, "rectangulaire", False),
        ("supports/support-carre-80x80-galva.svg", "80 × 80", 80.0, 80.0, "carrée", False),
        ("supports/support-rond-48-galva.svg", "Ø 48,3", 48.3, 48.3, "circulaire", True),
        ("supports/support-rond-60-galva.svg", "Ø 60,3", 60.3, 60.3, "circulaire", True),
        ("supports/support-rond-76-galva.svg", "Ø 76", 76.0, 76.0, "circulaire", True),
    ]
    entrees = []
    for rel, section, w_mm, prof_mm, forme, circ in specs:
        chemin = RACINE / rel
        chemin.parent.mkdir(parents=True, exist_ok=True)
        titre = f"Support métallique standard {section} mm — acier galvanisé"
        svg = _generer_svg_support(titre, w_mm, prof_mm, circ)
        chemin.write_text(svg, encoding="utf-8")
        entrees.append(
            {
                "chemin": rel,
                "section_mm": section,
                "largeur_face_mm": w_mm,
                "profondeur_mm": prof_mm,
                "forme": forme,
                "hauteur_hors_sol_mm": HAUTEUR_MM,
                "finition": "acier galvanisé à chaud",
                "moment_max_reglementaire_daNm": 570,
                "source_iisr": SOURCE_IISR1,
                "sha256": hashlib.sha256(chemin.read_bytes()).hexdigest(),
            }
        )

    catalogue = {
        "description": "Profils vectoriels SVG (vue de face) des supports métalliques d'accotement standards (IISR 1re partie, art. 6 § B.1°).",
        "unite": "1 unité SVG = 1 mm",
        "reference_donnees": "donnees/supports-mats-iisr.json",
        "nombre_supports": len(entrees),
        "supports": entrees,
    }
    chemin_cat = RACINE / "donnees" / "catalogue-supports.json"
    chemin_cat.write_text(json.dumps(catalogue, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"[Supports] {len(entrees)} profils SVG générés et catalogués dans donnees/catalogue-supports.json.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
