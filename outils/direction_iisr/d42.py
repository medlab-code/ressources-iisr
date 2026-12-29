# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Panneaux de présignalisation diagrammatique D42a et D42b.

Un bloc « velo » est un encart cyclable Dv44 (IISR-5, art. 91-1 et 91-5) : sous les autres blocs de sa branche,
jamais seul, Hc de 40 mm par défaut et 50 mm au plus, sans dépasser Hb. Il est sans listel (arrêté, art. 5-6 et
modèle `Dv44.svg`). L'art. 5-3 parle pourtant d'encarts « blancs à listel vert pour les itinéraires cyclables » :
`listel_velo` ajoute ce listel. Sur les Dv42, le fond « velo » est celui du panneau, sans encart.

Carrefour (D42a, Dv42a) : si la direction principale est oblique, le tronc se courbe vers elle et les autres
branches, plus fines, s'y raccordent à des hauteurs différentes ; si elle est droite, le schéma est en croix.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
import math

from .constantes import BLANC, CONTOUR, NOIR, STYLES_FOND, UNITES_PAR_MM_REEL
from .dimensions import dimensions_panneaux, hc_pour_fond, normaliser_panneaux
from .mentions import dessiner_ligne_mention, mesurer_mention, parser_mention
from .texte import vectoriser_ligne
from .trace import assembler_svg, chemin_rect_arrondi


@dataclass
class BlocD42:
    fond: str
    lignes: list[str]


@dataclass
class BrancheD42:
    angle_deg: float  # 0 = haut, -90 = gauche, +90 = droite
    blocs: list[BlocD42] = field(default_factory=list)


def _chemin_fleche_branche_d42(
    x_depart: float,
    y_depart: float,
    ux: float,
    uy: float,
    longueur_fut: float,
    largeur_fut: float,
    hb_u: float,
) -> tuple[str, float, float]:
    """Trace un fût + tête de flèche normalisée (`D42B_ex1.svg`). Retourne (d, x_pointe, y_pointe)."""
    # Normale gauche dans le repère SVG (Y vers le bas) : rotation -90° de (ux, uy).
    nx = uy
    ny = -ux
    demi_f = largeur_fut / 2.0
    x_fin_fut = x_depart + ux * longueur_fut
    y_fin_fut = y_depart + uy * longueur_fut

    # Sommets de la tête de flèche mesurés sur D42B_ex1.svg (en multiples de Hb).
    tete = [
        (0.000, +demi_f / hb_u),
        (-0.700, +1.050),
        (+0.233, +1.050),
        (+1.166, 0.000),
        (+0.233, -1.050),
        (-0.700, -1.050),
        (0.000, -demi_f / hb_u),
    ]

    pts = [
        (x_depart - nx * demi_f, y_depart - ny * demi_f),
        (x_depart + nx * demi_f, y_depart + ny * demi_f),
    ]
    for u_loc, n_loc in tete:
        pts.append((x_fin_fut + (u_loc * ux + n_loc * nx) * hb_u, y_fin_fut + (u_loc * uy + n_loc * ny) * hb_u))

    d = " ".join(f"{'M' if i == 0 else 'L'} {px:.1f},{py:.1f}" for i, (px, py) in enumerate(pts)) + " Z"
    x_pointe = x_fin_fut + 1.166 * hb_u * ux
    y_pointe = y_fin_fut + 1.166 * hb_u * uy
    return d, x_pointe, y_pointe


