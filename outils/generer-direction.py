#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Génère des panneaux de signalisation directionnelle français (IISR 5e partie) en SVG pur.

Familles prises en charge :
- Cartouches d'identification de route `E41` à `E47` (rocade `E46` : « {SU4} » ou « {SU4} rocade »)
- Panneaux de position à pointe de flèche `D21a` (avec distance) et `D21b` (sans distance),
  en lame simple ou en ensemble aligné avec cartouche(s) `E40`
- Panneaux de signalisation avancée `D31d`, `D31e` et `D31f`
- Panneaux de signalisation avancée d'aire `D32a` (route) et `D32b` (autoroute)
- Panneaux d'affectation de voie `Da31a` à `Da31f`, `Da32a` (aire sur route) et `Da32b` (aire sur autoroute)
- Panneaux de présignalisation `D41a` à `D41c` et de présignalisation d'affectation de voie `Da41a` à `Da41f`
- Signalisation d'un village étape `D44` et `D45`, présignalisation d'aire annexe `D46a` et `D46b`, péage
  `D47a` à `D47d`, avec panneaux `CE` insérés
- Présignalisation des aires de service `D48a` à `D48c` (logotypes SVG facultatifs, carrés blancs sinon)
- Panneaux de position de lieux-dits et fermes `D29a` (avec distance) et `D29b` (sans distance)
- Panneaux d'avertissement `D51c`, `D51cr`, `D51d`, `D51dr`, `D52a` à `D52c`, et avec affectation de voies
  `Da51b`, `Da51br`, `Da52a`, `Da52b`
- Panneaux de présignalisation courante `D43` (registres superposés et flèches normalisées)
- Panneaux de confirmation `D61a`/`D61b` (avec distances) et `D62a` à `D62d` (sans distance,
  flèches d'affectation de voies pour `D62c` et `D62d`)
- Confirmation de la prochaine sortie `D63c` et de la prochaine bifurcation `D63d`, fins d'itinéraire
  `D69a` (« S ») et `D69b` (« Bis »)
- Signalisation complémentaire `D71` à `D73`, `D74a`, `D74b`, `D79a` et `D79b`
- Panneaux de localisation `E31` (lieu traversé), `E32` (cours d'eau), `E33a` (parc ou espace
  protégé), `E33b` (commune d'un parc), `E34a` à `E34d` (entrée et sortie d'une aire), `E36a`
  (département) et `E36b` (région) ; `E35` est l'ancien nom des `E34c` et `E34d`
- Limite de gestion d'une autoroute `E38` (deux registres, case au logotype du gestionnaire)
- Panneaux d'œuvre d'art `E37a` (œuvre et auteur) et `E37b` (auteur), entrée dans un État membre `E39`
- Plaquette de repérage `E51`, bornes `E52a`, `E52b`, `E53a`, `E53b`, `E54a`, `E54b`, `E57a`, `E57b` et
  plaquettes `E52c`, `E53c`, `E54c`, `E57c`
- Entrée et sortie d'agglomération `EB10` et `EB20`, avec cartouche et mention de la commune
- Ensembles d'information locale `Dc29` (position) et `Dc43` (présignalisation), et jalonnement des piétons
  `Dp29` et `Dp43` : 1 à 6 panneaux, avec idéogrammes, étoiles (Dc) ou temps (Dp)
- Jalonnement piétonnier des postes d'appel d'urgence `Dp1a`, `Dp1b` et des issues de secours `Dp2a`, `Dp2b`
- Panneaux de présignalisation diagrammatique `D42a` (carrefour plan) et `D42b` (giratoire)
- Itinéraires cyclables : identification `Dv11` et `Dv12`, position `Dv21a` à `Dv21c`, présignalisation
  `Dv42a`, `Dv42b`, `Dv43a` à `Dv43d` et encart `Dv44`, confirmation `Dv61`
- Panneaux touristiques : animation `H11` à `H13`, itinéraires `H21` à `H24`, patrimoine culturel `H31` à `H33`

La plaque de rue `E60` n'est pas prise en charge : sa forme et ses couleurs sont libres (IISR-5, art. 99-6).

Toutes les mentions sont composées avec `Typoroute2002-L1_100.ttf` (fonds clairs) et les
polices provisoires IISR (`L2`, `L4` clair/foncé, `L5`), puis entièrement vectorisées en `<path>`
(zéro `<text>`). Échelle physique identique aux SVG officiels du Cerema : 1:5
(`20 unités SVG = 1 mm réel`, `1 mm SVG = 5 mm réels`).

Les panneaux D, E et EB prennent les dimensions du tableau de l'IISR (1re partie, art. 5-3 § 2) : textes,
flèches, listels et cartouches gardent leur taille et l'espace en plus entoure le contenu (`--ajuste` pour
garder les dimensions exactes de la composition). Les cartouches E40 seuls ne sont pas concernés.

