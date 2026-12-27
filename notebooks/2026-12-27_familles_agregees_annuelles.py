# ---
# jupyter:
#   jupytext:
#     text_representation:
#       extension: .py
#       format_name: percent
#       format_version: '1.3'
#       jupytext_version: 1.19.6
#   kernelspec:
#     display_name: Python 3
#     language: python
#     name: python3
# ---

# %% [markdown]
# # Familles de pesticides agrégées par année
#
# Ce notebook agrège les tables annuelles par famille
# (`data/processed/pesticides_captage_famille_ANNEE.parquet`, grain commune du captage x année x
# famille PAR) pour la période 2016-2025. Il ne relit pas les fichiers bruts.
#
# Pour chaque famille et chaque année, les indicateurs suivants sont calculés sur les communes du
# captage présentes dans la table :
#
# - `n_communes_analysees` : nombre de communes où au moins une substance de la famille a été analysée ;
# - `n_communes_quantifiees` : nombre de communes où au moins un prélèvement de la famille est quantifié ;
# - `part_communes_quantifiees` : rapport entre ces deux nombres ;
# - `conc_somme_max_moyenne` : moyenne de `conc_somme_max` sur toutes les communes analysées, zéros de
#   non-quantification inclus ;
# - `conc_somme_max_moyenne_quantifiees` : moyenne de `conc_somme_max` sur les seules communes où la
#   famille est quantifiée.
#
# Les catégories de métabolites (`LP` = pertinent, `LN` = non pertinent, `LC` = pertinence non
# caractérisée) viennent du référentiel PAR SISE-Eaux et de la méthodologie « Dans mon eau » v2 du
# 14 novembre 2025 (https://dansmoneau.fr/wp-content/uploads/sites/37/2025/11/methodologie-dme_v2_14112025.pdf).
# Cette référence est rappelée sous chaque figure.
#
# Les résultats (CSV agrégé et figures scatter + line) sont écrits dans `notebooks/results/`.

# %%
import pandas as pd
from matplotlib import pyplot as plt

from pesticides_eau.constants import DIR2PROCESSED, DIR2ROOT

RESULTS_DIR = DIR2ROOT / "notebooks" / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)

NOTE_METABOLITES = (
    "Catégories de métabolites (LP = pertinent, LN = non pertinent, "
    "LC = pertinence non caractérisée) : référentiel PAR SISE-Eaux ; "
    "méthodologie « Dans mon eau » v2 du 14/11/2025\n"
    "https://dansmoneau.fr/wp-content/uploads/sites/37/2025/11/methodologie-dme_v2_14112025.pdf"
)

FICHIERS = sorted(DIR2PROCESSED.glob("pesticides_captage_famille_*.parquet"))
if not FICHIERS:
    msg = f"Aucune table annuelle par famille trouvée dans {DIR2PROCESSED}"
    raise FileNotFoundError(msg)

COLONNES = [
    "annee",
    "inseecommune",
    "cdfamilleparam",
    "libfamilleparam",
    "n_prelevements_quantifies",
    "conc_somme_max",
]
table = pd.concat([pd.read_parquet(fichier, columns=COLONNES) for fichier in FICHIERS], ignore_index=True)
print(f"{len(FICHIERS)} fichiers lus dans {DIR2PROCESSED}")
print(f"{len(table):,} lignes, années {table['annee'].min()}-{table['annee'].max()}")

# %% [markdown]
# ## Agrégation par famille et par année

# %%
groupes = ["annee", "cdfamilleparam"]
agrege = (
    table.groupby(groupes, as_index=False)
    .agg(
        libelle=("libfamilleparam", "first"),
        n_communes_analysees=("inseecommune", "nunique"),
        conc_somme_max_moyenne=("conc_somme_max", "mean"),
    )
)
quantifie = table["n_prelevements_quantifies"].gt(0)
par_quantifiees = (
    table.loc[quantifie]
    .groupby(groupes, as_index=False)
    .agg(
        n_communes_quantifiees=("inseecommune", "nunique"),
        conc_somme_max_moyenne_quantifiees=("conc_somme_max", "mean"),
    )
)
agrege = agrege.merge(par_quantifiees, on=groupes, how="left")
agrege["n_communes_quantifiees"] = agrege["n_communes_quantifiees"].fillna(0).astype("int64")
agrege["part_communes_quantifiees"] = (
    agrege["n_communes_quantifiees"] / agrege["n_communes_analysees"]
)
agrege = agrege.sort_values(["cdfamilleparam", "annee"]).reset_index(drop=True)

