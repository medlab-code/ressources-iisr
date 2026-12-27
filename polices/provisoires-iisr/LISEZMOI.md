<!--
SPDX-FileCopyrightText: 2026 Cédric COCHART
SPDX-License-Identifier: GPL-2.0-or-later
-->

# Polices provisoires IISR 2002 (`L2`, `L4`, `L5`)

> **Statut : modèles provisoires non officiels** tracés d'après les SVG du Cerema et, pour les caractères absents de ces fichiers, les planches officielles de l'Annexe I de l'IISR (1re partie), en attendant la publication éventuelle de `L2`, `L4` et `L5` dans la collection [Typoroute](../typoroute/README.md).
> Conformément à la clause *Reserved Font Name* de la licence SIL OFL 1.1 de Typoroute, ces fichiers **n'utilisent pas** le nom « Typoroute ».

## Provenance et licence

- **Document source** : [`reglementation/iisr/iisr-1-generalites-2025-09-04.pdf`](../../reglementation/iisr/iisr-1-generalites-2025-09-04.pdf) (IISR 1re partie — Généralités, version consolidée du 4 septembre 2025, SHA-256 `57bf32725ecfde11f584c9302d0008b4160ad187a38f32df6827fc0ef82a86fc`).
- **`L2`, `L4` et `L5`** : tracés vectoriels des signaux officiels du Cerema de [`signaux/`](../../signaux/), courbes conservées, mis à l'échelle (capitale = 1433) d'après la ligne de base et la hauteur des lettres de la même ligne de texte. La table des fichiers et des `<path>` repris est dans [`outils/glyphes_cerema.py`](../../outils/glyphes_cerema.py) (`GLYPHES_CEREMA`, `ACCENTS_CEREMA`) ; les tracés ajoutés par ce dépôt (id `correction…` ou `complement…`) ne sont jamais repris. Les planches (pages 42 à 45) ne servent plus que de modèle pour les caractères construits.
- **Licence** : Licence Ouverte 2.0 (`Etalab-2.0`) — dérivé des signaux et planches officiels du Cerema / DSR / DGITM.
- **Script reproductible** : [`outils/extraire-polices-annexe.py`](../../outils/extraire-polices-annexe.py).

## Fichiers générés

Toutes les polices reprennent la convention de hauteur de [`Typoroute2002-L1_100.ttf`](../typoroute/ttf/Typoroute2002-L1_100.ttf) : `unitsPerEm = 2048`, `sCapHeight = 1433` (70 % exact de la hauteur nominale). Pour obtenir une hauteur de capitale réelle `H`, composer en taille `H × 10 / 7`.

| Fichier | Usage IISR (1re partie, art. 11) | Glyphes (Unicode) | Inclinaison | `xHeight / capH` | Épaisseur fût `H` / `capH` | Taille |
|---|---|---:|---:|---:|---:|---:|
| `IISR2002-L2-provisoire.ttf` | Majuscules droites sur fond foncé (vert, bleu, `B29`…) | 69 (68) | `0,00°` | — | `0,160` | 16 Ko |
| `IISR2002-L4-clair-provisoire.ttf` | Italique sur fond clair (`Dc`, mentions secondaires `D`/`EB`, `H31`–`H33`, `C14`…) | 109 (108) | `10,50°` | `0,704` | `0,170` | 20 Ko |
| `IISR2002-L4-fonce-provisoire.ttf` | Italique sur fond foncé (aires, péages, mentions secondaires sur bleu/vert/noir) | 109 (108) | `10,50°` | `0,704` | `0,170` | 20 Ko |
| `IISR2002-L5-provisoire.ttf` | Droite avec minuscules (`H10`, `H20`, `E36`…) | 120 (116) | `0,00°` | `0,731` | `0,164` | 17 Ko |

Les deux `L4` ont les mêmes contours ; seules les approches diffèrent. Le fût `L4` est mesuré horizontalement sur la lettre penchée.

### Origine des caractères