Bornes et plaquettes `E50` : l'IISR ne fixe aucune dimension ; les valeurs par défaut sont celles des modèles
du Cerema au 1:5 (face de borne et plaquette de 175 mm, plaquette carrée de 125 mm, `E51` de 528 × 256 mm) et
`--largeur` (mm réels, largeur de la face ou de la plaquette) met tout à l'échelle. `--cote` ajoute la vue de
côté, qui porte alors le PR ; `--rocade-sens interieur|exterieur` écrit « INTÉRIEUR » ou « EXTÉRIEUR » (et
donne une plaquette carrée) ; `--rocade` ajoute l'élément `SU4`. `--altitude` est obligatoire sur les variantes
`b` et refusée ailleurs. `E37` : le texte ne fixe pas la police (L5, celle des modèles) ; Hc est la gamme
supérieure à Hb (l'exception de l'art. 99-1 ne vise que `E31` et `E32`), Hb = 40 mm par défaut.

Registre bleu `--aire "aire de …"` des `Da41a` à `Da41f` : sous les autres mentions, au-dessus de la dénomination et
des flèches (place choisie par le dépôt, l'IISR ne la fixe pas).
Registre jaune des `D31d` à `D31f` et `D41a` à `D41c` (sous les mentions, au-dessus de l'aire) :
`--itineraire-s 1` (symbole `SU1` seul, sans mention, IISR-5 art. 82) ou `--bis "MENTION1\nMENTION2"` (symbole
`SU2` et 1 à 4 mentions sans distance), pas les deux. Les registres de mentions restent obligatoires.

Encart cyclable `Dv44` sur `D42a` et `D42b` : `--branche "0:velo:~Voie des Vignes"` (1 ou 2 mentions), en plus d'un
autre bloc au même angle ; il est placé en dessous (IISR-5, art. 91-5). `--hc-velo` : 40 mm par défaut, 50 au plus,
sans dépasser Hb. Sans listel (arrêté, art. 5-6, modèle `Dv44.svg`) ; `--listel-velo` ajoute un listel vert fin,
l'art. 5-3 parlant d'encarts « blancs à listel vert pour les itinéraires cyclables » (les deux textes se
contredisent).

`D48` : `--ligne "distance|carburant|restauration|cartouche|direction|logos"`, les trois derniers champs
facultatifs (« 30 km|1|2|A 7|LYON|a.svg,b.svg »). `direction` : mention à droite du cartouche (refusée sans
cartouche). `logos` : SVG en tracés vectoriels, séparés par des virgules, placés dans les carrés, carburant d'abord.

Panneaux `D29` : un `--panneau "droite:mention|2,5"` (`D29a`) ou `"gauche:mention"` (`D29b`) par panneau, 1 à 4 de
mêmes dimensions ; une seconde mention suit un `\\n`. Italique L4-clair par défaut, comme l'annexe 8 ; avec
`--capitales`, les mentions sans `~` sont en capitales L1. `--hb` : 62,5 (défaut, 120 mm de haut), 100 ou 125
(250 mm de haut, comme avec deux mentions, qui ne tiennent qu'en 62,5).

`E38` : premier registre de 1 à 3 lignes, puis le texte du second. Italique L4 (IISR 1re partie, art. 11), même
si l'annexe 23 le dessine en caractères droits ; Hc de la gamme supérieure à Hb (100 mm par défaut). `--logo` :
SVG du gestionnaire en tracés vectoriels ; sans lui la case reste un carré blanc, `--sans-case` la supprime.

Panneaux `Dc` et `Dp` : un `--panneau` par mention, dans l'ordre d'empilement, au format
`"direction:mention|ID1a|fond=violet|etoiles=3|temps=10 min|non-accessible"`. Seuls la direction (`droite`,
`gauche` ; en plus `haut`, `haut-droite`, `haut-gauche` sur les `43`) et la mention sont obligatoires. Fond :
nom (violet, gris bleu, magenta, vert gris, vert pâle, rose, moutarde, taupe, bleu foncé, brun foncé) ou
`#rrggbb`, hors couleurs de la signalisation de direction. Sur les `Dp`, `ID34a` (ou `ID34b` avec
`non-accessible`) est ajouté d'office et `temps=` peut s'écrire `distance=`.

Panneaux `Dv` : tout est vert sur fond blanc ; `--hc` vaut 40 mm (50 en présignalisation, 30 sur les `Dv21`).
Une mention s'écrit `--mention "BEAUNE|6,5"` (`~` pour l'italique), 1 à 4 par panneau ; les distances sont
obligatoires sur `Dv21a`, `Dv43a` et `Dv61`, interdites sur les autres. Un ensemble `Dv21a` ou `Dv21b` (1 à 6
panneaux de mêmes dimensions, jamais mélangés) se donne par des `--panneau "droite:mention|12"` répétés.
`--symbole` ajoute `SC2` ; `--dv11` ou `--itineraire` place à la place un `Dv11` ou un `Dv12` au-dessus ;
`--cartouche` (E42, E43, E44 ou E47) va sur `Dv21a`, `Dv21b` et `Dv61`. `Dv21c`, `Dv43c` : 300 × 200 mm ;
`Dv43d` : 200 × 300 mm (tableau de l'IISR, qui écrit « longueur 300 × hauteur 200 » aussi pour le `Dv43d`
vertical ; les modèles du Cerema font 300 × 150 et 150 × 300). `Dv44` (encart à poser sur un `D42`) n'est
produit qu'en SVG séparé, aux dimensions du contenu.

Panneaux `H` : fond marron, police L5 et Hc = Hb sur les `H10` (Hb 200 mm) et `H20` (Hb 100 mm) ; registres
blancs à listel marron et inscriptions noires sur les `H30` (Hb 100 mm), même si le modèle `H33` les a en
marron. Les dessins (`--image`, `H12`, `H13`, `H32`, `H33`) et les logotypes (`--logo`, `H20`) sont des SVG
fournis par l'utilisateur, en tracés vectoriels seulement ; leurs couleurs ne sont pas contrôlées. Sans
fichier, le cadre reste vide. `H11` : 8 m au plus, `--fleche` (angle en degrés). `H12` (`--dimensions`
obligatoire) et `H13` : 2,80 à 20 m², côtés de 1,20 à 8 m. `H22` : un `--panneau "direction:nom"` par panneau
(1 à 4) ; `--dv11` place un `Dv11` au-dessus d'un `H20`. `H30` : `~` pour l'italique L4-clair (capitales L1
sinon), `--ideogramme`, `--distance` en km, `--suivre` ou `--direction` (refusés sur `H33`), 5 m² au plus,
`--hauteur-dessin` (mm) pour le registre graphique.

Dépendances :
- Python 3 + `fontTools` (`/usr/bin/python3` si installé via `python3-fonttools`)
- `hb-shape` (paquet `libharfbuzz-bin`) recommandé pour le crénage OpenType (`kern`, `calt`)

Syntaxe des mentions : `~` italique L4, `~~` italique secondaire, `:18` distance, `[D 970]`
cartouche en encart, `{SC17}`, `{SU2}`, `{SU4}`, `{SU5}` symbole (en début ou fin de mention),
`S^T` caractères en exposant (jusqu'à l'espace suivante).

Exemples :
    /usr/bin/python3 outils/generer-direction.py lot
    /usr/bin/python3 outils/generer-direction.py cartouche "D 974" --hc 100 -o E43_D974.svg
    /usr/bin/python3 outils/generer-direction.py d21 --sens droite --hb 100 \\
        --cartouche "D 974" --lame "vert:CHALON S/ SAÔNE:52\\nBEAUNE:22" \\
        --lame "blanc:NUITS S^T GEORGES:6" -o D21_D974.svg
    /usr/bin/python3 outils/generer-direction.py d43 --hb 100 \\
        --registre "vert:haut:DIJON" \\
        --registre "blanc:droite:NUITS S^T GEORGES\\n~zone artisanale" -o D43.svg
    /usr/bin/python3 outils/generer-direction.py d31e --encart "D 974" \\
        --registre "vert:LANGRES" --registre "blanc:NORGES LA VILLE" -o D31e.svg
    /usr/bin/python3 outils/generer-direction.py d32a "aire du\\nVal Suzon" -o D32a.svg
    /usr/bin/python3 outils/generer-direction.py d32b "aire de\\nGevrey Chambertin" -o D32b.svg
    /usr/bin/python3 outils/generer-direction.py da31c --cartouche "A 31" \\
        --registre "bleu:NANCY\\nDIJON" --fleches 2 -o Da31c.svg
    /usr/bin/python3 outils/generer-direction.py da32a "aire du\\nVal Suzon" -o Da32a.svg
    /usr/bin/python3 outils/generer-direction.py d41b --encart "D 974" --distance "800 m" \\
        --registre "vert:LANGRES" --registre "blanc:NORGES LA VILLE" -o D41b.svg
    /usr/bin/python3 outils/generer-direction.py da41c --cartouche "A 31" --distance "500 m" \\
        --registre "bleu:NANCY\\nDIJON" --fleches 2 -o Da41c.svg
    /usr/bin/python3 outils/generer-direction.py d44 "POUILLY EN AUXOIS" --sortie-numero 24 --distance "1500 m" \\
        --ce CE16 --ce CE17 --ce CE3a -o D44.svg
    /usr/bin/python3 outils/generer-direction.py d45 "POUILLY EN AUXOIS" --cartouche "A 6" --distance "20 km" \\
        --ce CE16 --ce CE17 --ce CE3a -o D45.svg
    /usr/bin/python3 outils/generer-direction.py d46a "aire de\\nGevrey Chambertin" --distance "2000 m" -o D46a.svg
    /usr/bin/python3 outils/generer-direction.py d47a --mode "en flux libre" --distance "2500 m" -o D47a.svg
    /usr/bin/python3 outils/generer-direction.py d48b --ligne "2 km|1|2" --ligne "30 km|1|2|A 6" \\
        --ligne "33 km|1|2|A 31" -o D48b.svg
    /usr/bin/python3 outils/generer-direction.py d48c --ligne "49 km|1|2|A 7|LYON|total.svg" -o D48c.svg
    /usr/bin/python3 outils/generer-direction.py d31f --registre "bleu:NANCY" --itineraire-s 1 -o D31f.svg
    /usr/bin/python3 outils/generer-direction.py d41b --distance "800 m" --registre "vert:LANGRES" \\
        --bis "TROYES\\nPARIS" -o D41b_Bis.svg
    /usr/bin/python3 outils/generer-direction.py d42a --branche "0:vert:BEAUNE" \\
        --branche "-90:blanc:NOLAY" --branche="-90:velo:~Voie des Vignes" -o D42a.svg
    /usr/bin/python3 outils/generer-direction.py d51dr --sortie-numero 2 --sortie-numero 1 --distance "2000 m" \\
        --aire "aire de\\nGevrey Chambertin" --aire-sortie 2 -o D51dr.svg
    /usr/bin/python3 outils/generer-direction.py d52b --distance "2000 m" \\
        --principale-route "D 974" --principale "vert:LANGRES" \\
        --branche-route "A 31" --branche "bleu:NANCY" -o D52b.svg
    /usr/bin/python3 outils/generer-direction.py d29a --panneau "droite:Changey|2,5" -o D29a.svg
    /usr/bin/python3 outils/generer-direction.py d29b --panneau "droite:ferme de la Combe" \\
        --panneau "gauche:les Avots" -o D29b.svg
    /usr/bin/python3 outils/generer-direction.py d42b --hb 100 --distance "150 m" \\
        --branche="-90:blanc:[D 970] AUTUN" \\
        --branche "0:vert:[D 974] DIJON" \\
        --branche "90:bleu:~A 31 {SC17}" -o D42b.svg
    /usr/bin/python3 outils/generer-direction.py dv21a --mention "BEAUNE|6,5" --mention "~Pommard|2,5" \\
        --symbole --cartouche "D 974" -o Dv21a.svg
    /usr/bin/python3 outils/generer-direction.py dv21b --panneau "droite:DIJON" --panneau "gauche:~Lac Kir" \\
        --itineraire "Voie\\ndes Vignes" -o Dv21b.svg
    /usr/bin/python3 outils/generer-direction.py dv42b --branche="-60:~Pommard" --branche "20:BEAUNE" -o Dv42b.svg
    /usr/bin/python3 outils/generer-direction.py dv43c --direction haut-droite -o Dv43c.svg
    /usr/bin/python3 outils/generer-direction.py h11 "Côte\\nde Nuits" --fleche 154 -o H11.svg
    /usr/bin/python3 outils/generer-direction.py h12 "abbaye de Fontenay" --dimensions 4000x2800 \\
        --image dessin.svg -o H12.svg
    /usr/bin/python3 outils/generer-direction.py h22 --panneau "gauche:route des\\nGrands Crus" \\
        --panneau "haut-droite:route des\\nGrands Crus" --logo logo.svg -o H22.svg
    /usr/bin/python3 outils/generer-direction.py h32 "~abbaye\\n~de Fontenay" --ideogramme ID16a \\
        --distance 6 --direction "~1ère à droite" -o H32.svg
    /usr/bin/python3 outils/generer-direction.py d61a --hb 100 --cartouche "D 974" \\
        --registre "vert:BEAUNE:38" --registre "blanc:NUITS S^T GEORGES:22" -o D61a.svg
    /usr/bin/python3 outils/generer-direction.py d62c --cartouche "A 31" \\
        --registre "bleu:DIJON" --registre "bleu:NUITS S^T GEORGES" --fleches 2 -o D62c.svg
    /usr/bin/python3 outils/generer-direction.py d63c --sortie-numero 1 --distance 12 --registre "blanc:NUITS S^T GEORGES" -o D63c.svg
    /usr/bin/python3 outils/generer-direction.py d63d --encart "A 31" --distance 8 --registre "bleu:NANCY" --registre "bleu:DIJON" -o D63d.svg
    /usr/bin/python3 outils/generer-direction.py d69b --registre "vert:DIJON:17" -o D69b.svg
    /usr/bin/python3 outils/generer-direction.py d72 "DIJON" --sortie-numero 2 --sortie-numero 3 -o D72.svg
    /usr/bin/python3 outils/generer-direction.py d74a --encart "A 6" --encart "A 31" --distance "3000 m" -o D74a.svg
    /usr/bin/python3 outils/generer-direction.py d79b --bis "TROYES\\nPARIS" --suivre "vert:MONTBARD" -o D79b.svg
    /usr/bin/python3 outils/generer-direction.py e31 "mont Afrique\\n~~altitude 600 m" -o E31.svg
    /usr/bin/python3 outils/generer-direction.py e31 "Clos de Vougeot" --symbole ID16a -o E31_ID16a.svg
    /usr/bin/python3 outils/generer-direction.py e32 "La Saône" -o E32.svg
    /usr/bin/python3 outils/generer-direction.py e33a "PARC NATUREL RÉGIONAL\\n_DU_ MORVAN" \\
        --ideogramme ID15a22 -o E33a.svg
    /usr/bin/python3 outils/generer-direction.py e34d "aire de\\nGevrey-Chambertin" --cartouche "A 31" -o E34d.svg
    /usr/bin/python3 outils/generer-direction.py e36a "département\\nde la Côte d'Or" --logo logo.svg -o E36a.svg
    /usr/bin/python3 outils/generer-direction.py eb10 "GAMAY" --commune "de SAINT-AUBIN" --cartouche "D 906" -o EB10.svg
    /usr/bin/python3 outils/generer-direction.py e37a "L'Ours blanc" --metier sculpteur --auteur "François Pompon" -o E37a.svg
    /usr/bin/python3 outils/generer-direction.py e37b --metier sculpteur --auteur "François Pompon" -o E37b.svg
    /usr/bin/python3 outils/generer-direction.py e38 "vous entrez sur\\nA 38" "bonne route" --logo logo.svg -o E38.svg
    /usr/bin/python3 outils/generer-direction.py e39 -o E39.svg
    /usr/bin/python3 outils/generer-direction.py e51 --pr 58,5 -o E51.svg
    /usr/bin/python3 outils/generer-direction.py e57a --route "M 274" --pr 6 --rocade-sens exterieur --rocade -o E57a.svg
    /usr/bin/python3 outils/generer-direction.py e53b --route D971 --pr 13 --altitude 450 --cote -o E53b.svg
    /usr/bin/python3 outils/generer-direction.py e52c --route A31 --pr 14,200 --sens G -o E52c.svg
    /usr/bin/python3 outils/generer-direction.py dc29 --panneau "droite:mairie" \\
        --panneau "gauche:gîte des Vignes|ID18" -o Dc29.svg
    /usr/bin/python3 outils/generer-direction.py dc43 --hb 62.5 --panneau "haut:office de tourisme|ID6" \\
        --panneau "gauche:camping municipal|ID8|etoiles=3" -o Dc43.svg
    /usr/bin/python3 outils/generer-direction.py dp29 --panneau "droite:palais des Ducs|temps=5 min" -o Dp29.svg
    /usr/bin/python3 outils/generer-direction.py dp43 --fond "brun foncé" --panneau "gauche:les Halles" -o Dp43.svg
    /usr/bin/python3 outils/generer-direction.py dp1a --distance 400 -o Dp1a.svg
"""

from direction_iisr.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
