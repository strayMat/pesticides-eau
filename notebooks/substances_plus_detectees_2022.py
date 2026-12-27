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
# `uv run pesticides-eau pipeline-captage-substance --start-year 2022 --end-year 2022`.
#
# Une substance est considérée détectée dans une commune si au moins un prélèvement y est quantifié
# (`n_prelevements_quantifies > 0`). Le classement principal utilise le nombre distinct de communes.

# %%
import ibis
from ibis import _

from pesticides_eau.analysis.map import write_substance_map
from pesticides_eau.constants import DEFAULT_COMMUNES_GEOJSON, DEFAULT_OUTPUT, DIR2DATA, DIR2RESULTS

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
top_10 = top_substances.head(10).copy()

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
# ## Cartes PNG des 10 substances les plus détectées
#
# La première substance (ADET) et les neuf suivantes sont cartographiées avec le même classement.
# Les contours communaux sont téléchargés dans `data/raw` s'ils sont absents.

# %%
for substance in top_10.itertuples():
    output = DIR2RESULTS / f"carte_{substance.cdparametresiseeaux}_{ANNEE}.png"
    missing = write_substance_map(
        DEFAULT_OUTPUT,
        DEFAULT_COMMUNES_GEOJSON,
        substance.cdparametresiseeaux,
        ANNEE,
        output,
    )
    print(f"{output.name} : {missing} communes quantifiées en DROM, non représentées sur la carte")