| Police | Tracés Cerema | Caractères construits |
|---|---|---|
| `L2` | `A`–`I`, `L`–`Q`, `S`–`Z`, `1`, `3`–`9`, `-`, `.`, `’` | `0`, `2`, `J`, `K`, `R`, `Æ`, `Œ`, `,`, `€`, `S/`, `/S`, `h i k m n t` (`h`, `i`, `m`, `n` : minuscules Cerema de la `L4` redressées) |
| `L4` | `A`–`I`, `L`–`P`, `R`, `T`, `U`, `0`–`4`, `6`, `8`, `9`, `a c d e g h k l m n o p q r s t u v x y z`, `Œ`, `-` | `K`, `Q`, `S`, `V`, `W`, `X`, `Y`, `Z`, `J`, `5`, `7`, `Æ`, `æ`, `b`, `f`, `i`, `j`, `w`, `œ`, `.`, `,`, `’`, `(`, `)`, `€`, `S/`, `/S` |
| `L5` | `A`, `B`, `D`, `F`, `L`–`N`, `P`, `R`, `S`, `a`–`e`, `g`–`i`, `l`–`v`, `y`, `z`, `-`, `’` | `C`, `E`, `G`–`K`, `O`, `Q`, `T`–`Z`, `f`, `j`, `k`, `w`, `x`, `Æ`, `æ`, `Œ`, `œ`, **tous les chiffres**, les ordinaux, `. , : ; ( ) / « » €`, `S/`, `/S` |

- **Construits** : contours droits et courbes lisses, cotés sur la planche (chasses `L4` × 1,2 ; `L5` sans correction) ou assemblés à partir de lettres Cerema (`0` d'après `O`, `J` `L2` d'après `U`, `b` = `q` retourné, `Q`, `œ`). `J` et `f` `L4` existent dans les SVG sous forme de polygones : mêmes cotes, crosses redessinées en courbes. Les autres caractères construits sont absents des SVG, ou n'y sont qu'en gras (`X`, `Z` de la `L4`).
- **Lettres accentuées** : toujours lettre de base + accent. Accents grave, aigu, circonflexe et point du `i` (tréma `L4`) repris des SVG ; tréma `L2` et `L5`, et cédille, construits (cédille `L2`/`L4` cotée sur le `Ç` de `D31E.svg` ; celle de la `L5`, détachée de la lettre, sur la planche). Sur les capitales `L5`, les accents sont aplatis comme sur la planche. Toutes les lettres accentuées du français sont disponibles (majuscules seules en `L2`). `Æ` et `æ`, absents des SVG et des planches, sont composés à partir de `A`/`E` et de `a`/`e`.
- **Lettres redessinées** d'après leur tracé Cerema : `2`, `R` (`L2`), `5`, `7` (`L4`), pour supprimer facettes et bords penchés ; `S`, `V` (`L4`), trop gras.
- **Alignement `L4`** : bords presque horizontaux remis à l'horizontale ; chiffres ramenés à des hauteurs communes.
- **Hauteurs communes** : sommets plats sur la capitale (`1433`), la hauteur d'`x` (`1020` en `L2` et `L4`, `1050` en `L5`) ou la hampe (`1433` ; `1574` en `L5`) ; sommets ronds 17 unités au-dessus.
- **Débord unique** (`L2`, `L4`, `L5`) : le bas de tous les caractères ronds est ramené à 12 unités sous la ligne de base (0,8 % de la capitale). Il variait de +3 à −30 dans les SVG.
- **Ordinaux `L5`** (« 1er », « 1ère », « 2ème ») : fonction OpenType `ordn` (`ᵉ`, `ʳ` et `ᵐ` sont aussi accessibles directement). Ils partagent une même ligne de base, avec le haut de l'accent au niveau du haut des capitales, comme le « 1ère » de `H32.svg`.

Les apostrophes droites (`'`) et tirets demi-cadratin (`–`) sont aliasés respectivement vers `’` (U+2019) et `-` (U+002D). Les symboles `s/` et `s/s` sont conservés dans les polices sous les noms de glyphes internes `sur_symbol` et `sous_symbol`.

## Vérification de cohérence avec les fabricants français

