"""Constantes partagées par le téléchargement, le pipeline et les cartes.

Chemins et configuration
------------------------
``DIR2ROOT`` est la racine du projet, ``DIR2DATA`` son dossier ``data``, ``DIR2PROCESSED`` le
sous-dossier ``data/processed`` des Parquet produits par les pipelines et ``DIR2RAW`` le cache des
archives extraites. ``DEFAULT_OUTPUT`` est le Parquet produit par le pipeline par substance,
``DEFAULT_OUTPUT_FAMILLE`` celui du pipeline par famille, et ``DEFAULT_COMMUNES_GEOJSON`` le cache des
contours communaux. ``DEFAULT_FAMILY_MAP_CODES`` définit les sept familles cartographiées par défaut,
dans l'ordre des ratios de détection 2022 ``LP``, ``LN``, ``TR``, ``PD``, ``LC``, ``AM`` et ``US``. ``TOTAL_FAMILY_CODE`` et
``TOTAL_FAMILY_LABEL`` identifient la ligne ``TOTAL`` ajoutée avant l'agrégation communale.
``DME_REFERENCE`` pointe vers la référence « Dans mon eau » versionnée dans ``data/dme``.
``LOG_LEVEL`` est lu dans l'environnement.

Sources
-------
``DATAGOUV_DATASET_SLUG`` et ``DATAGOUV_API`` identifient le jeu SISE-Eaux « Résultats du contrôle
sanitaire de l'eau du robinet » et l'API data.gouv.fr utilisée pour résoudre les URL des archives.
``COMMUNES_GEOJSON_URL`` fournit les contours simplifiés des communes françaises. L'URL complète du
jeu source et le schéma de la table produite sont documentés dans :mod:`pesticides_eau.data_schema`.

Période et seuils
-----------------
SISE-Eaux est publié en open data à partir de 2016, tandis que les bornes acceptées par la CLI vont
de 2010 à 2025. Les années antérieures à 2016 produisent donc un avertissement et aucune donnée.

Les seuils par substance sont 0,1 µg/L pour la limite de qualité EDCH, 2 µg/L pour les eaux brutes,
et 0,9 µg/L pour la valeur indicative d'un métabolite non pertinent. Les seuils totaux de 0,5 µg/L
(EDCH) et 5 µg/L (eaux brutes) sont définis pour référence mais ne sont pas calculés dans la table
agrégée par substance. ``INCERTITUDE_MESURE = 0.7`` traduit la prise en compte de l'incertitude de
mesure de 30 % dans les valeurs sanitaires de repli, par exemple ``0.1 / 0.7``.

Ces seuils DME sont appliqués aux eaux brutes comme indicateurs ; ils ne constituent pas un bilan de
conformité de l'eau distribuée.
"""

import os
from pathlib import Path

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

DIR2ROOT = Path(__file__).parent.parent.absolute()
DIR2DATA = DIR2ROOT / "data"
DIR2PROCESSED = DIR2DATA / "processed"
DIR2RAW = DIR2DATA / "raw"
DIR2RESULTS = DIR2DATA / "results"
DME_REFERENCE = DIR2DATA / "dme" / "references_dme_v2_14112025.csv"

DATAGOUV_DATASET_SLUG = "resultats-du-controle-sanitaire-de-leau-du-robinet"
DATAGOUV_API = "https://www.data.gouv.fr/api/1/datasets"
COMMUNES_GEOJSON_URL = (
    "https://raw.githubusercontent.com/gregoiredavid/france-geojson/master/communes-version-simplifiee.geojson"
)
DEFAULT_COMMUNES_GEOJSON = DIR2RAW / "communes.geojson"

MIN_YEAR = 2010
MAX_YEAR = 2025
FIRST_PUBLISHED_YEAR = 2016

PESTOT_CODE = "PESTOT"

SEUIL_EDCH_SUBSTANCE = 0.1
SEUIL_EDCH_TOTAL = 0.5
SEUIL_BRUTE_SUBSTANCE = 2.0
SEUIL_BRUTE_TOTAL = 5.0
SEUIL_METABOLITE_NON_PERTINENT = 0.9
INCERTITUDE_MESURE = 0.7

DEFAULT_OUTPUT = DIR2PROCESSED / "pesticides_captage_substance.parquet"
DEFAULT_FAMILY_MAP_CODES = ("LP", "LN", "TR", "PD", "LC", "AM", "US")
DEFAULT_OUTPUT_FAMILLE = DIR2PROCESSED / "pesticides_captage_famille.parquet"
TOTAL_FAMILY_CODE = "TOTAL"
TOTAL_FAMILY_LABEL = "Tous les pesticides inclus"
