# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#   kernelspec:
#     display_name: Python 3
#     language: python
#     name: python3
# ---

# %% [markdown]
# # Audit du référentiel PAR : familles retenues comme pesticides
#
# Ce notebook applique à chaque paramètre du référentiel PAR le filtre exact du pipeline :
# familles commençant par `PESTICIDES` ou codes de métabolites `LP`, `LN`, `LC`, puis exclusion
# prioritaire des codes agrégés (`PESTOT`, `TOTALPESTICIDE`, …). La référence DME n'ajoute aucun code :
# elle enrichit les catégories et seuils après la sélection PAR.
#
# Le tableau liste chaque ligne source avec son statut (`INCLUS` / `EXCLUS`), sa famille, son code
# SISE, sa substance et le motif. Les doublons éventuels du fichier PAR sont conservés.
#
# Prérequis : avoir téléchargé le référentiel PAR (par défaut le dernier `PAR_*.csv` dans
# `data/raw/eaurob-ref`, téléchargé au besoin).

# %%
import ibis

from pesticides_eau.analysis.utils import audit_pesticides_ref, format_audit_summary
from pesticides_eau.constants import DIR2RAW
from pesticides_eau.pipeline.captage import find_par_file
from pesticides_eau.pipeline.download import REF_PERIOD, download_period

# Mettre ici un chemin explicite pour auditer un autre fichier PAR, sinon le dernier référentiel.
PAR_PATH = None

par_path = find_par_file(download_period(REF_PERIOD, DIR2RAW)) if PAR_PATH is None else PAR_PATH

# %%
con = ibis.duckdb.connect()
audit = audit_pesticides_ref(con, par_path).execute()
audit.insert(0, "statut", audit["inclus"].map(lambda inclus: "INCLUS" if inclus else "EXCLUS"))
colonnes = ["statut", "code_famille", "famille", "code_sise", "substance", "motif"]
audit[colonnes].to_string(index=False, max_rows=None)

# %%
print(format_audit_summary(audit, par_path))