Les 4 polices ont été comparées aux catalogues publics de fabricants français (**Signaux Girod**, chapitre *Signalisation directionnelle*, et **BFC Signaux**, catalogue 2025, pp. 38–39 — non copiés dans ce dépôt car sous droits d'auteur).

### Validation du référentiel `L1` (contrôle témoin)

| Lettre (`largeur / capH`) | `M` | `E` | `N` | `T` | `I` | `R` |
|---|---:|---:|---:|---:|---:|---:|
| `Typoroute2002-L1_100.ttf` | `0,933` | `0,625` | `0,680` | `0,625` | `0,195` | `0,690` |
| Signaux Girod `EB10` (p. 19, 400 dpi) | `0,917` | `0,617` | `0,667` | `0,617` | `0,183` | `0,683` |

Écart moyen ≈ 1,5 % : cela valide la mesure directe sur les catalogues Signaux Girod. *(Remarque : dans le PDF de l'IISR 1re partie, la planche `L1` p. 41 présente aussi une compression horizontale : `H = 0,534` contre `0,680` dans Typoroute.)*

### Chasses de `L2` et `L4`

Les planches des pages 42 à 44 sont **comprimées horizontalement** d'environ 1,2 par rapport aux tracés Cerema : ceux-ci sont repris tels quels, sans facteur de correction.

| Lettre `L2` (`largeur / capH`) | `A` | `E` | `H` | `I` | `M` | `N` | `O` | `S` | `T` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `IISR2002-L2-provisoire.ttf` | `0,681` | `0,520` | `0,600` | `0,161` | `0,824` | `0,589` | `0,651` | `0,660` | `0,536` |
| Signaux Girod `D41b/D41c/D43` (moy.) | `0,662` | `0,504` | `0,596` | `0,154` | `0,801` | `0,581` | `0,634` | `0,614` | `0,521` |

- **`L2` fût `H`** : `0,160 × capH`, contre `0,190` pour `L1` Typoroute.
- **`L4`** (largeurs redressées) : `R = 0,673`, `a = 0,531`, `o = 0,560` contre Signaux Girod `D29a` : `R = 0,673`, `a = 0,509`, `o = 0,509`.
- **`L4` inclinaison** : `10,5°`, médiane des fûts des tracés Cerema (`10,1°` à `10,9°` d'un fichier à l'autre ; la planche de l'IISR n'indiquait que `8,9°`).
- **`L5` proportions** : `u = 0,654`, `v = 0,751`, `a = 0,652`, `n = 0,665`, `t = 0,525` contre Signaux Girod `H13` (*Vouvant*) : `u = 0,661`, `v = 0,742`, `a = 0,613`, `n = 0,661`, `t = 0,516` (écart de 1 à 2 %, sauf `a` : 6 %).
- **Affectation des caractères** : conforme à l'IISR (1re partie, art. 11 § B) et au tableau récapitulatif de BFC Signaux (catalogue 2025, p. 39), à une réserve près : BFC mentionne `L2` sur fond jaune temporaire, alors que l'IISR impose `L1` sur tout fond clair (blanc et jaune).

### Approches

**`L2`** : approches et crénage de la `L1`, élargis de 20 unités de chaque côté. C'est l'espacement courant des textes `L2` du Cerema (119 lignes comparées : la moitié suit cette valeur à quelques unités près, les autres sont resserrées d'un panneau à l'autre). Une capitale accentuée a les approches et le crénage de sa lettre de base.

**`L4` et `L5`** :
Les blancs à gauche et à droite de chaque lettre sont relevés sur les textes d'origine du Cerema (126 lignes pour la `L4`, 21 pour la `L5`), puis arrondis dans [`outils/approches_cerema.py`](../../outils/approches_cerema.py). La `L4` est redressée avant la mesure, sinon l'inclinaison fausse l'encombrement des lettres hautes. Un accent plus large que sa lettre (`î`, `ï`) garde un blanc minimal de 45 unités. Les lettres absentes ou trop rares dans ces textes reprennent les valeurs de lettres de même forme. L'interlettrage varie beaucoup d'un panneau du Cerema à l'autre : le niveau général retenu conserve la largeur moyenne des textes des versions précédentes de ces polices.

## Limites connues

- Les tracés Cerema viennent de fichiers différents : la mise à l'échelle de chaque lettre dépend des lettres voisines, avec de petits écarts d'épaisseur des traits. En `L4`, les fûts du `M` et du `N` sont environ 15 % plus fins que ceux du `H`, et le `l` un peu plus épais que le `i` : la planche officielle (p. 43) montre les mêmes écarts, ils sont donc conservés. Les hauteurs, elles, sont unifiées.
- `L5` : `à`, `â`, `é`, `ê` et `ô` sont recomposés comme les autres lettres accentuées.
- Les caractères construits ne sont pas des tracés officiels. En `L5`, aucun chiffre n'existe dans les SVG du Cerema : ils sont dessinés d'après la planche, un JPEG (`170 × 143` ppi). Ces polices servent aux **simulations visuelles sur photo** (Panoramax 360°), **pas** à la fabrication réglementaire de vrais panneaux.
- Tables d'espacement et de crénage non officielles (voir « Approches » ci-dessus).

## Régénération

```bash
# Prérequis (Debian/Ubuntu) : python3-fonttools, libharfbuzz-bin
/usr/bin/python3 outils/extraire-polices-annexe.py
# Puis les SVG composés avec ces polices, et le contrôle (caractères, pieds et sommets) :
/usr/bin/python3 outils/recomposer-textes-signaux.py
/usr/bin/python3 outils/generer-direction.py lot
/usr/bin/python3 outils/verifier-depot.py
```
