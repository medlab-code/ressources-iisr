#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Génère 4 polices TrueType provisoires (L2, L4 clair, L4 foncé, L5).

Sources :
    - tracés vectoriels des SVG du Cerema de `signaux/` ;
    - caractères absents de ces fichiers, construits d'après les planches de
      l'Annexe I de l'IISR (module `glyphes_cerema.py`).

Sorties (sans utiliser le nom réservé « Typoroute ») :
    polices/provisoires-iisr/IISR2002-L2-provisoire.ttf
    polices/provisoires-iisr/IISR2002-L4-clair-provisoire.ttf
    polices/provisoires-iisr/IISR2002-L4-fonce-provisoire.ttf
    polices/provisoires-iisr/IISR2002-L5-provisoire.ttf

Dépendances :
    - Python 3 avec `fontTools` (`/usr/bin/python3` si installé via apt)
    - `hb-shape` (paquet `libharfbuzz-bin`), pour le crénage de la L1 repris par la L2

Usage :
    /usr/bin/python3 outils/extraire-polices-annexe.py
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import subprocess
import unicodedata

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.areaPen import AreaPen
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.cu2quPen import Cu2QuPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import _k_e_r_n

import approches_cerema
import glyphes_cerema

RACINE = Path(__file__).resolve().parent.parent
POLICE_L1 = RACINE / "polices" / "typoroute" / "ttf" / "Typoroute2002-L1_100.ttf"
DOSSIER_SORTIE = RACINE / "polices" / "provisoires-iisr"

UPM = 2048
CAP_HEIGHT = 1433
ASCENDER_TYPO = 1638
DESCENDER_TYPO = -410
WIN_ASCENT = 1850
WIN_DESCENT = 550
LINE_GAP = 184
HAUTEUR_PIVOT = 515
BLANC_ACCENT = 45
ELARGISSEMENT_L2 = 20


def vers_glyphe_tt(rec: RecordingPen, dx: float = 0.0, dy: float = 0.0) -> object:
    """Convertit un `RecordingPen` (contours cubiques Y-up) en glyphe TrueType."""
    tt_pen = TTGlyphPen(None)
    # Les contours extérieurs sont antihoraires en Y-up ;
    # TrueType exige des contours extérieurs horaires (reverse_direction=True).
    c2q = Cu2QuPen(tt_pen, max_err=2.5, reverse_direction=True)
    if dx != 0.0 or dy != 0.0:
        tr = TransformPen(c2q, (1, 0, 0, 1, dx, dy))
        rec.replay(tr)
    else:
        rec.replay(c2q)
    return tt_pen.glyph()


def _nom_glyphe(nom: str) -> str:
    if nom == " ":
        return "space"
    if nom == "_sur":
        return "sur_symbol"
    if nom == "_sous":
        return "sous_symbol"
    if nom.endswith(".ordn"):
        return _nom_glyphe(nom.removesuffix(".ordn")) + ".ordn"
    if len(nom) == 1:
        cp = ord(nom)
        if ("A" <= nom <= "Z") or ("a" <= nom <= "z"):
            return nom
        return f"uni{cp:04X}"
    return nom


