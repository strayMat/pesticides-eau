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
# # Substances les plus détectées dans les captages en 2022
#
# Prérequis : avoir construit la table avec
# `uv run pesticides-eau pesticides-captage --start-year 2022 --end-year 2022`.
#
# Une substance est considérée détectée dans une commune si au moins un prélèvement y est quantifié
# (`n_prelevements_quantifies > 0`). Le classement principal utilise le nombre distinct de communes.

# %%
import ibis
from ibis import _

from pesticides_eau.constants import DEFAULT_OUTPUT, DIR2DATA

ANNEE = 2022
con = ibis.duckdb.connect()
table = con.read_parquet(DEFAULT_OUTPUT)

# %%
stats = (
    table.filter(_.annee == ANNEE, _.n_prelevements_quantifies > 0)
    .group_by(["cdparametresiseeaux", "libminparametre", "categorie_2", "categorie_3"])
    .aggregate(
        n_communes=_.inseecommune.nunique(),
        n_prelevements_quantifies=_.n_prelevements_quantifies.sum(),
        conc_max=_.conc_max.max(),
    )
)
ordre = [ibis.desc("n_communes"), ibis.desc("n_prelevements_quantifies"), ibis.asc("cdparametresiseeaux")]
classement = stats.order_by(ordre)
top_substances = classement.limit(50).execute()
top_substances.to_csv(DIR2DATA / f"top_substances_{ANNEE}.csv", index=False)

print(
    f"Substance la plus détectée : {top_substances.iloc[0].libminparametre} "
    f"({top_substances.iloc[0].cdparametresiseeaux}), "
    f"{top_substances.iloc[0].n_communes} communes"
)
top_substances.head(20)

# %% [markdown]
# ## Classements par catégorie

# %%
for categorie in ["sub_active", "metabolite"]:
    top_categorie = stats.filter(_.categorie_2 == categorie).order_by(ordre).limit(10).execute()
    print(f"\n{categorie}")
    print(top_categorie.to_string(index=False))

# %% [markdown]
# ## Carte d'une substance
#
# Remplacer `CODE_SISE` par l'identifiant choisi dans les classements :
#
# ```bash
# uv run pesticides-eau carte-substance CODE_SISE --annee 2022
# ```
#
# La carte HTML est écrite dans `data/results/carte_CODE_SISE_2022.html`. Les options `--input`,
# `--communes` et `--output` permettent de changer les chemins par défaut.
