"""Télécharge les archives SISE-Eaux « eau du robinet » depuis data.gouv.fr.

Le jeu source est « Résultats du contrôle sanitaire de l'eau du robinet » :
https://www.data.gouv.fr/datasets/resultats-du-controle-sanitaire-de-leau-du-robinet

``list_resources`` interroge l'API data.gouv.fr et associe chaque période à l'URL de son archive.
Les archives annuelles ``eaurob-AAAA.zip`` et mensuelles ``eaurob-AAAAMM.zip`` sont reconnues, ainsi
que le référentiel ``eaurob-ref-AAAAMMJJ.zip`` ; seul le référentiel le plus récent est retenu sous la
clé ``ref``. ``download_period`` télécharge le ZIP dans ``data/raw``, l'extrait dans
``data/raw/eaurob-PERIODE``, supprime le ZIP puis réutilise un dossier d'extraction non vide,
ou complet pour les motifs facultatifs demandés.

Le pipeline captage ne consomme ensuite que les fichiers ``CAP_PLV`` et ``CAP_RES`` de ces dossiers.
L'argument optionnel ``patterns`` de ``download_period`` permet de n'extraire que ces membres,
ce qui évite de décompresser plusieurs gigaoctets sans rapport avec les pesticides.
"""

import logging
import re
import shutil
import urllib.request
import zipfile
from pathlib import Path

from pesticides_eau.constants import DATAGOUV_API, DATAGOUV_DATASET_SLUG, DIR2RAW

logger = logging.getLogger(__name__)

RESOURCE_PATTERN = re.compile(r"eaurob-(\d{4}|\d{6})\.zip$")
REF_PATTERN = re.compile(r"eaurob-ref-(\d{8})\.zip$")
REF_PERIOD = "ref"


def _get_json(url: str) -> dict:
    """Télécharge et décode un document JSON avec un délai maximal de 60 secondes.

    Args:
        url: URL HTTP(S) du document.

    Returns:
        Le contenu JSON décodé sous forme de dictionnaire.
    """
    import json

    with urllib.request.urlopen(url, timeout=60) as resp:  # noqa: S310
        data: dict = json.load(resp)
        return data


def list_resources() -> dict[str, str]:
    """Résout les URL des archives annuelles, mensuelles et du référentiel le plus récent.

    Returns:
        Un dictionnaire ``{période: url}``. Les périodes annuelles ont quatre chiffres, les périodes
        mensuelles six, et le référentiel le plus récent est associé à la clé ``ref``. Les autres
        ressources du jeu data.gouv.fr sont ignorées.
    """
    meta = _get_json(f"{DATAGOUV_API}/{DATAGOUV_DATASET_SLUG}/")
    resources = {}
    refs = {}
    for res in meta["resources"]:
        name = res.get("title") or res["url"].rsplit("/", 1)[-1]
        if match := RESOURCE_PATTERN.search(name):
            resources[match.group(1)] = res["url"]
        elif match := REF_PATTERN.search(name):
            refs[match.group(1)] = res["url"]
    if refs:
        resources[REF_PERIOD] = refs[max(refs)]
    return resources


def _matching_members(names: list[str], patterns: tuple[str, ...]) -> list[str]:
    """Filtre les membres d'un ZIP par expressions rationnelles sur leur nom de fichier."""
    if not patterns:
        return names
    return [name for name in names if any(re.fullmatch(pattern, Path(name).name) for pattern in patterns)]


def download_period(
    period: str,
    raw_dir: Path = DIR2RAW,
    resources: dict[str, str] | None = None,
    patterns: tuple[str, ...] = (),
) -> Path:
    """Télécharge et décompresse une archive annuelle, mensuelle ou le référentiel.

    Args:
        period: ``AAAA``, ``AAAAMM`` ou ``ref``.
        raw_dir: Racine du cache des archives ; l'extraction va dans ``raw_dir/eaurob-{period}``.
        resources: Correspondance période → URL déjà résolue. Si elle est absente, ``list_resources``
            est appelée.
        patterns: Expressions rationnelles facultatives appliquées au nom de chaque membre du ZIP.
            Seuls les membres correspondants sont extraits. Le cache n'est réutilisé que si chaque
            motif a au moins un fichier correspondant.

    Returns:
        Le dossier d'extraction. Un dossier existant et complet pour les motifs demandés est réutilisé
        sans téléchargement.

    Raises:
        KeyError: si la période demandée est absente des ressources disponibles.
        ValueError: si aucun membre de l'archive ne correspond aux motifs demandés.
    """
    extract_dir = raw_dir / f"eaurob-{period}"
    if extract_dir.exists():
        names = [str(path.relative_to(extract_dir)) for path in extract_dir.rglob("*") if path.is_file()]
        cached = _matching_members(names, patterns)
        if cached and all(any(re.fullmatch(pattern, Path(name).name) for name in cached) for pattern in patterns):
            logger.info("Archive %s déjà présente dans %s", period, extract_dir)
            return extract_dir
    resources = resources if resources is not None else list_resources()
    if period not in resources:
        msg = f"Période {period} absente du jeu data.gouv (disponibles : {sorted(resources)})"
        raise KeyError(msg)
    raw_dir.mkdir(parents=True, exist_ok=True)
    zip_path = raw_dir / f"eaurob-{period}.zip"
    logger.info("Téléchargement %s", resources[period])
    with urllib.request.urlopen(resources[period], timeout=600) as resp, open(zip_path, "wb") as f:  # noqa: S310
        shutil.copyfileobj(resp, f)
    extract_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as zf:
        members = _matching_members(zf.namelist(), patterns)
        if not members:
            msg = f"Aucun fichier de l'archive {period} ne correspond aux motifs {patterns}."
            raise ValueError(msg)
        for member in members:
            zf.extract(member, extract_dir)
    zip_path.unlink()
    return extract_dir
