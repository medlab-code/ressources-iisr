# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Tracés SVG communs et écriture des fichiers."""

from __future__ import annotations

from pathlib import Path

from .constantes import MM_REEL_PAR_MM_SVG, ROUGE, UNITES_PAR_MM_REEL


def chemin_rect_arrondi(
    x: float,
    y: float,
    w: float,
    h: float,
    r_hg: float,
    r_hd: float | None = None,
    r_bd: float | None = None,
    r_bg: float | None = None,
) -> str:
    """Construit un rectangle SVG à rayons par coin (haut-gauche, haut-droit, bas-droit, bas-gauche)."""
    if r_hd is None:
        r_hd = r_hg
    if r_bd is None:
        r_bd = r_hg
    if r_bg is None:
        r_bg = r_hg
    rmax = min(w / 2.0, h / 2.0)
    r_hg = max(0.0, min(r_hg, rmax))
    r_hd = max(0.0, min(r_hd, rmax))
    r_bd = max(0.0, min(r_bd, rmax))
    r_bg = max(0.0, min(r_bg, rmax))

    def arc(r: float, ex: float, ey: float) -> str:
        return f"A {r:.1f},{r:.1f} 0 0 1 {ex:.1f},{ey:.1f}" if r > 0.0 else f"L {ex:.1f},{ey:.1f}"

    parts = [f"M {x + r_hg:.1f},{y:.1f}", f"H {x + w - r_hd:.1f}"]
    if r_hd > 0:
        parts.append(arc(r_hd, x + w, y + r_hd))
    parts.append(f"V {y + h - r_bd:.1f}")
    if r_bd > 0:
        parts.append(arc(r_bd, x + w - r_bd, y + h))
    parts.append(f"H {x + r_bg:.1f}")
    if r_bg > 0:
        parts.append(arc(r_bg, x, y + h - r_bg))
    parts.append(f"V {y + r_hg:.1f}")
    if r_hg > 0:
        parts.append(arc(r_hg, x + r_hg, y))
    parts.append("Z")
    return " ".join(parts)


def assembler_svg(larg_mm_reel: float, haut_mm_reel: float, elements: list[str]) -> str:
    """Enveloppe les primitives SVG dans un document 1:5 Cerema."""
    larg_svg = larg_mm_reel / MM_REEL_PAR_MM_SVG
    haut_svg = haut_mm_reel / MM_REEL_PAR_MM_SVG
    vw = larg_mm_reel * UNITES_PAR_MM_REEL
    vh = haut_mm_reel * UNITES_PAR_MM_REEL
    lignes = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" version="1.1" '
        f'width="{larg_svg:.2f}mm" height="{haut_svg:.2f}mm" '
        f'viewBox="0 0 {vw:.1f} {vh:.1f}" '
        f'preserveAspectRatio="xMidYMid" fill-rule="evenodd" stroke-width="10" stroke-linejoin="round">',
        *elements,
        "</svg>",
        "",
    ]
    return "\n".join(lignes)


def barre_de_sortie(x: float, y: float, w: float, h: float, b: float, r: float) -> str:
    """Barre rouge du coin bas gauche au coin haut droit, arrondie comme le cadre qu'elle traverse."""
    return (
        f'  <path fill="{ROUGE}" stroke="none" transform="translate({x:.1f},{y:.1f})" '
        f'd="M 0,{h - b:.1f} L {w - b:.1f},0 H {w - r:.1f} A {r:.1f},{r:.1f} 0 0 1 {w:.1f},{r:.1f} V {b:.1f} '
        f'L {b:.1f},{h:.1f} H {r:.1f} A {r:.1f},{r:.1f} 0 0 1 0,{h - r:.1f} Z" />'
    )


def ecrire_svg(chemin: Path, contenu: str) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(contenu, encoding="utf-8")
