<!--
SPDX-FileCopyrightText: 2026 Cédric COCHART
SPDX-License-Identifier: GPL-2.0-or-later
-->

# Licences et attributions

Ce dépôt regroupe des ressources provenant de trois origines distinctes. Chaque dossier
conserve sa licence d'origine.

| Dossier / fichiers | Contenu | Auteur / origine | Licence |
|---|---|---|---|
| `signaux/` | 832 signaux routiers vectoriels SVG nettoyés (141 fonds blancs pleine page et 57 autres rectangles de fond retirés, 89 fichiers complétés et dessins corrigés signalés dans le catalogue, couleurs d'origine conservées ; certains textes recomposés avec Typoroute L1, `SIL OFL 1.1`, ou les polices provisoires IISR) | Cerema — *Équipements des routes et des rues* | Licence Ouverte 2.0 (`Etalab-2.0`) |
| `signaux-generes/` | 99 signaux, feux, panonceaux, balises et idéogrammes SVG vectoriels dérivés (textes convertis en courbes via Typoroute L1 et géométries de référence Cerema) | Dérivés Cerema + Typoroute, générés par `outils/generer-panneau.py`. La balise `J17` est un redessin d'après la figure officielle (annexe de l'arrêté du 24 novembre 1967, p. 47), sous `Etalab-2.0`, sans glyphe Typoroute. Les idéogrammes `ID14d`, `ID14e`, `ID15a19`, `ID15a48`, `ID15f`, `ID16c` et `ID39` sont composés d'après les figures officielles (IISR 5e partie, annexe 7) et des motifs Cerema, sous `Etalab-2.0`. Les signaux `A9a`, `B1j`, `B56`, `B57`, `B58`, `B59`, `C20b`, `C65c`, `CE15g`, `CE15h`, `CE15i`, `CE15j`, `CE52`, `M6g`, `M6k1`, `M6k2`, `M11b1`, `M11b2`, `M11c1`, `M11d`, `SR3b`, `SR3c1`, `SR3c2`, `SR3c3`, `SR51`, `SR52a`, `SR52b`, `SR53a`, `SR53b`, `SR53c`, et les feux `R11v` à `R25` (IISR 6e partie), sont composés de même (annexe de l'arrêté et IISR) ; les textes des `CE52`, `M6g`, `M11`, `SR3b`, `R13b`, `R13bj`, `R15b` et `R25` sont en Typoroute L1, sous `SIL OFL 1.1` | `Etalab-2.0` (géométries Cerema) et `SIL OFL 1.1` (glyphes Typoroute) |
| `marquage/` | 47 motifs vectoriels de marquage au sol à l'échelle réelle (`1 unité SVG = 1 cm`), dont 13 lignes longitudinales (`T1`–`T4`, continue, mixte), 8 figurines reprises des panneaux `B52` et `B54` et 7 inscriptions vectorisées via `Typoroute88-7R`/`7U` | Dérivés IISR 7e partie (Cerema / DSR / DGITM) + Typoroute, générés par `outils/generer-marquage.py` | `Etalab-2.0` (tracés IISR) et `SIL OFL 1.1` (inscriptions Typoroute) |
| `supports/` | 7 profils vectoriels SVG de supports métalliques standards en acier galvanisé (vue de face) | Cédric COCHART, générés par `outils/generer-supports.py` d'après l'IISR 1re partie (art. 6 § B.1°) | `GPL-2.0-or-later` |
| `direction/` | 160 panneaux directionnels, de localisation et touristiques SVG vectoriels à l'échelle 1:5 Cerema (`E41`–`E47`, `D21`, `D29`, `D31d`, `D31e`, `D31f`, `D32a`, `D32b`, `Da31`, `Da32`, `D41`, `Da41`, `D42`, `D43`, `D44`, `D45`, `D46`, `D47`, `D48`, `D51`, `D52`, `Da51`, `Da52`, `D61`, `D62`, `D63`, `D69`, `D71` à `D74`, `D79`, `E31`, `E32`, `E33`, `E34`, `E36`, `E37`, `E38`, `E39`, `E51`, `E52`, `E53`, `E54`, `E57`, `EB10`, `EB20`, `Dc29`, `Dc43`, `Dp1`, `Dp2`, `Dp29`, `Dp43`, `Dv11`, `Dv12`, `Dv21`, `Dv42`, `Dv43`, `Dv44`, `Dv61`, `H11` à `H13`, `H21` à `H24`, `H31` à `H33` ; les dessins et logotypes des panneaux `H`, `E38` et `D48` ne sont pas fournis, leurs cadres sont vides), textes entièrement vectorisés (`L1`, `L2`, `L4`, `L5`) | Dérivés IISR 5e partie (Cerema / DSR / DGITM) + Typoroute L1 + polices provisoires IISR + symboles `SC2`, `SE2b`, `SE3`, `SC17`, `SU2`, `SU4`, `SU5` (`signaux/symboles/`), `ID14a`, `ID15`, `ID16` (aussi sur les `H30`), flèches des `H11`, `H22` et `H23` (`signaux/information/`), `ID26a` et `ID28` (`signaux/ideogrammes/`), panneaux `CE` (`signaux/services/`) vagues du `E32` et tracés du `E39` (`signaux/localisation/`), `ID6`, `ID8`, `ID18`, `ID20c` et `ID34a` sur les `Dc` et `Dp` et tracés des `Dp1` et `Dp2` (`signaux/direction/dp/`), flèches à bouts ronds des `Dv43` (`signaux/direction/dv/`), générés par `outils/generer-direction.py` | `Etalab-2.0` (tracés IISR et polices provisoires) et `SIL OFL 1.1` (glyphes Typoroute L1) |
| `reglementation/` | Arrêté du 24 novembre 1967 consolidé, annexe panneaux, 9 parties consolidées de l'IISR | Cerema / DSR / DGITM | Licence Ouverte 2.0 (`Etalab-2.0`) |
| `polices/typoroute/ttf/` | 5 polices TrueType (`Typoroute2002-L1_100`, `L11`, `L12`, `Typoroute88-7R`, `7U`) | Gwenaël Jouvin (`gwenael.jouvin@laposte.net`) — commit `d608a3c993f6692312b1b87ecb71d3a4cff1be84` | `SIL OFL 1.1` (voir `polices/typoroute/LICENSE.md`, nom réservé « Typoroute ») |
| `polices/typoroute/svg/`, `polices/typoroute/dxf/` | Dessins vectoriels des caractères de marquage routier (`7R`, `7U`) | Gwenaël Jouvin — dépôt [Typoroute](https://framagit.org/gwenj/typoroute) | `CC0-1.0` |
| `polices/provisoires-iisr/` | 4 polices TrueType provisoires (`L2`, `L4` clair, `L4` foncé, `L5`), sans utiliser le nom réservé « Typoroute » | tracés repris des SVG du Cerema de `signaux/` et caractères construits d'après l'Annexe I de l'IISR 1re partie (`outils/glyphes_cerema.py`) ; génération par `outils/extraire-polices-annexe.py` | `Etalab-2.0` (voir `polices/provisoires-iisr/LISEZMOI.md`) |
| `outils/`, `donnees/`, `README.md`, `LICENCES.md`, `reglementation/SOURCES.md` | Scripts de récupération/nettoyage/génération/vérification, tables de synthèse et documentation | Cédric COCHART | `GPL-2.0-or-later` |

## Liens vers les licences

- **Licence Ouverte 2.0 (Etalab-2.0)** : <https://www.etalab.gouv.fr/licence-ouverte-open-licence/>
- **SIL Open Font License 1.1** : voir [polices/typoroute/LICENSE.md](polices/typoroute/LICENSE.md)
- **Creative Commons CC0 1.0 Universal** : <https://creativecommons.org/publicdomain/zero/1.0/deed.fr>
- **GNU General Public License v2.0 ou ultérieure** : <https://www.gnu.org/licenses/old-licenses/gpl-2.0.html>
