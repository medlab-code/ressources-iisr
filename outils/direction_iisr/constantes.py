# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Constantes partagées : dossiers du dépôt, polices, échelle, couleurs et styles de fond."""

from __future__ import annotations

from pathlib import Path

RACINE = Path(__file__).resolve().parents[2]
DOSSIER_POLICES_TYPO = RACINE / "polices" / "typoroute" / "ttf"
DOSSIER_POLICES_PROV = RACINE / "polices" / "provisoires-iisr"
DOSSIER_SIGNAUX = RACINE / "signaux"

CHEMINS_POLICES: dict[str, Path] = {
    "L1": DOSSIER_POLICES_TYPO / "Typoroute2002-L1_100.ttf",
    "L2": DOSSIER_POLICES_PROV / "IISR2002-L2-provisoire.ttf",
    "L4-clair": DOSSIER_POLICES_PROV / "IISR2002-L4-clair-provisoire.ttf",
    "L4-fonce": DOSSIER_POLICES_PROV / "IISR2002-L4-fonce-provisoire.ttf",
    "L5": DOSSIER_POLICES_PROV / "IISR2002-L5-provisoire.ttf",
}

# Échelle 1:5 Cerema : 100 unités SVG = 1 mm sur le SVG = 5 mm réels.
UNITES_PAR_MM_REEL = 20.0
MM_REEL_PAR_MM_SVG = 5.0

# Couleurs de référence Cerema / Annexe panneaux 2025.
BLANC = "#fefefe"
NOIR = "#000000"
CONTOUR = "#1b1918"
BLEU = "#006ab3"
VERT = "#009035"
JAUNE = "#ffec00"
ROUGE = "#ff0000"
CYAN = "#0099cc"
MARRON = "#826500"

# Série réglementaire des hauteurs de caractères (IISR 1re partie, art. 11 § C, p. 31).
SERIE_HC_MM: tuple[float, ...] = (
    20.0,
    25.0,
    30.0,
    40.0,
    50.0,
    62.5,
    80.0,
    100.0,
    125.0,
    160.0,
    200.0,
    250.0,
    320.0,
    400.0,
)

# Ordre réglementaire vertical des couleurs (IISR 5e partie, art. 81-1 § C, p. 44).
ORDRE_COULEURS = {"bleu": 0, "vert": 1, "blanc": 2, "jaune": 3}

STYLES_FOND: dict[str, dict[str, object]] = {
    "bleu": {
        "fond": BLEU,
        "listel": BLANC,
        "texte": BLANC,
        "police_droite": "L2",
        "police_italique": "L4-fonce",
        "est_fonce": True,
    },
    "vert": {
        "fond": VERT,
        "listel": BLANC,
        "texte": BLANC,
        "police_droite": "L2",
        "police_italique": "L4-fonce",
        "est_fonce": True,
    },
    "blanc": {
        "fond": BLANC,
        "listel": NOIR,
        "texte": NOIR,
        "police_droite": "L1",
        "police_italique": "L4-clair",
        "est_fonce": False,
    },
    "jaune": {
        "fond": JAUNE,
        "listel": NOIR,
        "texte": NOIR,
        "police_droite": "L1",
        "police_italique": "L4-clair",
        "est_fonce": False,
    },
    # Localisation seulement : noir pour E31 et E32, marron pour E33 (absents d'ORDRE_COULEURS, donc refusés sur les panneaux D).
    "noir": {
        "fond": NOIR,
        "listel": None,
        "texte": BLANC,
        "police_droite": "L2",
        "police_italique": "L4-fonce",
        "est_fonce": True,
    },
    "marron": {
        "fond": MARRON,
        "listel": BLANC,
        "texte": BLANC,
        "police_droite": "L2",
        "police_italique": "L4-fonce",
        "est_fonce": True,
    },
    # Signalisation cyclable Dv : tout est vert sur fond blanc (IISR-5, art. 91-1 ; absent d'ORDRE_COULEURS).
    "velo": {
        "fond": BLANC,
        "listel": VERT,
        "texte": VERT,
        "police_droite": "L1",
        "police_italique": "L4-clair",
        "est_fonce": False,
    },
}