def _table_l1() -> tuple[dict[str, tuple[int, int]], dict[tuple[str, str], int]]:
    """Lit les approches (lsb, rsb) et la table de crénage effective de Typoroute L1."""
    font = TTFont(str(POLICE_L1))
    cmap = font.getBestCmap()
    hmtx = font["hmtx"]
    gs = font.getGlyphSet()
    marges: dict[str, tuple[int, int]] = {}
    nom_vers_char: dict[str, str] = {}
    for cp, gn in cmap.items():
        ch = chr(cp)
        nom_vers_char[gn] = ch
        adv, lsb = hmtx[gn]
        bp = BoundsPen(gs)
        gs[gn].draw(bp)
        if bp.bounds:
            rsb = int(round(adv - bp.bounds[2]))
            marges[ch] = (int(round(lsb)), rsb)
        else:
            marges[ch] = (0, int(round(adv)))

    kern_pairs: dict[tuple[str, str], int] = {}
    # Récupérer les paires directement via hb-shape sur les majuscules courantes (couvre GPOS kern).
    import shutil
    hb = shutil.which("hb-shape")
    if hb:
        chars = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-’.,/"
        base_adv: dict[str, int] = {}
        for ch in chars:
            gn = cmap.get(ord(ch))
            if gn:
                base_adv[ch] = hmtx[gn][0]
        # Tester les paires les plus utiles en signalisation
        lignes = [f"{a}{b}" for a in chars for b in chars]
        proc = subprocess.run(
            [hb, "--features=+kern,+calt", "--output-format=json", str(POLICE_L1)],
            input="\n".join(lignes),
            capture_output=True,
            text=True,
            check=True,
        )
        # hb-shape renvoie une ligne JSON par ligne d'entrée
        for paire, out_line in zip(lignes, proc.stdout.splitlines()):
            a, b = paire[0], paire[1]
            if a not in base_adv or b not in base_adv:
                continue
            items = json.loads(out_line)
            if len(items) == 2:
                diff = int(round(items[0]["ax"] - base_adv[a]))
                if abs(diff) >= 15:
                    kern_pairs[(a, b)] = diff
    return marges, kern_pairs


def _construire_kern_table(
    paires: dict[tuple[str, str], int],
    ordre_glyphes: list[str],
    char_vers_glyphe: dict[str, str],
) -> object:
    """Construit une table TrueType `kern` format 0 compatible FreeType / HarfBuzz / PIL."""
    table_sub = _k_e_r_n.KernTable_format_0()
    table_sub.coverage = 1  # horizontal kerning
    table_sub.format = 0
    kt: dict[tuple[str, str], int] = {}
    set_g = set(ordre_glyphes)
    for (a, b), val in paires.items():
        ga = char_vers_glyphe.get(a)
        gb = char_vers_glyphe.get(b)
        if ga and gb and ga in set_g and gb in set_g and val != 0:
            kt[(ga, gb)] = int(round(val))
    table_sub.kernTable = kt
    kern_tbl = _k_e_r_n.table__k_e_r_n()
    kern_tbl.version = 0
    kern_tbl.kernTables = [table_sub]
    return kern_tbl


def _lettre_de_base(car: str) -> str:
    """« é » → « e » : une lettre accentuée a les approches de sa lettre de base."""
    return unicodedata.normalize("NFD", car)[0]


def _bornes_corps(rec: RecordingPen, pente: float, entier: bool = False) -> tuple[float, float]:
    """Abscisses extrêmes de la lettre redressée ; sans accent, point ni cédille détachée, sauf si `entier`."""
    contours: list[RecordingPen] = []
    for op, args in rec.value:
        if op == "moveTo":
            contours.append(RecordingPen())
        contours[-1].value.append((op, args))
    bornes = []
    for contour in contours:
        bp = BoundsPen(None)
        contour.replay(TransformPen(bp, (1, 0, -pente, 1, 0, 0)))
        bornes.append(bp.bounds)
    corps = [b for b in bornes if entier or (b[1] < 1000 and b[3] > 0)] or bornes
    return min(b[0] for b in corps), max(b[2] for b in corps)


