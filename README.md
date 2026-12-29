<!--
SPDX-FileCopyrightText: 2026 Cédric COCHART
SPDX-License-Identifier: GPL-2.0-or-later
-->

# ressources-iisr

Ressources libres et vérifiées pour la signalisation routière française (IISR) : **835 signaux vectoriels SVG officiels du Cerema** nettoyés et classés, **polices libres Typoroute** (panneaux et marquage au sol), **textes réglementaires consolidés** et **tables de données JSON** prêtes pour le rendu réaliste (notamment l'intégration sur photos Panoramax 360°), la CAO ou la cartographie.

## Contenu du dépôt

| Dossier / fichier | Contenu | Volume | Licence |
|---|---|---|---|
| `signaux/` | 835 signaux SVG officiels du Cerema nettoyés (141 fonds blancs pleine page et 65 autres rectangles blancs de fond retirés ; 90 fichiers complétés de fonds absents et 165 fichiers corrigés (dessin, texte, cadre, découpe ou échelle), signalés dans le catalogue ; les planches `M3a1` à `M3b2` et `J6` sont séparées en un fichier par signal), couleurs d'origine conservées, textes entièrement vectorisés | 6,79 Mo (contre 15,40 Mo bruts, −55,9 %) | `Etalab-2.0` |
| `signaux-generes/` | 230 signaux, feux, signaux dynamiques, panonceaux, balises et idéogrammes SVG vectoriels générés (`AB3a-seul`, `B14_40/60/80`, `B33_40/60/80`, `M1_*`, `M2_*`, `M9k1`, `M9k2`, `M9l`, `M9z_*`, `EB10`/`EB20`, `J17`, idéogrammes `ID14d`, `ID14e`, `ID15a19`, `ID15a48`, `ID15f`, `ID16c`, `ID39`, signaux permanents `A9a`, `B1j`, `B56`, `B57`, `B58`, `B59`, `C20b`, `C65a`, `C65b`, `C65c`, `C117-B21b` à `C117-B21e`, `CE15g`, `CE15h`, `CE15i`, `CE15j`, `CE52`, `M6g`, `M6k1`, `M6k2`, `M11b1`, `M11b2`, `M11c1`, `M11d`, `M12b_droite`, sécurité routière `SR3b`, `SR3c1`, `SR3c2`, `SR3c3`, `SR51`, `SR52a`, `SR52b`, `SR53a`, `SR53b`, `SR53c`, feux `R1` et `R11v` à `R25` avec leurs variantes, signaux dynamiques `X` des panneaux à messages variables en points lumineux, `XK3`, `XK4` et `XD41` compris, nouveautés de l'arrêté du 6 novembre 2026 : `C118`, `C119`, `C24a_ex6`, `M4aa`, `SR54`, `SR55a` à `SR55c`, `XC118`, `XC119`, `XC24a_losange`, `XM4aa`, états du `KR44` vers la gauche et défilants), textes entièrement vectorisés | 228 SVG | Voir `LICENCES.md` |
| `marquage/` | 78 motifs vectoriels de marquage au sol (IISR 7e partie : 14 lignes longitudinales `T1`–`T4` / continue / mixte, flèches `B.1`/`B.2`/`B.3`, triangle `D.7`, lignes transversales, passage piétons, zébra et chevrons `C.3`, figurines vélo, piéton et zones apaisées `D.1`/`E.1`/`E.2`, « 50 » dans un ovale `E.3`, « 70 » de voie réservée `E.4`, `D.8`, `D.9`, losange `D.10` inscriptions vectorisées `7R`/`7U` et stationnement de l'art. 118-2 : fauteuil roulant, véhicule électrique, livraisons, places, lignes jaunes ; zigzag et damier de bus, surlargeur d'accotement ; marques décrites par le seul texte : voie de détresse, coussins, plateaux, point de repère, poste d'appel d'urgence, cycles), échelle réelle `1 unité SVG = 1 cm` | 78 SVG | `Etalab-2.0` / `SIL OFL 1.1` (voir `LICENCES.md`) |
| `supports/` | 7 profils SVG (vue de face, `1 unité SVG = 1 mm`) de supports d'accotement standards en acier galvanisé (`40×27`, `40×40`, `80×40`, `80×80`, `Ø48,3`, `Ø60,3`, `Ø76`) | 7 SVG | `GPL-2.0-or-later` |
| `direction/` | 168 panneaux directionnels, de localisation et touristiques vectoriels SVG (IISR 5e partie : cartouches `E41`–`E47`, `D21a`/`D21b` et ensembles, lieux-dits et fermes `D29a` et `D29b`, `D43`, `D42a`/`D42b`, signalisation avancée `D31d`/`D31e`/`D31f` et d'aire `D32a`/`D32b`, affectation de voie `Da31a` à `Da31f`, `Da32a` et `Da32b`, présignalisation `D41a` à `D41c` et `Da41a` à `Da41f`, village étape `D44` et `D45` (sortie numérotée ou route bidirectionnelle), aires `D46a` et `D46b`, péage `D47a` à `D47d`, aires de service `D48a` à `D48c`, avertissement `D51c` à `D52c` et `Da51b` à `Da52b`, confirmation `D61a`/`D61b`, `D62a` à `D62d`, `D63c` et `D63d`, fins d'itinéraire `D69a` et `D69b`, signalisation complémentaire `D71` à `D74b`, `D79a` et `D79b`, localisation `E31`, `E32`, `E33a`/`E33b`, `E34a` à `E34d`, `E36a` et `E36b`, œuvre d'art `E37a` et `E37b`, limite de gestion d'autoroute `E38`, État membre `E39`, repérage `E51`, `E52a` à `E54c` et `E57a` à `E57c`, agglomération `EB10` et `EB20`, information locale `Dc29` et `Dc43`, piétons `Dp1a`, `Dp1b`, `Dp2a`, `Dp2b`, `Dp29` et `Dp43`, itinéraires cyclables `Dv11`, `Dv12`, `Dv21a` à `Dv21c`, `Dv42a`, `Dv42b`, `Dv43a` à `Dv43d`, `Dv44` et `Dv61`, panneaux touristiques `H11` à `H13`, `H21` à `H24` et `H31` à `H33` ; la plaque de rue `E60`, de forme et de couleurs libres, n'est pas prise en charge), échelle 1:5 Cerema, textes vectorisés (`L1`, `L2`, `L4`, `L5`) | 160 SVG | `Etalab-2.0` / `SIL OFL 1.1` (voir `LICENCES.md`) |
| `polices/typoroute/` | 5 polices TrueType (`Typoroute2002-L1_100`, `L11`, `L12`, `Typoroute88-7R`, `7U`) + dessins `SVG` et `DXF` (commit `d608a3c993f6692312b1b87ecb71d3a4cff1be84`) | 10 fichiers | `SIL OFL 1.1` (`ttf/`) / `CC0-1.0` (`svg/`, `dxf/`) |
| `polices/provisoires-iisr/` | 4 polices TrueType provisoires : `L2`, `L4` (clair, foncé) et `L5` d'après les tracés des SVG du Cerema, complétés d'après l'Annexe I de l'IISR | 4 TTF + `LISEZMOI.md` | `Etalab-2.0` |
| `reglementation/arrete-1967/` | Arrêté du 24 novembre 1967 consolidé (06/11/2026), annexe panneaux (09/2025) et arrêtés modificatifs du 4 septembre 2025 (JO du 07/09/2025) et du 6 novembre 2026 (JO du 24/11/2026) | 4 PDF | `Etalab-2.0` |
| `reglementation/iisr/` | Les 9 parties consolidées de l'IISR (versions Cerema 2019–2025) | 9 PDF | `Etalab-2.0` |
| `donnees/` | Catalogues des SVG officiels/générés/marquage/supports/direction, dimensions & implantation IISR 1re partie, signalisation directionnelle IISR 5e partie, marquage au sol IISR 7e partie, matériaux (peinture vs thermocollé) & préréglages photo, supports & mâts, couleurs indicatives | 11 JSON | `GPL-2.0-or-later` |
| `outils/` | Scripts Python 3 pour télécharger, nettoyer, générer panneaux, direction, marquage et supports, générer les polices provisoires, recomposer les textes de `signaux/` et contrôler le dépôt | 9 scripts, 10 modules | `GPL-2.0-or-later` |
| `outils/direction_iisr/` | Code du générateur de direction, un module par sujet (textes, symboles, cartouches, `D21`, `D29`, `D31`, `D32`, `Da30`, `D41`, `D42`, `D43`, `D44`, `D48`, `D50`, `D60`, `D63`, `D70`, `Dc`, `Dp`, `Dv`, localisation, `E37`, `E50`, `EB`, `H`…) ; se lance par `outils/generer-direction.py` | 33 modules Python | `GPL-2.0-or-later` |
| `LICENCES.md` | Détail des licences et attributions par origine | — | `GPL-2.0-or-later` |

## Arborescence des signaux (`signaux/`)

| Catégorie | Dossier | Nb SVG |
|---|---|---:|
| Danger (`A`) | `signaux/danger/` | 30 |
| Intersections et priorité (`AB`) | `signaux/intersections-priorite/` | 9 |
| Prescription (`B`) : interdiction / fin / obligation / fin / zonale | `signaux/prescription/{interdiction,fin-interdiction,obligation,fin-obligation,prescription-zonale}/` | 47 / 10 / 20 / 9 / 22 |
| Indication (`C`) | `signaux/indication/` | 72 |
| Services (`CE`) | `signaux/services/` | 42 |
| Direction (`D`, `Da`, `Dc`, `Dp`, `Dv`) | `signaux/direction/{d,da,dc,dp,dv}/` | 53 / 20 / 8 / 4 / 22 |
| Localisation (`E`, `EB`) | `signaux/localisation/{e,eb}/` | 46 / 2 |
| Passages à niveau (`G`) | `signaux/passages-niveau/` | 10 |
| Balises (`J`) | `signaux/balises/` | 19 |
| Information (`H`) | `signaux/information/` | 11 |
| Sécurité routière (`SR`) | `signaux/securite-routiere/` | 14 |
| Signalisation temporaire (`AK`, `K`, `KC`, `KD`, `KM`, `KR`, `KX`) | `signaux/temporaire/{ak,k,kc,kd,km,kr,kx}/` | 10 / 13 / 3 / 44 / 5 / 11 / 1 |
| Panonceaux (`M1` à `M12`) | `signaux/panonceaux/m1/` … `m12/` | 129 |
| Idéogrammes (`ID`) | `signaux/ideogrammes/` | 108 |
| Symboles (`SC`, `SI`, `SU`/`SE`) | `signaux/symboles/{sc,si,su-se}/` | 17 / 15 / 9 |

## Notes pratiques pour le rendu réaliste

- **Échelle des SVG Cerema (1:5)** : les attributs `width` / `height` en `mm` sont généralement à l'échelle 1:5 de la gamme normale (`AB4.svg` = 160 mm → 800 mm ; disques `B` = 170 mm → 850 mm ; triangles `A` = 185,18 × 163,08 mm → côté nominal 1 000 mm). Les fichiers que le Cerema fournit à une autre échelle (1:10, 1:15 ou 1:20) et dont la cote est établie sont ramenés au 1:5 en changeant seulement `width` / `height` (table `ECHELLES` de `outils/corrections_signaux.py`, note au catalogue) : balises, panonceaux `M3` et quelques autres, `AB5`, `C14`, `C25a`, `C25b`, `SR3`, la plupart des signaux temporaires `K`, `KC` et `KD`, bornes et plaquettes `E52` à `E54`. Échelle non établie, fichiers laissés tels quels : `E51`, `E52b_ex1`, les panneaux dont les dimensions dépendent des inscriptions, les planches et dessins sans cote. Les gammes réglementaires et règles d'implantation figurent dans [`donnees/gammes-dimensions-iisr.json`](donnees/gammes-dimensions-iisr.json).
- **Couleurs** : les fichiers SVG conservent les couleurs d'origine du Cerema (ex. `#ff0000`, `#fefefe`, `#000000`). Pour l'incrustation sur photographie réelle, utiliser la table de correspondance indicative [`donnees/couleurs-signalisation.json`](donnees/couleurs-signalisation.json) afin d'éviter des rouges trop saturés ou des blancs écrêtés, et ajuster à l'éclairage de la scène.
- **Ensembles composés** : certains fichiers (ex. `AB3a.svg`) incluent déjà le panneau et son panonceau associé (`M9c`) dans le même SVG, toujours à l'échelle 1:5.
- **Doublon écarté** : le fichier `auou.svg` du dossier `Panneaux_A` du Cerema est une copie exacte de `A13a.svg` (« Endroit fréquenté par les enfants ») ; il n'est pas repris dans `signaux/` (table `DOUBLONS_IGNORES` de `outils/nettoyer-svg.py`).
- **Balises `<text>` et `<image>`** : aucun fichier de `signaux/` n'en contient plus, textes et images de l'original ayant été convertis en tracés, redessinés ou retirés.
- **Polices Typoroute** : les glyphes occupent 70 % de la hauteur nominale de la police ; pour obtenir une hauteur de lettre donnée `H`, composer en taille `H × 10 / 7` (détails dans [`polices/typoroute/README.md`](polices/typoroute/README.md)). Activer les fonctions OpenType `kern` et `calt` pour `Typoroute2002-L1_100`. Pour les inscriptions au sol (`Typoroute88-7R` hors agglo, `Typoroute88-7U` agglo), voir [`donnees/marquage-chaussees-iisr.json`](donnees/marquage-chaussees-iisr.json) ; l'anamorphose verticale (×3 / ×2) est déjà intégrée dans les fichiers TTF.
- **Marquage au sol — distinction peinture / thermocollé** : les 78 motifs de `marquage/` sont en vecteur blanc pur à l'échelle réelle (`1 unité SVG = 1 cm`, sens de circulation vers le haut). Le fichier [`donnees/materiaux-marquage.json`](donnees/materiaux-marquage.json) distingue les familles de produits (peinture ~0,3–0,6 mm, préfabriqué thermocollé ~3 mm, enduits à chaud/froid, bande collée à froid), leurs classes `NF EN 1436` et des préréglages indicatifs de rendu photo (masquage de la macrotexture d'enrobé, netteté de bordure, micro-ombre rasante 3 mm, mode d'usure). Les règles et pratiques de supports/mâts figurent dans [`donnees/supports-mats-iisr.json`](donnees/supports-mats-iisr.json).
- **Signalisation directionnelle (IISR 5e partie)** : les 168 SVG de `direction/` respectent l'échelle 1:5 Cerema (`20 unités SVG = 1 mm réel`, textes intégralement vectorisés). Les règles de hauteur de base `Hb`, hauteur de composition `Hc` (`Hb` sur fond clair, gamme supérieure sur fond foncé), affectation des polices (`L1`, `L2`, `L4`), cartouches `E41`–`E47` et ratios géométriques de référence (mesurés sur les SVG Cerema / usage `NF P 98-532`) sont documentés dans [`donnees/signalisation-directionnelle-iisr.json`](donnees/signalisation-directionnelle-iisr.json). Les `D31d` à `D31f` et `D41a` à `D41c` acceptent un registre jaune d'itinéraire « S » (`--itineraire-s 1`) ou « Bis » (`--bis`) ; les `D42` un encart cyclable `Dv44` sur une branche (fond `velo`) ; les `D48` des logotypes SVG et une mention de direction après le cartouche. Les mentions acceptent les symboles `{SC17}`, `{SU2}`, `{SU4}`, `{SU5}` (en début ou en fin) et les exposants (`S^T`). Les traits d'union voisins d'un article, d'une préposition ou d'une abréviation courante sont retirés (« ARNAY-LE-DUC » s'écrit « ARNAY LE DUC », IISR-5 art. 81-1). Les petits mots intérieurs (« ARNAY LE DUC ») sont réduits automatiquement ; pour un nom coupé sur deux lignes, les marquer (`MONTAGNY\n_LES_ BEAUNE`).

## Régénérer ou vérifier

Python 3 (bibliothèque standard uniquement) suffit :

```bash
# 1. Contrôler l'intégrité complète du dépôt (JSON, SVG, fonds blancs, SVG générés, marquage, supports, direction, SHA-256, PDF, polices, dessins coupés par le bord)
python3 outils/verifier-depot.py

# 2. (Optionnel) Retélécharger les SVG bruts du Cerema puis relancer le nettoyage
python3 outils/telecharger-cerema-svg.py --sortie brut/cerema-svg
# (nécessite fontTools pour recomposer les textes)
python3 outils/nettoyer-svg.py --entree brut/cerema-svg --sortie signaux --catalogue donnees/catalogue-signaux.json

# 3. Re-nettoyer les SVG déjà classés sur place (détourage des fonds blancs parasites)
python3 outils/nettoyer-svg.py --en-place

# 4. Générer des panneaux ou panonceaux paramétriques (nécessite fontTools ; libharfbuzz-bin recommandé)
python3 outils/generer-panneau.py lot-defaut
python3 outils/generer-panneau.py b14 80 -o B14_80.svg
python3 outils/generer-panneau.py b33 80 -o B33_80.svg
python3 outils/generer-panneau.py m1 "150 m" -o M1_150m.svg
python3 outils/generer-panneau.py m2 "500 m" -o M2_500m.svg
python3 outils/generer-panneau.py m9z "CÉDEZ LE\nPASSAGE" -o M9z.svg
python3 outils/generer-panneau.py eb10 "DIJON" -o EB10_DIJON.svg
python3 outils/generer-panneau.py eb20 "DIJON" -o EB20_DIJON.svg
python3 outils/generer-panneau.py ab3a-seul -o AB3a-seul.svg

# 5. Générer les motifs de marquage au sol (IISR 7e partie) et les profils de supports
/usr/bin/python3 outils/generer-marquage.py lot
/usr/bin/python3 outils/generer-marquage.py ligne --type T1 --u-cm 5 --mult-u 2 --periodes 2 -o T1_u5.svg
/usr/bin/python3 outils/generer-marquage.py ligne --type mixte-T3 --u-cm 6 --mult-u 2 --periodes 3 -o mixte_T3.svg
/usr/bin/python3 outils/generer-marquage.py fleche --type B2-droit --autoroute -o B2_autoroute.svg
/usr/bin/python3 outils/generer-marquage.py fleche --type B2-droite --aspect thermocolle -o apercu_B2.svg
/usr/bin/python3 outils/generer-marquage.py inscription --texte "STOP" --police 7R --hauteur-m 4 -o STOP_7R.svg
python3 outils/generer-supports.py

# 6. Générer des panneaux directionnels (IISR 5e partie : cartouches E41–E47, D21, D29, D31, D32, Da31, Da32, D41, Da41, D42, D43, D44 à D48, D51, D52, Da51, Da52, D61, D62, D63, D69, D71 à D74, D79, E31 à E34, E36, E37, E38, E39, E51 à E57, EB10, EB20, Dc29, Dc43, Dp1, Dp2, Dp29, Dp43, Dv11 à Dv61, H11 à H13, H21 à H24, H31 à H33)
/usr/bin/python3 outils/generer-direction.py lot
/usr/bin/python3 outils/generer-direction.py cartouche "D 974" --hc 100 -o E43_D974.svg
/usr/bin/python3 outils/generer-direction.py d21 --sens droite --hb 100 --cartouche "D 974" \
    --lame "vert:CHALON S/ SAÔNE:52\nBEAUNE:22" --lame "blanc:NUITS S^T GEORGES:6" -o D21_D974.svg
/usr/bin/python3 outils/generer-direction.py d43 --hb 100 --cartouche "D 974" \
    --registre "vert:haut:DIJON" --registre "blanc:droite:NUITS S^T GEORGES\n~zone artisanale" -o D43.svg
/usr/bin/python3 outils/generer-direction.py d42b --hb 100 --distance "150 m" \
    --branche="-90:blanc:[D 970] AUTUN" --branche "0:vert:[D 974] DIJON" \
    --branche "90:bleu:~A 31 {SC17}" -o D42b.svg
/usr/bin/python3 outils/generer-direction.py d31d --sortie-numero 1 \
    --registre "blanc:NUITS S^T GEORGES" -o D31d.svg
/usr/bin/python3 outils/generer-direction.py d32b "aire de\nGevrey Chambertin" -o D32b.svg
/usr/bin/python3 outils/generer-direction.py da31c --cartouche "A 31" \
    --registre "bleu:NANCY\nDIJON" --fleches 2 -o Da31c.svg
/usr/bin/python3 outils/generer-direction.py d41b --encart "D 974" --distance "800 m" \
    --registre "vert:LANGRES" --registre "blanc:NORGES LA VILLE" -o D41b.svg
/usr/bin/python3 outils/generer-direction.py da41c --cartouche "A 31" --distance "500 m" \
    --registre "bleu:NANCY\nDIJON" --fleches 2 -o Da41c.svg
/usr/bin/python3 outils/generer-direction.py d44 "POUILLY EN AUXOIS" --sortie-numero 24 --distance "1500 m" \
    --ce CE16 --ce CE17 --ce CE3a -o D44.svg
/usr/bin/python3 outils/generer-direction.py d48b --ligne "2 km|1|2" --ligne "30 km|1|2|A 6" --ligne "33 km|1|2|A 31" -o D48b.svg
# Registre jaune « S » ou « Bis », encart vélo sur une branche, logotypes et direction sur un D48
/usr/bin/python3 outils/generer-direction.py d31f --registre "bleu:NANCY" --itineraire-s 1 -o D31f_S.svg
/usr/bin/python3 outils/generer-direction.py d41b --distance "800 m" --registre "vert:LANGRES" --bis "TROYES\nPARIS" -o D41b_Bis.svg
/usr/bin/python3 outils/generer-direction.py d42a --branche "0:vert:BEAUNE" --branche="-90:blanc:NOLAY" \
    --branche="-90:velo:~Voie des Vignes" -o D42a_velo.svg
/usr/bin/python3 outils/generer-direction.py d48c --ligne "49 km|1|2|A 7|LYON|logo.svg" -o D48c.svg
/usr/bin/python3 outils/generer-direction.py d51c --sortie-numero 1 --distance "2000 m" -o D51c.svg
/usr/bin/python3 outils/generer-direction.py d52b --distance "2000 m" --principale-route "D 974" --principale "vert:LANGRES" \
    --branche-route "A 31" --branche "bleu:NANCY" -o D52b.svg
/usr/bin/python3 outils/generer-direction.py d61a --hb 100 --cartouche "D 974" \
    --registre "vert:BEAUNE:38" --registre "blanc:NUITS S^T GEORGES:22" -o D61a.svg
/usr/bin/python3 outils/generer-direction.py d62c --cartouche "E 17" --cartouche "A 31" \
    --registre "bleu:DIJON" --registre "bleu:NUITS S^T GEORGES" --fleches 2 -o D62c.svg
/usr/bin/python3 outils/generer-direction.py d63c --sortie-numero 1 --distance 12 --registre "blanc:NUITS S^T GEORGES" -o D63c.svg
/usr/bin/python3 outils/generer-direction.py d63d --encart "A 31" --distance 8 --registre "bleu:NANCY" --registre "bleu:DIJON" -o D63d.svg
/usr/bin/python3 outils/generer-direction.py d69b --registre "vert:DIJON:17" -o D69b.svg
/usr/bin/python3 outils/generer-direction.py d72 "DIJON" --sortie-numero 2 --sortie-numero 3 -o D72.svg
/usr/bin/python3 outils/generer-direction.py d74a --encart "A 6" --encart "A 31" --distance "3000 m" -o D74a.svg
/usr/bin/python3 outils/generer-direction.py d79b --bis "TROYES\nPARIS" --suivre "vert:MONTBARD" -o D79b.svg
/usr/bin/python3 outils/generer-direction.py e31 "mont Afrique\n~~altitude 600 m" -o E31.svg
/usr/bin/python3 outils/generer-direction.py e31 "Clos\nde Vougeot" --symbole ID16a -o E31_ID16a.svg
/usr/bin/python3 outils/generer-direction.py e32 "La Saône" -o E32.svg
/usr/bin/python3 outils/generer-direction.py e33a "PARC NATUREL RÉGIONAL\n_DU_ MORVAN" --ideogramme ID15a22 -o E33a.svg
/usr/bin/python3 outils/generer-direction.py e34d "aire de\nGevrey-Chambertin" --cartouche "A 31" -o E34d.svg
# Logotype facultatif : fournir son propre fichier SVG (aucun logotype de collectivité dans le dépôt)
/usr/bin/python3 outils/generer-direction.py e36a "département\nde la Côte d'Or" --logo logo.svg -o E36a.svg
# EB : nom en orthographe officielle, traits d'union compris
/usr/bin/python3 outils/generer-direction.py eb10 "GAMAY" --commune "de SAINT-AUBIN" --cartouche "D 906" -o EB10.svg
/usr/bin/python3 outils/generer-direction.py eb20 "NUITS-SAINT-GEORGES" --cartouche "D 974" -o EB20.svg
# Les panneaux D, E et EB prennent leurs dimensions dans le tableau de l'IISR (1re partie, art. 5-3 § 2) ;
# --ajuste garde les dimensions exactes de la composition
/usr/bin/python3 outils/generer-direction.py e31 "combe Lavaux" --ajuste -o E31_ajuste.svg
/usr/bin/python3 outils/generer-direction.py cartouche "{SU4} rocade de Dijon" -o E46.svg
/usr/bin/python3 outils/generer-direction.py e37a "L'Ours blanc" --metier sculpteur --auteur "François Pompon" -o E37a.svg
/usr/bin/python3 outils/generer-direction.py e39 -o E39.svg
# Bornes et plaquettes E50 : borne de 350 × 650 mm (500 × 650 avec --autoroute), plaquettes de 350 et 250 mm, E51 de 300 mm par défaut (formats des fabricants, l'IISR ne les fixe pas), --largeur en mm
/usr/bin/python3 outils/generer-direction.py e51 --pr 58,5 -o E51.svg
/usr/bin/python3 outils/generer-direction.py e52a --route A31 --pr 14 --autoroute -o E52a.svg
/usr/bin/python3 outils/generer-direction.py e53b --route D971 --pr 13 --altitude 450 --cote -o E53b.svg
/usr/bin/python3 outils/generer-direction.py dc29 --panneau "droite:mairie" \
    --panneau "gauche:gîte des Vignes|ID18" -o Dc29.svg
/usr/bin/python3 outils/generer-direction.py dp43 --fond "brun foncé" \
    --panneau "droite:gare|temps=12 min" -o Dp43.svg
/usr/bin/python3 outils/generer-direction.py dp2a --distance 100 -o Dp2a.svg
```

Le script de nettoyage vérifie, fichier par fichier, que le nombre de primitives graphiques visibles n'évolue que des retraits et ajouts déclarés : un fond blanc pleine page retiré sur 141 fichiers, 65 autres rectangles blancs de fond, déclarés explicitement, retirés sur 57 fichiers, et 106 fonds absents de l'original Cerema ajoutés sur 90 fichiers (101 blancs et 5 supports gris, `id="complement-…"`, champ `complete_hors_cerema` du catalogue).

Les autres corrections sont déclarées dans `outils/corrections_signaux.py` et signalées par le champ `corrige_hors_cerema` : cotes, légendes et débris retirés, cadres ajustés, dessins défectueux repris (`CE29`, `ID21b`, `J7`, `J15b`, `K14`, `K16`, `KD22a`) et textes convertis en tracés. Aucun fichier de `signaux/` ne contient plus de `<text>`. Quand la police d'origine manquait, les textes ont été recomposés avec Typoroute `L1` ou les polices provisoires `L2`/`L4`/`L5` du dépôt : leur tracé est proche de l'original, sans être identique.

## Avertissement

Les textes réglementaires consolidés fournis dans `reglementation/` ont une valeur documentaire uniquement ; seuls les textes publiés au Journal officiel (Légifrance) font juridiquement foi. Les correspondances colorimétriques de `donnees/couleurs-signalisation.json`, les préréglages de rendu photo de `donnees/materiaux-marquage.json` et les pratiques de marché de `donnees/supports-mats-iisr.json` sont indicatifs et ne constituent pas des spécifications réglementaires.
