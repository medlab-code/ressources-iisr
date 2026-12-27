<!--
SPDX-FileCopyrightText: 2026 Cédric COCHART
SPDX-License-Identifier: GPL-2.0-or-later
-->

# Polices provisoires IISR 2002 (`L2`, `L4`, `L5`)

> **Statut : modèles provisoires non officiels** extraits des planches officielles de l'Annexe I de l'IISR (1re partie), en attendant la publication éventuelle de `L2`, `L4` et `L5` dans la collection [Typoroute](../typoroute/README.md).
> Conformément à la clause *Reserved Font Name* de la licence SIL OFL 1.1 de Typoroute, ces fichiers **n'utilisent pas** le nom « Typoroute ».

## Provenance et licence

- **Document source** : [`reglementation/iisr/iisr-1-generalites-2025-09-04.pdf`](../../reglementation/iisr/iisr-1-generalites-2025-09-04.pdf) (IISR 1re partie — Généralités, version consolidée du 4 septembre 2025, SHA-256 `57bf32725ecfde11f584c9302d0008b4160ad187a38f32df6827fc0ef82a86fc`).
- **Planches vectorisées** : Annexe I — Caractères, pages 42 (`L2`), 43 (`L4` fond clair), 44 (`L4` fond foncé) et 45 (`L5`).
- **Pipeline vectoriel (angles nets sans crénelage)** : extraction des planches en **niveaux de gris continus** (préservation de l'anti-crénelage source, halo dilaté de 2 px par attribution au glyphe le plus proche) → `mkbitmap -n -s 3 -t 0.50` (**sans flou** `-b` pour préserver les angles droits) → `potrace -b svg -a 0.60 -O 0.50 -t 6` → `Cu2QuPen(max_err=2.5)` → assemblage TrueType (`fontTools`).
- **Licence** : Licence Ouverte 2.0 (`Etalab-2.0`) — dérivé des planches officielles du Cerema / DSR / DGITM.
- **Script reproductible** : [`outils/extraire-polices-annexe.py`](../../outils/extraire-polices-annexe.py).

## Fichiers générés

Toutes les polices reprennent la convention de hauteur de [`Typoroute2002-L1_100.ttf`](../typoroute/ttf/Typoroute2002-L1_100.ttf) : `unitsPerEm = 2048`, `sCapHeight = 1433` (70 % exact de la hauteur nominale). Pour obtenir une hauteur de capitale réelle `H`, composer en taille `H × 10 / 7`.

| Fichier | Usage IISR (1re partie, art. 11) | Glyphes (Unicode) | Inclinaison | `xHeight / capH` | Épaisseur fût `H` / `capH` | Glyphes composés (absents des planches) | Taille |
|---|---|---:|---:|---:|---:|---|---:|
| `IISR2002-L2-provisoire.ttf` | Majuscules droites sur fond foncé (vert, bleu, `B29`…) | 68 (67) | `0,00°` | — | `0,157` | `Ù`, `Û`, `Ü`, `Ÿ` | 26 Ko |
| `IISR2002-L4-clair-provisoire.ttf` | Italique sur fond clair (`Dc`, mentions secondaires `D`/`EB`, `H31`–`H33`, `C14`…) | 107 (106) | `8,88°` | `0,707` | `0,144` | `Ù`, `Û`, `Ü`, `Ÿ`, `ù`, `û`, `ü`, `ÿ` | 40 Ko |
| `IISR2002-L4-fonce-provisoire.ttf` | Italique sur fond foncé (aires, péages, mentions secondaires sur bleu/vert/noir) | 107 (106) | `8,65°` | `0,699` | `0,147` | `Ù`, `Û`, `Ü`, `Ÿ`, `ù`, `û`, `ü`, `ÿ` | 41 Ko |
| `IISR2002-L5-provisoire.ttf` | Droite avec minuscules (`H10`, `H20`, `E36`…) | 112 (111) | `0,00°` | `0,722` | `0,171` | `À`, `Ä`, `Ù`, `Û`, `Ü`, `Ÿ`, `ä`, `ÿ` | 38 Ko |

Les glyphes composés assemblent une lettre et un accent des planches officielles : toutes les lettres accentuées du français sont disponibles (majuscules seules en `L2`). Les ligatures `Æ` et `æ` manquent.

Les apostrophes droites (`'`) et tirets demi-cadratin (`–`) sont aliasés respectivement vers `’` (U+2019) et `-` (U+002D). Les symboles `s/` et `s/s` sont conservés dans les polices sous les noms de glyphes internes `sur_symbol` et `sous_symbol`.

## Vérification de cohérence avec le Cerema et les fabricants français

Les 4 polices ont été comparées aux SVG vectoriels officiels du Cerema déjà présents dans le dépôt et aux catalogues publics de fabricants français (**Signaux Girod**, chapitre *Signalisation directionnelle*, et **BFC Signaux**, catalogue 2025, pp. 38–39 — non copiés dans ce dépôt car sous droits d'auteur).

### Validation du référentiel `L1` (contrôle témoin)

| Lettre (`largeur / capH`) | `M` | `E` | `N` | `T` | `I` | `R` |
|---|---:|---:|---:|---:|---:|---:|
| `Typoroute2002-L1_100.ttf` | `0,933` | `0,625` | `0,680` | `0,625` | `0,195` | `0,690` |
| Signaux Girod `EB10` (p. 19, 400 dpi) | `0,917` | `0,617` | `0,667` | `0,617` | `0,183` | `0,683` |

Écart moyen ≈ 1,5 % : cela valide la mesure directe sur les catalogues Signaux Girod. *(Remarque : dans le PDF de l'IISR 1re partie, la planche `L1` p. 41 présente aussi une compression horizontale : `H = 0,534` contre `0,680` dans Typoroute.)*

### Correction horizontale appliquée à `L2` (`×1,19`)

La planche `L2` brute de l'Annexe I (PDF p. 42) est **compressée horizontalement** : `H = 0,488`, `O = 0,525`, `A = 0,551`, `M = 0,678`.
Comparée aux panneaux `D41b`, `D41c` et `D43` de Signaux Girod (400 dpi), la médiane des rapports `Girod / PDF p. 42` vaut **`1,19`** (plage `1,13`–`1,22` sur `A`, `E`, `H`, `I`, `M`, `N`, `O`, `S`, `T`). Une fois le facteur `1,19` appliqué :

| Lettre (`largeur / capH`) | `A` | `E` | `H` | `I` | `M` | `N` | `O` | `S` | `T` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `IISR2002-L2-provisoire.ttf` (`×1,19`) | `0,664` | `0,514` | `0,584` | `0,161` | `0,800` | `0,585` | `0,624` | `0,629` | `0,525` |
| Signaux Girod `D41b/D41c/D43` (moy.) | `0,662` | `0,504` | `0,596` | `0,154` | `0,801` | `0,581` | `0,634` | `0,614` | `0,521` |

- **Épaisseur de fût `H`** : `0,157 × capH` pour `L2` corrigé, contre `0,190 × capH` pour `L1` Typoroute (fût plus fin cohérent avec le halo du blanc rétroréfléchissant sur fond vert/bleu).

### `L4` (fond clair et fond foncé) et `L5`

- **`L4` proportions** : la planche officielle n'est pas compressée (`L4 clair` : `R = 0,655`, `a = 0,483`, `o = 0,483` contre Signaux Girod `D29a` : `R = 0,673`, `a = 0,509`, `o = 0,509`).
- **`L4` inclinaison** : `8,88°` (`L4 clair`) et `8,65°` (`L4 foncé`) mesurés sur la planche officielle, contre `10,21°`–`10,59°` sur les SVG vectoriels du Cerema (`H31.svg`, `Dc29_ex1.svg`, `D42A.svg`) — soit environ `1,5°` de moins.
- **`L5` proportions** : `u = 0,643`, `v = 0,708`, `a = 0,648`, `n = 0,666`, `t = 0,529` contre Signaux Girod `H13` (*Vouvant*) : `u = 0,661`, `v = 0,742`, `a = 0,613`, `n = 0,661`, `t = 0,516` (écart typique de 2 à 3 %).
- **Affectation des caractères** : conforme à l'IISR (1re partie, art. 11 § B) et au tableau récapitulatif de BFC Signaux (catalogue 2025, p. 39), à une réserve près : BFC mentionne `L2` sur fond jaune temporaire, alors que l'IISR impose `L1` sur tout fond clair (blanc et jaune).

## Limites connues

- Vectorisation automatique à partir d'images matricielles de 48 à 61 px de hauteur capitale (`L5` issue d'un JPEG à 170 × 143 ppi) : adaptée aux **simulations visuelles sur photo** (Panoramax 360°), **pas** à la fabrication réglementaire de vrais panneaux.
- Tables d'espacement et de crénage non officielles (`L2` hérite des approches/paires relatives de `L1` légèrement élargies ; `L4` et `L5` utilisent des approches proportionnelles et des paires usuelles).
- `L4` présente une inclinaison légèrement plus faible (~`1,5°`) que les SVG Cerema.
- Les ordinaux de la planche `L5` (`e`, `er`, `ère`, `ème`) ne sont pas inclus dans la table Unicode.

## Régénération

```bash
# Prérequis (Debian/Ubuntu) : poppler-utils, potrace (fournit aussi mkbitmap), python3-pil, python3-fonttools, libharfbuzz-bin
/usr/bin/python3 outils/extraire-polices-annexe.py
```