def generer_police(
    mode: str,
    nom_fichier: str,
    nom_famille: str,
    nom_style: str,
    marges_l1: dict[str, tuple[int, int]],
    kern_l1: dict[tuple[str, str], int],
) -> dict:
    """Construit une police TrueType complète à partir des tracés de `glyphes_cerema`."""
    recs: dict[str, RecordingPen] = {}
    bornes: dict[str, tuple[float, float, float, float]] = {}
    base = mode.split("_")[0]
    angle_deg = glyphes_cerema.INCLINAISON_L4 if base == "L4" else 0.0
    for nom, rec in glyphes_cerema.glyphes(base).items():
        bp = BoundsPen(None)
        rec.replay(bp)
        recs[nom] = rec
        bornes[nom] = bp.bounds

    # Normaliser la position x et calculer les approches (lsb, rsb).
    ordre_glyphes: list[str] = [".notdef", "space"]
    glyphes_tt: dict[str, object] = {}
    metriques_hmtx: dict[str, tuple[int, int]] = {}
    cmap: dict[int, str] = {ord(" "): "space"}
    char_vers_glyphe: dict[str, str] = {" ": "space"}

    # Glyphe .notdef simple (rectangle creux)
    notdef_pen = TTGlyphPen(None)
    notdef_pen.moveTo((100, 0))
    notdef_pen.lineTo((100, 1433))
    notdef_pen.lineTo((900, 1433))
    notdef_pen.lineTo((900, 0))
    notdef_pen.closePath()
    notdef_pen.moveTo((220, 120))
    notdef_pen.lineTo((780, 120))
    notdef_pen.lineTo((780, 1313))
    notdef_pen.lineTo((220, 1313))
    notdef_pen.closePath()
    glyphes_tt[".notdef"] = notdef_pen.glyph()
    metriques_hmtx[".notdef"] = (1000, 100)

    # Espace : légèrement plus large sur L2 (fond foncé) et aéré sur L4/L5
    glyphes_tt["space"] = TTGlyphPen(None).glyph()
    if mode == "L2":
        metriques_hmtx["space"] = (840, 0)
    elif mode == "L4_fonce":
        metriques_hmtx["space"] = (720, 0)
    else:
        metriques_hmtx["space"] = (650, 0)

    # Approches par mode (en unités de police, UPM = 2048)
    for nom, rec in sorted(recs.items(), key=lambda kv: (kv[0].startswith("_"), kv[0])):
        gname = _nom_glyphe(nom)
        bb = bornes[nom]
        if bb == (0.0, 0.0, 0.0, 0.0):
            continue
        x0, y0, x1, y1 = bb
        largeur = x1 - x0
        if mode == "L2":
            # Approches de la L1 élargies : espacement courant des textes L2 du Cerema.
            lettres = {"Œ": "OE", "Æ": "AE"}.get(nom, _lettre_de_base(nom))
            if nom.isupper():
                lsb = marges_l1[lettres[0]][0] + ELARGISSEMENT_L2
                rsb = marges_l1[lettres[-1]][1] + ELARGISSEMENT_L2
                if nom not in lettres:  # « Î », « Ï » : l'accent garde un blanc
                    corps0, corps1 = _bornes_corps(rec, 0.0)
                    lsb = max(lsb + x0 - corps0, BLANC_ACCENT)
                    rsb = max(rsb + corps1 - x1, BLANC_ACCENT)
            elif nom in ("’", ".", ",", "-"):
                lsb, rsb = 110, 110
            elif nom.islower():
                lsb, rsb = 120, 120
            else:
                lsb, rsb = 200, 200
        elif nom in ("_sur", "_sous") or nom.endswith(".ordn"):
            lsb = rsb = 35 if nom.endswith(".ordn") else 95
        else:  # L4 et L5 : approches relevées sur les panneaux du Cerema
            pente = math.tan(math.radians(angle_deg))
            corps0, corps1 = _bornes_corps(rec, pente)
            gauche, droite = approches_cerema.APPROCHES[base][_lettre_de_base(nom)]
            complement = approches_cerema.COMPLEMENT[mode]
            if nom != _lettre_de_base(nom):  # « î », « Ï » : l'accent plus large que le fût garde un blanc
                total0, total1 = _bornes_corps(rec, pente, entier=True)
                gauche = max(gauche, corps0 - total0 + BLANC_ACCENT)
                droite = max(droite, total1 - corps1 + BLANC_ACCENT)
            # La lettre penchée pivote à mi-hauteur d'x, pour rester centrée dans sa chasse.
            lsb = gauche + complement + x0 - corps0 - pente * HAUTEUR_PIVOT
            rsb = droite + complement + corps1 + pente * HAUTEUR_PIVOT - x1

        # Recaler le glyphe horizontalement à `lsb`
        dx = lsb - x0
        g_tt = vers_glyphe_tt(rec, dx=dx, dy=0.0)
        adv = int(round(lsb + largeur + rsb))
        glyphes_tt[gname] = g_tt
        metriques_hmtx[gname] = (adv, int(round(lsb)))
        ordre_glyphes.append(gname)
        if len(nom) == 1:
            cmap[ord(nom)] = gname
            char_vers_glyphe[nom] = gname
            # Alias courants : apostrophe droite et tiret demi-cadratin
            if nom == "’":
                cmap[ord("'")] = gname
                char_vers_glyphe["'"] = gname
            elif nom == "-":
                cmap[ord("–")] = gname
                char_vers_glyphe["–"] = gname

    for exposant, nom in (("ᵉ", "e.ordn"), ("ʳ", "r.ordn"), ("ᵐ", "m.ordn")):
        if nom in glyphes_tt:
            cmap[ord(exposant)] = nom

    # Vérifier le sens de parcours sur 'O' (extérieur = aire négative en TrueType).
    # Si positif, rebâtir tous les glyphes sans inversion.
    if "O" in glyphes_tt:
        g_o = glyphes_tt["O"]
        # Calculer l'aire signée du contour 0 de O
        ap = AreaPen(None)
        if g_o.numberOfContours > 0:
            fin0 = g_o.endPtsOfContours[0]
            coords = g_o.coordinates[: fin0 + 1]
            # Aire shoelace du polygone de contrôle
            aire = 0.0
            n = len(coords)
            for k in range(n):
                x_a, y_a = coords[k]
                x_b, y_b = coords[(k + 1) % n]
                aire += x_a * y_b - x_b * y_a
            if aire > 0:
                # Inverser tous les glyphes générés si jamais l'orientation était à l'envers
                raise RuntimeError(f"{mode} : orientation contour 'O' inattendue (aire={aire:.1f} > 0)")

    # Table de crénage
    paires_kern: dict[tuple[str, str], int] = {}
    if mode == "L2":
        paires_kern.update(kern_l1)
        # Une capitale accentuée est crénée comme sa lettre de base
        accentuees = [c for c in recs if len(c) == 1 and c != _lettre_de_base(c)]
        for a in [*"ABCDEFGHIJKLMNOPQRSTUVWXYZ-’", *accentuees]:
            for b in [*"ABCDEFGHIJKLMNOPQRSTUVWXYZ-’", *accentuees]:
                valeur = kern_l1.get((_lettre_de_base(a), _lettre_de_base(b)))
                if valeur:
                    paires_kern[(a, b)] = valeur
        # Replier vers les apostrophes droites également
        for (a, b), val in list(kern_l1.items()):
            if a == "’":
                paires_kern[("'", b)] = val
            if b == "’":
                paires_kern[(a, "'")] = val
    else:
        base_kern = {
            ("A", "V"): -110, ("V", "A"): -110, ("A", "W"): -80, ("W", "A"): -80,
            ("A", "T"): -90, ("T", "A"): -90, ("A", "Y"): -100, ("Y", "A"): -100,
            ("L", "T"): -95, ("L", "V"): -100, ("L", "W"): -75, ("L", "Y"): -100,
            ("L", "’"): -85, ("D", "’"): -40, ("P", "A"): -75, ("F", "A"): -75,
            ("T", "a"): -70, ("T", "e"): -70, ("T", "o"): -75, ("T", "u"): -55, ("T", "r"): -55,
            ("V", "a"): -75, ("V", "e"): -75, ("V", "o"): -80, ("V", "u"): -55,
            ("W", "a"): -55, ("W", "e"): -55, ("W", "o"): -60,
            ("Y", "a"): -75, ("Y", "e"): -75, ("Y", "o"): -80,
            ("P", "a"): -50, ("P", "e"): -45, ("P", "o"): -45,
            ("F", "a"): -55, ("F", "e"): -50, ("F", "o"): -55,
            ("d", "’"): -35, ("l", "’"): -35, ("’", "A"): -65, ("’", "a"): -40,
            ("’", "E"): -25, ("’", "O"): -30, ("’", "o"): -25,
            ("k", "m"): -20,
        }
        # Crénage réduit de moitié : les approches des lettres obliques sont déjà faibles.
        paires_kern.update({paire: valeur // 2 for paire, valeur in base_kern.items()})

    # Construire le TTF via FontBuilder
    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(ordre_glyphes)
    fb.setupCharacterMap(cmap)
    fb.setupGlyf(glyphes_tt)
    fb.setupHorizontalMetrics(metriques_hmtx)
    fb.setupHorizontalHeader(ascent=WIN_ASCENT, descent=-WIN_DESCENT, lineGap=LINE_GAP)
    source = "tracé d'après les SVG du Cerema et l'Annexe I de l'IISR (Etalab-2.0)"
    version = "Version 0.2 (modèle provisoire d'après les tracés Cerema)"
    fb.setupNameTable(
        {
            "familyName": nom_famille,
            "styleName": nom_style,
            "uniqueFontIdentifier": f"ressources-iisr:{nom_fichier}:0.1",
            "fullName": f"{nom_famille} {nom_style}".strip(),
            "version": version,
            "psName": nom_fichier.replace(".ttf", ""),
            "copyright": f"Modèle provisoire {source} — ressources-iisr",
            "licenseDescription": "Licence Ouverte 2.0 (Etalab-2.0) — modèle provisoire non officiel.",
        }
    )
    fb.setupOS2(
        sTypoAscender=ASCENDER_TYPO,
        sTypoDescender=DESCENDER_TYPO,
        sTypoLineGap=LINE_GAP,
        usWinAscent=WIN_ASCENT,
        usWinDescent=WIN_DESCENT,
        sCapHeight=CAP_HEIGHT,
        sxHeight=int(round(bornes["x"][3])) if "x" in bornes else 1010,
        fsSelection=(1 << 0) if angle_deg > 0.5 else (1 << 6),
    )
    fb.setupPost(italicAngle=-round(angle_deg, 2))
    fb.font["head"].macStyle = (1 << 1) if angle_deg > 0.5 else 0
    fb.font["kern"] = _construire_kern_table(paires_kern, ordre_glyphes, char_vers_glyphe)

    ordinaux = [g for g in ordre_glyphes if g.endswith(".ordn")]
    if ordinaux:  # « 1er », « 1ère », « 2ème » : fonction OpenType `ordn`
        regles = "lookup mentions { sub uni00E8 r e by ere.ordn; sub uni00E8 m e by eme.ordn; } mentions; "
        regles += "lookup lettres { " + " ".join(
            f"sub {g.removesuffix('.ordn')} by {g};" for g in ordinaux if g not in ("ere.ordn", "eme.ordn")
        ) + " } lettres;"
        addOpenTypeFeaturesFromString(
            fb.font,
            "languagesystem DFLT dflt; languagesystem latn dflt; "
            f"feature ordn {{ {regles} }} ordn;",
        )

    # Désactiver les tables inutiles qui cassent certains parseurs, puis sauver
    DOSSIER_SORTIE.mkdir(parents=True, exist_ok=True)
    sortie = DOSSIER_SORTIE / nom_fichier
    fb.save(str(sortie))

    # Calculer des métriques de contrôle utiles
    x_h = bornes["x"][3] if "x" in bornes else None
    epaisseur_H = _mesurer_epaisseur_fut_H(recs.get("H"))
    return {
        "mode": mode,
        "fichier": f"polices/provisoires-iisr/{nom_fichier}",
        "glyphes_total": len(ordre_glyphes),
        "inclinaison_deg": round(angle_deg, 2),
        "x_height_ratio": round(x_h / CAP_HEIGHT, 3) if x_h else None,
        "epaisseur_fut_H_ratio": round(epaisseur_H / CAP_HEIGHT, 3) if epaisseur_H else None,
        "taille_octets": sortie.stat().st_size,
    }


def _mesurer_epaisseur_fut_H(rec_h: RecordingPen | None) -> float | None:
    """Estime l'épaisseur relative du fût vertical gauche de `H` à mi-hauteur."""
    if rec_h is None:
        return None
    # Échantillonner les intersections horizontales à y = CAP_HEIGHT * 0.25 (sous la barre)
    # via la méthode des segments.
    y_test = CAP_HEIGHT * 0.25
    segments: list[tuple[tuple[float, float], tuple[float, float]]] = []
    courant: tuple[float, float] | None = None
    debut: tuple[float, float] | None = None
    for op, args in rec_h.value:
        if op == "moveTo":
            courant = args[0]
            debut = args[0]
        elif op == "lineTo" and courant is not None:
            segments.append((courant, args[0]))
            courant = args[0]
        elif op == "curveTo" and courant is not None:
            p0, p1, p2, p3 = courant, args[0], args[1], args[2]
            prev = p0
            for k in range(1, 9):
                t = k / 8.0
                mt = 1.0 - t
                px = mt**3 * p0[0] + 3 * mt**2 * t * p1[0] + 3 * mt * t**2 * p2[0] + t**3 * p3[0]
                py = mt**3 * p0[1] + 3 * mt**2 * t * p1[1] + 3 * mt * t**2 * p2[1] + t**3 * p3[1]
                segments.append((prev, (px, py)))
                prev = (px, py)
            courant = p3
        elif op == "closePath" and courant is not None and debut is not None:
            segments.append((courant, debut))
            courant = debut
    xs: list[float] = []
    for (x1, y1), (x2, y2) in segments:
        if (y1 <= y_test < y2) or (y2 <= y_test < y1):
            t = (y_test - y1) / (y2 - y1)
            xs.append(x1 + t * (x2 - x1))
    xs.sort()
    if len(xs) >= 4:
        return 0.5 * ((xs[1] - xs[0]) + (xs[3] - xs[2]))
    return None


def main() -> None:
    parser = argparse.ArgumentParser(description="Génère les 4 polices TTF provisoires (L2, L4 clair, L4 foncé, L5).")
    parser.add_argument("--rapport", type=Path, help="Chemin optionnel d'un rapport JSON.")
    args = parser.parse_args()

    marges_l1, kern_l1 = _table_l1()
    specs = [
        ("L2", "IISR2002-L2-provisoire.ttf", "IISR2002 L2 Provisoire", "Regular"),
        ("L4_clair", "IISR2002-L4-clair-provisoire.ttf", "IISR2002 L4 Clair Provisoire", "Italic"),
        ("L4_fonce", "IISR2002-L4-fonce-provisoire.ttf", "IISR2002 L4 Fonce Provisoire", "Italic"),
        ("L5", "IISR2002-L5-provisoire.ttf", "IISR2002 L5 Provisoire", "Regular"),
    ]
    rapport: list[dict] = []
    for mode, nom_fichier, famille, style in specs:
        info = generer_police(mode, nom_fichier, famille, style, marges_l1, kern_l1)
        rapport.append(info)
        print(
            f"[OK] {info['fichier']} : {info['glyphes_total']} glyphes, "
            f"inclinaison={info['inclinaison_deg']}°, "
            f"fut_H={info['epaisseur_fut_H_ratio']}, xH={info['x_height_ratio']}, "
            f"{info['taille_octets'] // 1024} Ko"
        )
    if args.rapport:
        args.rapport.write_text(json.dumps(rapport, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