class TroncCourbe:
    """Tronc d'un carrefour courbé vers la direction principale (modèles `D42A.svg` et `Dv42a.svg`).

    La courbe finit en (x_fin, 0) dans l'axe de la branche principale ; le tronc est vertical sous `y_debut`.
    Cotes relevées sur les modèles, en multiples de Hb. `cote` vaut 1 à droite du tronc et -1 à gauche.
    """

    LARGEUR, HAUTEUR_COURBE, FUT_PRINCIPAL = 0.87, 2.73, 3.30
    LARGEUR_LATERALE, TETE_LATERALE, CONGE = 0.50, 0.54, 1.10

    def __init__(self, angle_deg: float, hb_u: float) -> None:
        self.hb_u = hb_u
        self.largeur = self.LARGEUR * hb_u
        self.sens = 1.0 if angle_deg > 0.0 else -1.0
        self.angle = math.radians(abs(angle_deg))
        self.y_debut = self.HAUTEUR_COURBE * hb_u
        self.rayon = self.y_debut / math.sin(self.angle)
        self.x_fin = self.sens * self.rayon * (1.0 - math.cos(self.angle))

    def axe(self, y: float) -> tuple[float, float]:
        """Abscisse de l'axe à la hauteur y, et cap (radians, 0 = haut)."""
        theta = math.asin(max(0.0, min(self.y_debut - y, self.y_debut)) / self.rayon)
        return self.sens * self.rayon * (1.0 - math.cos(theta)), self.sens * theta

    def _bord(self, y: float, cote: float) -> tuple[float, float, float]:
        """Point du bord au droit de l'axe à la hauteur y, et cap de ce bord."""
        x, cap = self.axe(y)
        demi = cote * self.largeur / 2.0
        return x + demi * math.cos(cap), y + demi * math.sin(cap), cap

    def chemin(self, y_bas: float) -> str:
        (xg0, yg0, _), (xg1, yg1, _) = self._bord(self.y_debut, -1.0), self._bord(0.0, -1.0)
        (xd0, _, _), (xd1, yd1, _) = self._bord(self.y_debut, 1.0), self._bord(0.0, 1.0)
        r_g, r_d = (self.rayon + s * self.sens * self.largeur / 2.0 for s in (1.0, -1.0))
        aller, retour = (1, 0) if self.sens > 0 else (0, 1)
        return (
            f"M {xg0:.1f},{y_bas:.1f} V {yg0:.1f} A {r_g:.1f},{r_g:.1f} 0 0 {aller} {xg1:.1f},{yg1:.1f} "
            f"L {xd1:.1f},{yd1:.1f} A {r_d:.1f},{r_d:.1f} 0 0 {retour} {xd0:.1f},{yg0:.1f} V {y_bas:.1f} Z"
        )

    def laterale(self, angle_deg: float, y: float, cote: float) -> tuple[list[str], float, float]:
        """Branche secondaire partant de l'axe à la hauteur y : (tracés de la flèche et du congé, x_pointe, y_pointe)."""
        b = math.radians(angle_deg)
        ux, uy = math.sin(b), -math.cos(b)
        x, _ = self.axe(y)
        largeur, tete = self.LARGEUR_LATERALE * self.hb_u, self.TETE_LATERALE * self.hb_u
        fut = self.longueur_laterale(y) - 1.166 * tete
        d, xp, yp = _chemin_fleche_branche_d42(x, y, ux, uy, fut, largeur, tete)
        # Congé sous la branche, tangent au bord du tronc et au bord inférieur de la branche.
        xb, yb = x + cote * largeur / 2.0 * math.cos(b), y + cote * largeur / 2.0 * math.sin(b)

        def rencontre(px: float, py: float, cap: float) -> tuple[float, float]:
            """Intersection du bord du tronc (point, cap) et du bord inférieur de la branche."""
            vx, vy = math.sin(cap), -math.cos(cap)
            t = ((px - xb) * vy - (py - yb) * vx) / (ux * vy - uy * vx)
            return xb + t * ux, yb + t * uy

        px, py, cap = self._bord(y, cote)
        tangente = self.CONGE * self.hb_u * math.tan(abs(b - cap) / 2.0)
        x1, y1, cap1 = self._bord(rencontre(px, py, cap)[1] + tangente * math.cos(cap), cote)
        xc, yc = rencontre(x1, y1, cap1)
        conge = (
            f"M {x:.1f},{y:.1f} L {x1:.1f},{y1:.1f} Q {xc:.1f},{yc:.1f} "
            f"{xc + tangente * ux:.1f},{yc + tangente * uy:.1f} Z"
        )
        return [d, conge], xp, yp

    def longueur_laterale(self, y: float) -> float:
        """De l'axe à la pointe."""
        return (4.80 if y >= self.y_debut else 4.60) * self.hb_u


