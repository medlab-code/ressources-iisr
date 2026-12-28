# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Panneaux C65a et C65b du péage en flux libre (arrêté du 4 septembre 2025 ; IISR-5, art. 74-1, annexe 1, p. 86).

Les fichiers `C65a.svg` et `C65b.svg` fournis par le Cerema montrent d'autres panneaux : ce sont des copies de ses
D46a et D46b. Dessins dans les pixels des figures de l'IISR ; largeur du C65c, hauteur aux proportions des figures.
"""

from __future__ import annotations

from collections.abc import Callable
import math

from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.svgLib.path import parse_path

from direction_iisr.texte import vectoriser_ligne
from ideogrammes_complementaires import lire_traces, path_plein
from signaux_complementaires import BLANC, NOIR, Dessin, bornes, transformer
from signaux_securite import BLEU, Figure

LARGEUR_MM = 692.0
PENTE_L4 = 10.5  # inclinaison de la L4, en degrés
BLEU_NIRIO, CYAN_NIRIO = "#282d87", "#00b9ff"


def _redresser(d: str, pente: float) -> str:
    """Redresse un tracé en décalant chaque point de `pente` fois son ordonnée."""
    stylo = SVGPathPen(None)
    parse_path(d, TransformPen(stylo, (1, 0, pente, 1, 0, 0)))
    return stylo.getCommands()


def _nirio(f: Figure, cx: float, cy: float, k: float) -> list[str]:
    """Marque de l'exemple officiel ; (cx, cy) : centre du losange, `k` : échelle par rapport à la figure du C65b."""

    def p(x: float, y: float) -> str:
        return f"{f.x(cx + (x - 74.3) * k):.1f},{f.y(cy + (y - 190.0) * k):.1f}"

    def poly(*points: tuple[float, float]) -> str:
        return "M " + " L ".join(p(x, y) for x, y in points) + " Z"

    def ellipse(x: float, y: float, rx: float, ry: float, sens: int = 1) -> str:
        arc = f"A {rx * k * f.kx:.1f},{ry * k * f.ky:.1f} 0 1 {sens}"
        return f"M {p(x - rx, y)} {arc} {p(x + rx, y)} {arc} {p(x - rx, y)} Z"

    losange = poly((74.3, 175.2), (88.0, 190.0), (74.3, 204.6), (60.6, 190.0))
    chevron = poly((66.6, 202.0), (67.7, 200.9), (74.3, 207.6), (80.9, 200.9), (82.0, 202.0), (74.3, 209.9))
    n = (
        f"M {p(93, 200.7)} L {p(93, 181)} L {p(99, 181)} L {p(99, 182.6)} C {p(100.3, 181.2)} {p(102, 180.4)} "
        f"{p(104, 180.4)} C {p(108.6, 180.4)} {p(111, 183.4)} {p(111, 188)} L {p(111, 200.7)} L {p(105, 200.7)} "
        f"L {p(105, 189.5)} C {p(105, 187.3)} {p(104, 186.1)} {p(102.1, 186.1)} C {p(100.2, 186.1)} {p(99, 187.4)} "
        f"{p(99, 189.5)} L {p(99, 200.7)} Z"
    )
    r = (
        f"M {p(126, 200.7)} L {p(126, 186.5)} L {p(123.4, 186.5)} L {p(123.4, 181)} L {p(132, 181)} L {p(132, 183.2)} "
        f"C {p(133.2, 181.5)} {p(135.2, 180.7)} {p(138, 180.7)} L {p(138, 187)} C {p(134, 187)} {p(132, 188.6)} "
        f"{p(132, 191.6)} L {p(132, 200.7)} Z"
    )
    lettres = [n, r, f"{ellipse(159.6, 191, 10.1, 10.6)} {ellipse(159.6, 191, 4.4, 4.9, 0)}"]
    for x in (118.1, 144.0):
        lettres += [poly((x - 3.1, 181), (x + 3.1, 181), (x + 3.1, 200.7), (x - 3.1, 200.7)), ellipse(x, 177, 3.2, 3.2)]
    return [path_plein(CYAN_NIRIO, losange), path_plein(CYAN_NIRIO, chevron), *(path_plein(BLEU_NIRIO, d) for d in lettres)]


def _adresse(f: Figure, x0: float, x1: float, base: float) -> str:
    """« site.com » en caractères droits : L4 claire redressée, la L1 n'ayant pas de minuscules."""
    pente = math.tan(math.radians(PENTE_L4))
    d, _, _ = vectoriser_ligne("L4-clair", "site.com", 1000.0)
    d = _redresser(d, pente)
    xa, _, xb, _ = bornes(d)
    k = (f.x(x1) - f.x(x0)) / (xb - xa)
    return path_plein(NOIR, transformer(d, k, k, f.x(x0) - k * xa, f.y(base)))


def _telepeage(f: Figure, x0: float, y0: float, cote: float) -> list[str]:
    """Carré noir et « t » du C64d du Cerema, de `cote` pixels."""
    traces = lire_traces("indication/C64d_ex2.svg")
    xa, ya, xb, _ = bornes(traces["path17"][1])
    k = cote * f.kx / (xb - xa)
    couleurs = (("path17", NOIR), ("path18", "#faab44"), ("path19", "#faab44"))
    return [path_plein(c, transformer(traces[i][1], k, k, f.x(x0) - k * xa, f.y(y0) - k * ya)) for i, c in couleurs]


def _figure(larg_px: float, haut_px: float) -> Figure:
    return Figure(0, 0, larg_px, haut_px, LARGEUR_MM, LARGEUR_MM * haut_px / larg_px)


def c65a() -> Dessin:
    f = _figure(189, 237)
    encarts = [f.rectangle(BLANC, 26.4, y, 163, y + 42.4) for y in (78.3, 127.8, 177.2)]
    return f.fini([
        f.rectangle(BLANC, 0, 0, 189, 237, 9), f.rectangle(BLEU, 4.2, 4.2, 184.8, 232, 6),
        f.texte("paiement", 56.3, 132, 36.6), f.texte("péage flux libre", 27.3, 161.4, 61.8), *encarts,
        _adresse(f, 62, 127, 105.9), *_nirio(f, 57.4, 148.3, 189 / 244),
        *_telepeage(f, 74.2, 177.7, 41.2),
    ])  # fmt: skip


def c65b() -> Dessin:
    f = _figure(244, 237)
    encarts = [f.rectangle(BLANC, 34, y, 210, y + 54.4) for y in (100.3, 163.4)]
    return f.fini([
        f.rectangle(BLANC, 0, 0, 244, 237, 11), f.rectangle(BLEU, 5.4, 5.4, 238.6, 230.6, 7),
        f.texte("payez le péage", 41.4, 201.8, 46.7), f.texte("sous 72 heures", 39.7, 204.8, 79.4), *encarts,
        _adresse(f, 80, 164, 135.7), *_nirio(f, 74.3, 190, 1),
    ])  # fmt: skip


_ARRETE = "arrêté INTS2521311A du 4 septembre 2025"
_NOTE = (
    "Largeur du C65c, proportions de la figure de l'IISR (5e partie, p. 86) ; adresse et marques de l'exemple officiel. "
    "Le fichier du même nom du Cerema est une copie de son D46."
)

PEAGE_FLUX_LIBRE: dict[str, tuple[str, Callable[[], Dessin], str, str]] = {
    "C65a": ("indication", c65a, _ARRETE, _NOTE),
    "C65b": ("indication", c65b, _ARRETE, _NOTE),
}