csv_path = RESULTS_DIR / "familles_agregees_par_annee.csv"
agrege.to_csv(csv_path, index=False)
print(f"Familles distinctes : {agrege['cdfamilleparam'].nunique()}")
print(f"CSV écrit dans {csv_path}")
agrege.head(20)

# %% [markdown]
# ## Scatter + line : part des communes quantifiées par famille et par année
#
# Chaque famille est représentée par une ligne reliant ses points annuels. L'ordonnée est le ratio
# `part_communes_quantifiees` = `n_communes_quantifiees / n_communes_analysees`, exprimé en
# pourcentage. Les familles sont triées par part moyenne de communes quantifiées sur la période.

# %%
annees = sorted(agrege["annee"].unique())
ordre_familles = (
    agrege.groupby("cdfamilleparam")["part_communes_quantifiees"]
    .mean()
    .sort_values(ascending=False)
    .index.tolist()
)
ordre_quantites = (
    agrege.groupby("cdfamilleparam")["n_communes_quantifiees"]
    .mean()
    .sort_values(ascending=False)
    .index.tolist()
)
cmap = plt.get_cmap("tab20")

fig, ax = plt.subplots(figsize=(14, 8))
for rang, code in enumerate(ordre_familles):
    serie = agrege.loc[agrege["cdfamilleparam"].eq(code)].sort_values("annee")
    ax.plot(
        serie["annee"],
        serie["part_communes_quantifiees"] * 100,
        marker="o",
        markersize=4,
        linewidth=1.5,
        color=cmap(rang % cmap.N),
        label=serie["libelle"].iloc[0],
    )
ax.set_xlabel("Année")
ax.set_ylabel("Part des communes quantifiées (%)")
ax.set_title("Familles de pesticides : part des communes quantifiées par an (2016-2025)")
ax.set_xticks(annees)
ax.grid(True, alpha=0.3)
ax.legend(title="Famille PAR", loc="best", fontsize=7, framealpha=0.9)
fig.tight_layout(rect=(0, 0.07, 1, 1))
fig.text(0.5, 0.015, NOTE_METABOLITES, ha="center", va="bottom", fontsize=7, color="#555555")
figure_communes = RESULTS_DIR / "scatter_line_familles_part_communes_quantifiees.png"
fig.savefig(figure_communes, dpi=150, bbox_inches="tight")
plt.show()
print(f"Figure écrite dans {figure_communes}")

# %% [markdown]
# ## Scatter + line : concentration moyenne des familles quantifiées
#
# Pour rester lisible, la figure montre les huit familles ayant le plus de communes quantifiées en
# moyenne. La concentration est la moyenne annuelle de `conc_somme_max` dans les communes où la
# famille est quantifiée (µg/L).

# %%
FAMILLES_MISES_EN_AVANT = ordre_quantites[:8]

fig, ax = plt.subplots(figsize=(14, 8))
for rang, code in enumerate(FAMILLES_MISES_EN_AVANT):
    serie = agrege.loc[agrege["cdfamilleparam"].eq(code)].sort_values("annee")
    ax.plot(
        serie["annee"],
        serie["conc_somme_max_moyenne_quantifiees"],
        marker="o",
        markersize=5,
        linewidth=1.5,
        color=cmap(rang % cmap.N),
        label=serie["libelle"].iloc[0],
    )
ax.set_xlabel("Année")
ax.set_ylabel("Moyenne de conc_somme_max (µg/L)")
ax.set_title("Familles de pesticides : concentration moyenne dans les communes quantifiées")
ax.set_xticks(annees)
ax.grid(True, alpha=0.3)
ax.legend(title="Famille PAR", loc="best", fontsize=8, framealpha=0.9)
fig.tight_layout(rect=(0, 0.07, 1, 1))
fig.text(0.5, 0.015, NOTE_METABOLITES, ha="center", va="bottom", fontsize=7, color="#555555")
figure_concentrations = RESULTS_DIR / "scatter_line_familles_conc_somme_max.png"
fig.savefig(figure_concentrations, dpi=150, bbox_inches="tight")
plt.show()
print(f"Figure écrite dans {figure_concentrations}")