def _chemin_anneau_giratoire(cx: float, cy: float, r_int: float, r_ext: float) -> str:
    """Anneau de giratoire D42b ouvert en bas à gauche (angles SVG 112,5° → 157,5°)."""
    # L'ouverture en bas à gauche correspond à la zone d'entrée par le bas en sens anti-horaire.
    a_deb = math.radians(112.5)
    a_fin = math.radians(157.5)

    def pt(r: float, a: float) -> tuple[float, float]:
        return cx + r * math.cos(a), cy + r * math.sin(a)

    x1, y1 = pt(r_ext, a_deb)
    x2, y2 = pt(r_ext, a_fin)
    x3, y3 = pt(r_int, a_fin)
    x4, y4 = pt(r_int, a_deb)
    return (
        f"M {x1:.1f},{y1:.1f} "
        f"A {r_ext:.1f},{r_ext:.1f} 0 1 0 {x2:.1f},{y2:.1f} "
        f"L {x3:.1f},{y3:.1f} "
        f"A {r_int:.1f},{r_int:.1f} 0 1 1 {x4:.1f},{y4:.1f} Z"
    )


def mesurer_pile_blocs_d42(
    blocs: list[BlocD42], hb_mm: float, encart_velo: Callable[[list[str], set[str]], tuple] | None = None
) -> tuple[list[dict], float, float, set[str]]:
    """Mesure une pile verticale d'encarts/mentions associée à une branche D42.

    `encart_velo(lignes, polices)` rend (largeur, hauteur, balises) de l'encart Dv44 d'un bloc « velo ».
    """
    hb_u = hb_mm * UNITES_PAR_MM_REEL
    gap_blocs = 0.25 * hb_u
    infos: list[dict] = []
    w_max = 0.0
    h_tot = 0.0
    polices: set[str] = set()

    for idx, bloc in enumerate(blocs):
        if bloc.fond == "velo" and encart_velo:
            bw, bh, balises = encart_velo(bloc.lignes, polices)
            infos.append({"bloc": bloc, "est_encart": False, "w": bw, "h": bh, "balises": balises})
            w_max = max(w_max, bw)
            h_tot += bh + (gap_blocs if idx > 0 else 0.0)
            continue
        est_encart = bloc.fond not in ("blanc", "velo")  # fonds du panneau lui-même
        hc_mm = hc_pour_fond(hb_mm, bloc.fond)
        hc_u = hc_mm * UNITES_PAR_MM_REEL
        pad_h = 0.45 * hc_u if est_encart else 0.0
        pad_v = 0.35 * hc_u if est_encart else 0.0
        inter = 0.42 * hc_u

        lignes_m = []
        a_symbole = False
        w_txt = 0.0
        h_txt = 0.0
        for i, l_brut in enumerate(bloc.lignes):
            spec = parser_mention(l_brut)
            wg, hv, _, data = mesurer_mention(spec, bloc.fond, hc_mm)
            lignes_m.append((wg, hv, data))
            w_txt = max(w_txt, wg)
            a_symbole = a_symbole or data["a_symbole"]
            polices.update(data["polices"])
            h_txt += hv + (inter if i > 0 else 0.0)

        if est_encart and a_symbole:
            pad_v = 0.45 * hc_u
        bw = w_txt + 2.0 * pad_h
        bh = h_txt + 2.0 * pad_v
        infos.append(
            {
                "bloc": bloc,
                "est_encart": est_encart,
                "hc_mm": hc_mm,
                "hc_u": hc_u,
                "pad_h": pad_h,
                "pad_v": pad_v,
                "inter": inter,
                "lignes": lignes_m,
                "h_txt": h_txt,
                "w": bw,
                "h": bh,
            }
        )
        w_max = max(w_max, bw)
        h_tot += bh + (gap_blocs if idx > 0 else 0.0)

    return infos, w_max, h_tot, polices


