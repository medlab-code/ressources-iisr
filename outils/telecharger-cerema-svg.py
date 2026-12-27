#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Cédric COCHART
# SPDX-License-Identifier: GPL-2.0-or-later
"""Télécharge l'ensemble des signaux SVG officiels du Cerema depuis Box.

Usage :
    python3 outils/telecharger-cerema-svg.py [--sortie brut/cerema-svg]

Les fichiers bruts ne sont pas destinés à être suivis par Git : ils servent
d'entrée au script `outils/nettoyer-svg.py`.
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import http.cookiejar
import json
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.request

URL_PARTAGE = "https://cerema.app.box.com/v/signauxroutiers"
USER_AGENT = "Mozilla/5.0 (compatible; ressources-iisr/1.0)"
POST_STREAM_RE = re.compile(r"Box\.postStreamData\s*=\s*(\{.*?\});", re.S)


def creer_opener() -> urllib.request.OpenerDirector:
    """Construit un client HTTP avec gestion de cookies et agent utilisateur."""
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    opener.addheaders = [("User-Agent", USER_AGENT)]
    return opener


def lire_post_stream(opener: urllib.request.OpenerDirector, url: str) -> dict:
    """Récupère et décode l'objet JSON `Box.postStreamData` d'une page Box."""
    derniere_erreur: Exception | None = None
    for tentative in range(1, 4):
        try:
            with opener.open(url, timeout=30) as resp:
                html = resp.read().decode("utf-8", errors="replace")
            correspondance = POST_STREAM_RE.search(html)
            if not correspondance:
                raise RuntimeError(f"Données Box.postStreamData introuvables sur {url}")
            return json.loads(correspondance.group(1))
        except Exception as exc:  # noqa: BLE001
            derniere_erreur = exc
            time.sleep(1.5 * tentative)
    raise RuntimeError(f"Échec de lecture de {url} : {derniere_erreur}") from derniere_erreur


def inventorier_dossier(
    opener: urllib.request.OpenerDirector,
    id_dossier: int,
    chemin_relatif: str = "",
) -> list[dict]:
    """Parcourt récursivement un dossier Box et toutes ses pages."""
    fichiers: list[dict] = []
    page = 1
    while True:
        url = f"{URL_PARTAGE}/folder/{id_dossier}?page={page}"
        donnees = lire_post_stream(opener, url)
        dossier = donnees.get("/app-api/enduserapp/shared-folder")
        if not dossier:
            raise RuntimeError(f"Réponse dossier absente pour {url}")
        for element in dossier.get("items", []):
            type_elem = element.get("type")
            nom = element.get("name", "")
            identifiant = element.get("id")
            if type_elem == "folder":
                sous_chemin = f"{chemin_relatif}/{nom}" if chemin_relatif else nom
                fichiers.extend(inventorier_dossier(opener, int(identifiant), sous_chemin))
            elif type_elem == "file":
                fichiers.append(
                    {
                        "dossier": chemin_relatif,
                        "nom": nom,
                        "id": int(identifiant),
                        "taille_annoncee": int(element.get("itemSize", 0) or 0),
                    }
                )
        nb_pages = int(dossier.get("pageCount", 1) or 1)
        if page >= nb_pages:
            break
        page += 1
    return fichiers


def est_svg_valide(contenu: bytes) -> bool:
    """Vérifie sommairement que le contenu téléchargé est bien un SVG/XML."""
    debut = contenu.lstrip(b"\xef\xbb\xbf \t\r\n")[:200].lower()
    return debut.startswith(b"<?xml") or debut.startswith(b"<svg")


def telecharger_fichier(
    entree: dict,
    shared_name: str,
    dossier_sortie: Path,
) -> tuple[dict, int, str]:
    """Télécharge un fichier SVG depuis Box avec reprises et contrôle d'en-tête."""
    cible = dossier_sortie / entree["dossier"] / entree["nom"]
    cible.parent.mkdir(parents=True, exist_ok=True)
    if cible.exists() and cible.stat().st_size > 0:
        contenu = cible.read_bytes()
        if est_svg_valide(contenu):
            return entree, len(contenu), "cache"

    url = (
        "https://cerema.app.box.com/index.php"
        f"?rm=box_download_shared_file&shared_name={shared_name}&file_id=f_{entree['id']}"
    )
    opener = creer_opener()
    derniere_erreur: Exception | None = None
    for tentative in range(1, 5):
        try:
            with opener.open(url, timeout=30) as resp:
                contenu = resp.read()
            if not est_svg_valide(contenu):
                raise ValueError(
                    f"Contenu non SVG pour {entree['dossier']}/{entree['nom']} "
                    f"(début : {contenu[:80]!r})"
                )
            cible.write_bytes(contenu)
            return entree, len(contenu), "telecharge"
        except urllib.error.HTTPError as exc:
            derniere_erreur = exc
            delai = (2.0 * tentative) if exc.code in (429, 500, 502, 503, 504) else (1.0 * tentative)
            time.sleep(delai)
        except Exception as exc:  # noqa: BLE001
            derniere_erreur = exc
            time.sleep(1.5 * tentative)
    raise RuntimeError(
        f"Échec définitif pour {entree['dossier']}/{entree['nom']} (id={entree['id']}) : {derniere_erreur}"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Télécharge les signaux SVG du Cerema.")
    parser.add_argument(
        "--sortie",
        type=Path,
        default=Path("brut/cerema-svg"),
        help="Dossier de destination des fichiers SVG bruts (défaut : brut/cerema-svg).",
    )
    parser.add_argument(
        "--threads",
        type=int,
        default=6,
        help="Nombre de téléchargements simultanés (défaut : 6).",
    )
    args = parser.parse_args()

    dossier_sortie: Path = args.sortie
    dossier_sortie.mkdir(parents=True, exist_ok=True)

    print("1/3 Lecture de la page de partage Cerema sur Box...")
    opener = creer_opener()
    racine_data = lire_post_stream(opener, URL_PARTAGE)
    shared_item = racine_data.get("/app-api/enduserapp/shared-item") or {}
    shared_name = shared_item.get("sharedName")
    item_id = shared_item.get("itemID")
    if not shared_name or not item_id:
        raise RuntimeError(f"Informations de partage incomplètes : {shared_item}")
    print(f"    sharedName={shared_name}, dossier racine={item_id}")

    print("2/3 Inventaire récursif des dossiers...")
    fichiers = inventorier_dossier(opener, int(item_id))
    non_svg = [f for f in fichiers if not f["nom"].lower().endswith(".svg")]
    if non_svg:
        print(f"    Attention : {len(non_svg)} fichier(s) non-SVG ignoré(s).", file=sys.stderr)
        fichiers = [f for f in fichiers if f["nom"].lower().endswith(".svg")]
    print(f"    {len(fichiers)} fichiers SVG recensés.")

    print(f"3/3 Téléchargement ({args.threads} fils)...")
    erreurs: list[str] = []
    manifeste_fichiers: list[dict] = []
    nb_cache = 0
    nb_dl = 0

    with ThreadPoolExecutor(max_workers=args.threads) as pool:
        futurs = {pool.submit(telecharger_fichier, f, shared_name, dossier_sortie): f for f in fichiers}
        for idx, futur in enumerate(as_completed(futurs), start=1):
            entree = futurs[futur]
            try:
                meta, taille, statut = futur.result()
                if statut == "cache":
                    nb_cache += 1
                else:
                    nb_dl += 1
                manifeste_fichiers.append({**meta, "taille_reelle": taille})
            except Exception as exc:  # noqa: BLE001
                erreurs.append(str(exc))
            if idx % 100 == 0 or idx == len(fichiers):
                print(f"    Progression : {idx}/{len(fichiers)} ({len(erreurs)} erreur(s))")

    manifeste_fichiers.sort(key=lambda x: (x["dossier"], x["nom"]))
    manifeste = {
        "source_page": "https://equipementsdelaroute.cerema.fr/signaux-au-format-svg-a654.html",
        "source_box": URL_PARTAGE,
        "shared_name": shared_name,
        "licence": "Etalab-2.0",
        "date_recuperation": time.strftime("%Y-%m-%d"),
        "nombre_fichiers": len(manifeste_fichiers),
        "fichiers": manifeste_fichiers,
    }
    chemin_manifeste = dossier_sortie / "manifeste-brut.json"
    chemin_manifeste.write_text(json.dumps(manifeste, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print(
        f"Terminé : {nb_dl} téléchargé(s), {nb_cache} déjà présent(s), {len(erreurs)} erreur(s). "
        f"Manifeste : {chemin_manifeste}"
    )
    if erreurs:
        for err in erreurs[:20]:
            print(f"  ERREUR : {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
