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
# # Communes quantifiées et valeurs non nulles — 2022
#
# Ce notebook lit uniquement le Parquet 2022 versionné
# `data/processed/pesticides_captage_substance.parquet`, au grain **commune du captage x année x substance**.
# Il ne relit pas les fichiers bruts et ne recalcule pas les concentrations.
#
# Les indicateurs sont comptés en **communes distinctes** :
#
# - **quantifiée** : au moins une ligne de la commune a `n_prelevements_quantifies > 0` ;
# - **non nulle** : au moins une ligne de la commune a `conc_max` non nul. Les zéros sont donc inclus ;
# - **positive** : au moins une ligne de la commune a `conc_max > 0`, ajouté comme contrôle.
#
# « Non nul » et « quantifié » ne sont pas synonymes : une commune peut avoir une concentration
# maximale égale à zéro après la conversion des résultats sous la limite de quantification. Les
# comptages par substance ne doivent pas être additionnés pour obtenir un total de communes, car une
# même commune peut apparaître pour plusieurs substances.

# %%
import pandas as pd
from IPython.display import display

from pesticides_eau.constants import DEFAULT_OUTPUT

ANNEE = 2022

table = pd.read_parquet(DEFAULT_OUTPUT)
table = table.loc[table["annee"].eq(ANNEE)].copy()
if table.empty:
    msg = f"Aucune ligne {ANNEE} dans {DEFAULT_OUTPUT}"
    raise ValueError(msg)

print(f"Source : {DEFAULT_OUTPUT}")
print(f"Lignes {ANNEE} : {len(table):,}")
print(f"Communes distinctes présentes : {table['inseecommune'].nunique():,}")

# %% [markdown]
# ## Vue d'ensemble
#
# Les lignes « commune x substance » sont montrées à titre de contrôle ; les nombres de communes sont
# calculés avec `nunique()` et ne sont donc pas des sommes de lignes.

# %%
masks = {
    "Communes présentes": table["inseecommune"].notna(),
    "Communes quantifiées": table["n_prelevements_quantifies"].gt(0),
    "Communes avec conc_max non nul": table["conc_max"].notna(),
    "Communes avec conc_max > 0": table["conc_max"].gt(0),
}
summary = pd.DataFrame([
    {
        "Indicateur": label,
        "Communes distinctes": table.loc[mask, "inseecommune"].nunique(),
        "Lignes commune x substance": int(mask.sum()),
    }
    for label, mask in masks.items()
])
display(summary)

# %% [markdown]
# ## Comptes par substance
#
# `n_communes_presentes` est le dénominateur des lignes présentes dans le Parquet.
# `n_communes_non_nulles` compte les `conc_max` non nuls, zéros inclus. `n_communes_positives` compte
# les `conc_max` strictement positifs. Les valeurs absentes dans un groupe sont remplies par zéro.

# %%
keys = ["cdparametresiseeaux", "libminparametre"]
par_substance = table.groupby(keys, dropna=False).agg(
    n_communes_presentes=("inseecommune", "nunique"),
)
for column, label in [
    ("n_communes_quantifiees", "Communes quantifiées"),
    ("n_communes_non_nulles", "Communes avec conc_max non nul"),
    ("n_communes_positives", "Communes avec conc_max > 0"),
]:
    counts = table.loc[masks[label]].groupby(keys, dropna=False)["inseecommune"].nunique()
    par_substance[column] = counts

count_columns = [
    "n_communes_presentes",
    "n_communes_quantifiees",
    "n_communes_non_nulles",
    "n_communes_positives",
]
par_substance[count_columns] = par_substance[count_columns].fillna(0).astype("int64")
par_substance = par_substance.reset_index().sort_values(
    ["n_communes_quantifiees", "n_communes_presentes", "cdparametresiseeaux"],
    ascending=[False, False, True],
)

print(f"Substances distinctes : {len(par_substance):,}")
display(par_substance.head(20))

# %% [markdown]
# ## Lecture des résultats
#
# Dans ce Parquet, les comptages globaux « quantifiées » et « conc_max > 0 » sont identiques, car les
# valeurs positives sont précisément celles qui ont au moins un prélèvement quantifié. Au niveau global,
# toutes les communes ont au moins un `conc_max` non nul, sans être toutes quantifiées. Le comptage
# « conc_max non nul » peut être différent au niveau des substances : il inclut les communes où la
# substance a une valeur numérique, y compris zéro, et permet donc de distinguer analyse non quantifiée
# et absence de valeur numérique.