def dessiner_pile_blocs_d42(
    infos: list[dict],
    hb_mm: float,
    x_ancre: float,
    y_haut: float,
    w_pile: float,
    alignement: str,
) -> list[str]:
    """Dessine une pile de blocs alignés à `gauche`, `droite` ou `centre`."""
    hb_u = hb_mm * UNITES_PAR_MM_REEL
    gap_blocs = 0.25 * hb_u
    balises: list[str] = []
    y_cur = y_haut

    for info in infos:
        bloc = info["bloc"]
        style = STYLES_FOND[bloc.fond]
        bw = float(info["w"])
        bh = float(info["h"])
        if alignement == "droite":
            bx = x_ancre + (w_pile - bw)
        elif alignement == "centre":
            bx = x_ancre + (w_pile - bw) / 2.0
        else:
            bx = x_ancre

        if "balises" in info:
            balises.extend([f'  <g transform="translate({bx:.1f},{y_cur:.1f})">', *info["balises"], "  </g>"])
            y_cur += bh + gap_blocs
            continue
        if info["est_encart"]:
            balises.append(
                f'  <path fill="{style["fond"]}" stroke="none" '
                f'd="{chemin_rect_arrondi(bx, y_cur, bw, bh, 0.0)}" />'
            )

        y_l = y_cur + (bh - float(info["h_txt"])) / 2.0
        x_txt = bx + float(info["pad_h"])
        for _, hv, data in info["lignes"]:
            balises.extend(dessiner_ligne_mention(data, bloc.fond, x_txt, None, y_l + hv / 2.0))
            y_l += hv + float(info["inter"])
        y_cur += bh + gap_blocs

    return balises


