import os
from pathlib import Path

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

DIR2ROOT = Path(__file__).parent.parent.absolute()
DIR2DATA = DIR2ROOT / "data"
DIR2RAW = DIR2DATA / "raw"
DIR2RESULTS = DIR2DATA / "results"
DME_REFERENCE = Path(__file__).parent / "data" / "references_dme_v2_14112025.csv"

# Jeu data.gouv « Résultats du contrôle sanitaire de l'eau du robinet » (SISE-Eaux).
# Contient, par type d'installation (CAP = captage, TTP = traitement/production, UDI = distribution),
# un fichier de prélèvements (PLV) et un fichier de résultats (RESULT).
DATAGOUV_DATASET_SLUG = "resultats-du-controle-sanitaire-de-leau-du-robinet"
DATAGOUV_API = "https://www.data.gouv.fr/api/1/datasets"
COMMUNES_GEOJSON_URL = (
    "https://raw.githubusercontent.com/gregoiredavid/france-geojson/master/communes-version-simplifiee.geojson"
)
DEFAULT_COMMUNES_GEOJSON = DIR2RAW / "communes.geojson"

# Plage d'années demandée pour l'étude. SISE-Eaux n'est publié en open data qu'à partir de 2016.
MIN_YEAR = 2010
MAX_YEAR = 2025
FIRST_PUBLISHED_YEAR = 2016

# Paramètre SISE « Total des pesticides analysés » calculé par le laboratoire.
PESTOT_CODE = "PESTOT"

# Seuils (µg/L). Les seuils DME sont des indicateurs appliqués aux eaux brutes, pas un bilan de conformité EDCH.
SEUIL_EDCH_SUBSTANCE = 0.1
SEUIL_EDCH_TOTAL = 0.5
SEUIL_BRUTE_SUBSTANCE = 2.0
SEUIL_BRUTE_TOTAL = 5.0
SEUIL_METABOLITE_NON_PERTINENT = 0.9
INCERTITUDE_MESURE = 0.7

# Schéma de la table produite par `pesticides-captage` (une ligne par commune du captage x année x substance) :
#   inseecommune (string)                       code INSEE de la commune du captage — clé
#   annee (int32)                               année du prélèvement — clé
#   cdparametresiseeaux (string)                code SISE de la substance — clé
#   libminparametre (string)                    nom de la substance
#   casparam (string)                           numéro CAS
#   categorie_2 (string)                        sub_active ou metabolite
#   categorie_3 (string)                        pertinent, pertinent_par_defaut, non_pertinent ou nul
#   limite_qualite (float64)                    seuil DME de qualité applicable cette année (µg/L)
#   limite_indicative (float64)                 seuil indicatif des métabolites non pertinents (µg/L)
#   valeur_sanitaire (float64)                  Vmax, VST/0,7 ou 0,1/0,7 selon la substance (µg/L)
#   n_captages (int64)                          captages distincts où la substance a été analysée
#   n_captages_eso (int64)                      dont eau souterraine (ESO)
#   n_captages_esu (int64)                      dont eau de surface (ESU)
#   n_prelevements (int64)                      prélèvements où la substance a été analysée
#   n_prelevements_quantifies (int64)           prélèvements où elle a été quantifiée (> 0)
#   n_depassements (int64)                      prélèvements au-dessus de limite_qualite
#   ratio_depassements (float64)                n_depassements / n_prelevements
#   n_depassements_indicatifs (int64)           prélèvements au-dessus de limite_indicative
#   n_sup_valeur_sanitaire (int64)              prélèvements au-dessus de valeur_sanitaire
#   n_prel_sup_2 (int64)                        prélèvements au-dessus du seuil eaux brutes de 2 µg/L
#   conc_max (float64)                          concentration maximale annuelle (µg/L)
#   conc_moyenne (float64)                      moyenne des valeurs quantifiées (µg/L)
#   codes_bss (list[string])                    codes BSS (BRGM) des captages où elle a été analysée
DEFAULT_OUTPUT = DIR2DATA / "pesticides_captage_substance.parquet"