def generer_d42(
    branches: list[BrancheD42],
    est_giratoire: bool,
    hb_mm: float = 100.0,
    distance_m: str = "150 m",
    ajuste: bool = False,
    teinte: str = NOIR,
    ep_listel_hb: float = 0.25,
    dimensions: Callable[[float, float], tuple[float, float]] | None = None,
    distance_a_droite: bool = False,
    hc_velo_mm: float | None = None,
    listel_velo: bool = False,
    velo_du_panneau: bool = False,
) -> tuple[str, dict]:
    """Génère un panneau diagrammatique D42b (giratoire) ou D42a (carrefour plan).

    `hc_velo_mm` et `listel_velo` règlent les encarts Dv44 des blocs « velo ». Les derniers paramètres servent
    aux Dv42 (`velo_du_panneau` : les blocs « velo » sont le texte du panneau, sans encart) : `teinte` du listel,
    du schéma et du cartouche de distance, épaisseur du listel en multiples de Hb, `dimensions` (longueur et hauteur en mm pour un contenu donné, à la
    place du tableau des panneaux D) et cartouche de distance en bas à droite.
    """
    if not branches:
        raise ValueError("Au moins une branche est requise pour un panneau D42.")

    type_iisr = "D42b" if est_giratoire else "D42a"
    avec_velo = not velo_du_panneau and any(b.fond == "velo" for br in branches for b in br.blocs)
    if hc_velo_mm is not None and not 0.0 < hc_velo_mm <= min(50.0, hb_mm):
        raise ValueError(
            f"{type_iisr} : Hc = {hc_velo_mm:g} mm non admis pour l'encart vélo (50 mm au plus, sans dépasser "
            f"Hb = {hb_mm:g} mm ; IISR-5, art. 91-1)."
        )
    # L'anneau est ouvert sur l'entrée entre ces angles : une branche y serait détachée du schéma.
    if est_giratoire and any(-157.5 < b.angle_deg < -112.5 for b in branches):
        raise ValueError(f"{type_iisr} : pas de branche entre -157,5° et -112,5°, place de l'entrée du giratoire.")
    hc_velo_mm = min(40.0, hb_mm) if hc_velo_mm is None else hc_velo_mm
    if avec_velo:
        for br in branches:
            velos = [b for b in br.blocs if b.fond == "velo"]
            if velos and len(velos) == len(br.blocs):
                raise ValueError(f"{type_iisr} : un encart vélo n'est jamais seul sur une branche (IISR-5, art. 91-5).")
            if len(velos) > 1 or any(not 1 <= len(b.lignes) <= 2 for b in velos):
                raise ValueError(f"{type_iisr} : un seul encart vélo par branche, de 1 ou 2 mentions.")

    def encart_velo(angle: float) -> Callable[[list[str], set[str]], tuple]:
        def composer(lignes: list[str], polices_velo: set[str]) -> tuple:
            from .dv import composer_dv44  # import ici : dv.py importe ce module

            # Cycliste dans le sens de la branche, SC2 du côté extérieur.
            bloc = composer_dv44(
                lignes, "gauche" if angle < 0 else "droite", hc_velo_mm, polices_velo,
                vers_droite=angle > 0, listel=listel_velo,
            )  # fmt: skip
            return bloc.w, bloc.h, bloc.balises

        return composer

    hb_u = hb_mm * UNITES_PAR_MM_REEL
    ep_listel = ep_listel_hb * hb_u
    r_ext_p = 0.45 * hb_u
    r_int_p = max(r_ext_p - ep_listel, 0.0)
    marge_p = 0.85 * hb_u
    largeur_branche = 0.70 * hb_u
    r_int_gir = 2.00 * hb_u
    r_ext_gir = 3.50 * hb_u
    cx = 0.0
    cy = 0.0

    # Mesure des blocs de chaque branche.
    polices: set[str] = {"L4-clair"}
    etats: list[dict] = []
    branches_hautes = [b for b in branches if -45.0 < b.angle_deg < 45.0]
    deux_hautes = len(branches_hautes) >= 2
    # Carrefour dont la direction principale (la plus proche de la verticale) est oblique : tronc courbe.
    principale = None if est_giratoire else min(branches, key=lambda b: abs(b.angle_deg))
    if principale is not None and not 5.0 <= abs(principale.angle_deg) < 45.0:
        principale = None
    tronc = TroncCourbe(principale.angle_deg, hb_u) if principale else None
    if tronc:
        deux_hautes = False

    for br in branches:
        blocs = sorted(br.blocs, key=lambda b: b.fond == "velo") if avec_velo else br.blocs  # vélo en dessous
        infos, bw, bh, p_b = mesurer_pile_blocs_d42(blocs, hb_mm, encart_velo(br.angle_deg) if avec_velo else None)
        polices.update(p_b)
        l_fut = (2.80 if est_giratoire else 3.80) * hb_u
        if est_giratoire and deux_hautes and -45.0 < br.angle_deg < 45.0:
            l_fut = 3.20 * hb_u
        etats.append({"br": br, "infos": infos, "bw": bw, "bh": bh, "l_fut": l_fut})

    for e in etats:
        angle = e["br"].angle_deg
        e["haute"] = e["br"] is principale if tronc else -45.0 < angle < 45.0
        e["cote"] = (1.0 if angle >= principale.angle_deg else -1.0) if tronc else math.copysign(1.0, angle)

    y_raccord_max = 0.0
    if tronc:
        # Du côté vers lequel le tronc se courbe, les branches partent sous la courbe ; en face, à sa fin.
        # Sur un même côté, la plus écartée est la plus basse, et les mentions ne se touchent pas.
        for cote in (-1.0, 1.0):
            y = (4.43 if cote == tronc.sens else 0.42) * hb_u
            precedente = None
            for e in sorted(
                (e for e in etats if not e["haute"] and e["cote"] == cote), key=lambda e: abs(e["br"].angle_deg)
            ):
                angle = math.radians(e["br"].angle_deg)
                if precedente:
                    y += 3.0 * hb_u
                    voulu = precedente["y_pointe"] + (precedente["bh"] + e["bh"]) / 2.0 + 0.7 * hb_u
                    y = max(y, voulu + tronc.longueur_laterale(tronc.y_debut) * math.cos(angle))
                e["y_raccord"] = y
                e["y_pointe"] = y - tronc.longueur_laterale(y) * math.cos(angle)
                precedente = e
                y_raccord_max = max(y_raccord_max, y)

    # Placement initial des pointes et boîtes de mentions (en repère centré sur le diagramme).
    def placer_tout(extra_h_hautes: float = 0.0) -> tuple[list[dict], list[str], float, float, float, float]:
        diag_d: list[str] = []
        boites: list[dict] = []
        min_x = -r_ext_gir if est_giratoire else -1.0 * hb_u
        max_x = r_ext_gir if est_giratoire else 1.0 * hb_u
        min_y = -r_ext_gir if est_giratoire else -1.0 * hb_u
        max_y = r_ext_gir if est_giratoire else 1.0 * hb_u

        for e in etats:
            br: BrancheD42 = e["br"]
            rad = math.radians(br.angle_deg)
            ux = math.sin(rad)
            uy = -math.cos(rad)
            extra = extra_h_hautes if e["haute"] else 0.0
            if tronc and e["haute"]:
                # Le fût recouvre à peine la fin de la courbe, sans couture visible.
                x0, y0 = tronc.x_fin - 0.02 * hb_u * ux, -0.02 * hb_u * uy
                fut = tronc.FUT_PRINCIPAL * hb_u + extra
                d_br, xp, yp = _chemin_fleche_branche_d42(x0, y0, ux, uy, fut, tronc.largeur, hb_u)
            elif tronc:
                d_lat, xp, yp = tronc.laterale(br.angle_deg, e["y_raccord"], e["cote"])
            elif est_giratoire:
                x0 = cx + (r_ext_gir - 0.18 * hb_u) * ux
                y0 = cy + (r_ext_gir - 0.18 * hb_u) * uy
                larg_b = largeur_branche
            else:
                x0 = cx
                y0 = cy
                larg_b = 0.85 * hb_u if abs(br.angle_deg) < 5.0 else largeur_branche

            if not tronc:
                l_fut = float(e["l_fut"]) + extra
                d_br, xp, yp = _chemin_fleche_branche_d42(x0, y0, ux, uy, l_fut, larg_b, hb_u)
            diag_d.extend(d_lat if tronc and not e["haute"] else [d_br])
            min_x = min(min_x, xp - 1.1 * hb_u)
            max_x = max(max_x, xp + 1.1 * hb_u)
            min_y = min(min_y, yp - 1.1 * hb_u)
            max_y = max(max_y, yp + 1.1 * hb_u)

            bw, bh = float(e["bw"]), float(e["bh"])
            if not e["haute"] and e["cote"] < 0.0:
                align = "droite"
                bx = xp - 0.72 * hb_u - bw
                by = yp - bh / 2.0
            elif not e["haute"]:
                align = "gauche"
                bx = xp + 0.72 * hb_u
                by = yp - bh / 2.0
            elif deux_hautes and br.angle_deg < 0.0:
                align = "droite"
                bx = min(xp + 0.30 * hb_u, cx - 0.55 * hb_u) - bw
                by = yp - 0.70 * hb_u - bh
            elif deux_hautes and br.angle_deg > 0.0:
                align = "gauche"
                bx = max(xp - 0.30 * hb_u, cx + 0.55 * hb_u)
                by = yp - 0.70 * hb_u - bh
            else:
                align = "centre"
                bx = xp - bw / 2.0
                by = yp - 0.70 * hb_u - bh

            boites.append({"e": e, "bx": bx, "by": by, "bw": bw, "bh": bh, "align": align})
            min_x = min(min_x, bx)
            max_x = max(max_x, bx + bw)
            min_y = min(min_y, by)
            max_y = max(max_y, by + bh)

        return boites, diag_d, min_x, max_x, min_y, max_y

    # Rehausser automatiquement les branches hautes si elles s'approchent trop des blocs latéraux.
    boites, diag_d, min_x, max_x, min_y, max_y = placer_tout(0.0)
    hautes_b = [b for b in boites if b["e"]["haute"]]
    lat_b = [b for b in boites if not b["e"]["haute"]]
    if hautes_b and lat_b:
        y_bas_hautes = max(b["by"] + b["bh"] for b in hautes_b)
        y_haut_lat = min(b["by"] for b in lat_b)
        ecart = y_haut_lat - y_bas_hautes
        if ecart < 0.85 * hb_u:
            boites, diag_d, min_x, max_x, min_y, max_y = placer_tout(0.85 * hb_u - ecart + 0.30 * hb_u)

    for i, a in enumerate(boites):
        for b in boites[:i]:
            if (a["bx"] < b["bx"] + b["bw"] and b["bx"] < a["bx"] + a["bw"]
                    and a["by"] < b["by"] + b["bh"] and b["by"] < a["by"] + a["bh"]):  # fmt: skip
                raise ValueError(
                    f"{type_iisr} : les mentions des branches à {b['e']['br'].angle_deg:g}° et "
                    f"{a['e']['br'].angle_deg:g}° se chevauchent ; écarter les branches ou réduire les textes."
                )

    # Distance d'implantation en bas à gauche (L4-clair, IISR-1 art. 11 § E).
    d_dist, (dxmin, _, dxmax, _), _ = vectoriser_ligne("L4-clair", distance_m, hb_u)
    w_dist = dxmax - dxmin
    h_dist = hb_u

    # Espace minimal sous le diagramme pour le tronc d'entrée et la distance.
    y_entree_bas = max(max_y + 1.1 * hb_u, (r_ext_gir + 2.6 * hb_u) if est_giratoire else (3.4 * hb_u))
    if tronc:
        y_entree_bas = max(y_entree_bas, y_raccord_max + 2.2 * hb_u, tronc.y_debut + 1.1 * hb_u)
    # La distance est toujours encadrée dans l'angle bas gauche.
    w_enc = w_dist + 1.15 * hb_u
    h_enc = h_dist + 0.90 * hb_u
    if distance_a_droite:
        max_x = max(max_x, w_enc + 1.3 * hb_u)
    else:
        min_x = min(min_x, -w_enc - 1.3 * hb_u)
    h_zone_dist = h_enc + 0.70 * hb_u

    # Évite que la distance d'implantation ne colle sous la mention d'une branche gauche.
    cote_dist = 1.0 if distance_a_droite else -1.0
    blocs_gauche_bas = [b for b in boites if not b["e"]["haute"] and cote_dist * b["e"]["cote"] > 0.0]
    if blocs_gauche_bas:
        y_bas_gauche = max(float(b["by"]) + float(b["bh"]) for b in blocs_gauche_bas)
        y_entree_bas = max(y_entree_bas, y_bas_gauche + h_zone_dist)

    # Enveloppe finale du panneau (coords locales → translate pour que viewBox débute à 0,0).
    x_panel_min = min_x - marge_p - ep_listel
    x_panel_max = max_x + marge_p + ep_listel
    y_panel_min = min_y - marge_p - ep_listel
    y_panel_max = y_entree_bas + ep_listel

    if not ajuste:
        # Espace ajouté réparti à parts égales ; le tronc d'entrée descend jusqu'au nouveau bord.
        larg_nat = x_panel_max - x_panel_min
        haut_nat = y_panel_max - y_panel_min
        if dimensions:
            longueur, hauteur = dimensions(larg_nat / UNITES_PAR_MM_REEL, haut_nat / UNITES_PAR_MM_REEL)
            hauteurs = [hauteur]
        else:
            longueur, hauteurs = normaliser_panneaux(
                [haut_nat / UNITES_PAR_MM_REEL], lambda _: larg_nat / UNITES_PAR_MM_REEL
            )
        dx = (longueur * UNITES_PAR_MM_REEL - larg_nat) / 2.0
        dy = (hauteurs[0] * UNITES_PAR_MM_REEL - haut_nat) / 2.0
        x_panel_min -= dx
        x_panel_max += dx
        y_panel_min -= dy
        y_entree_bas += dy
        y_panel_max = y_entree_bas + ep_listel

    vw = x_panel_max - x_panel_min
    vh = y_panel_max - y_panel_min
    tx = -x_panel_min
    ty = -y_panel_min

    balises: list[str] = [
        f'  <path fill="{teinte}" stroke="{CONTOUR}" stroke-width="10" '
        f'd="{chemin_rect_arrondi(0.0, 0.0, vw, vh, r_ext_p)}" />',
        f'  <path fill="{BLANC}" stroke="none" '
        f'd="{chemin_rect_arrondi(ep_listel, ep_listel, vw - 2 * ep_listel, vh - 2 * ep_listel, r_int_p)}" />',
    ]

    # Diagramme noir (anneau + branches + tronc d'entrée jusqu'au bord intérieur bas).
    balises.append(f'  <g transform="translate({tx:.1f},{ty:.1f})">')
    if est_giratoire:
        balises.append(f'    <path fill="{teinte}" stroke="none" d="{_chemin_anneau_giratoire(cx, cy, r_int_gir, r_ext_gir)}" />')
        y_entree_haut = cy + r_ext_gir - 0.18 * hb_u
        w_entree = largeur_branche
    else:
        y_entree_haut = cy
        w_entree = 0.85 * hb_u if any(abs(b.angle_deg) < 5.0 for b in branches) else largeur_branche

    d_tronc = (
        f"M {cx - w_entree / 2:.1f},{y_entree_haut:.1f} "
        f"H {cx + w_entree / 2:.1f} V {y_entree_bas + 1.0:.1f} H {cx - w_entree / 2:.1f} Z"
    )
    if tronc:
        d_tronc = tronc.chemin(y_entree_bas + 1.0)
    balises.append(f'    <path fill="{teinte}" stroke="none" d="{d_tronc}" />')
    for d_br in diag_d:
        balises.append(f'    <path fill="{teinte}" stroke="none" d="{d_br}" />')
    balises.append("  </g>")

    # Blocs de mentions par branche.
    for b in boites:
        balises.extend(
            dessiner_pile_blocs_d42(
                b["e"]["infos"],
                hb_mm,
                float(b["bx"]) + tx,
                float(b["by"]) + ty,
                float(b["bw"]),
                str(b["align"]),
            )
        )

    # Distance d'implantation (bas gauche).
    ex = vw - ep_listel - w_enc if distance_a_droite else ep_listel
    ey = vh - ep_listel - h_enc
    ep_enc = 0.18 * hb_u
    if distance_a_droite:  # équerre haut et gauche
        equerre = (
            f"M {ex:.1f},{ey:.1f} H {ex + w_enc:.1f} V {ey + ep_enc:.1f} H {ex + ep_enc:.1f} "
            f"V {ey + h_enc:.1f} H {ex:.1f} Z"
        )
        x_vide = ex + ep_enc
    else:  # équerre haut et droite
        equerre = (
            f"M {ex:.1f},{ey:.1f} H {ex + w_enc:.1f} V {ey + h_enc:.1f} "
            f"H {ex + w_enc - ep_enc:.1f} V {ey + ep_enc:.1f} H {ex:.1f} Z"
        )
        x_vide = ex
    balises.append(f'  <path fill="{teinte}" stroke="none" d="{equerre}" />')
    dtx = x_vide + (w_enc - ep_enc - w_dist) / 2.0 - dxmin
    dty = ey + ep_enc + (h_enc - ep_enc + h_dist) / 2.0
    balises.append(f'  <path fill="{teinte}" stroke="none" transform="translate({dtx:.1f},{dty:.1f})" d="{d_dist}" />')

    larg_mm = vw / UNITES_PAR_MM_REEL
    haut_mm = vh / UNITES_PAR_MM_REEL
    svg = assembler_svg(larg_mm, haut_mm, balises)
    meta = {
        "type_iisr": type_iisr,
        "dimensions_reelles_mm": [round(larg_mm, 1), round(haut_mm, 1)],
        "polices": sorted(polices),
        "hb_mm": hb_mm,
        "distance_m": distance_m,
        "dimensions_panneaux_mm": dimensions_panneaux([(vw, vh)]),
    }
    if avec_velo:
        meta["hc_mm"] = sorted({hc_velo_mm, *(i["hc_mm"] for e in etats for i in e["infos"] if "hc_mm" in i)})
    return svg, meta
