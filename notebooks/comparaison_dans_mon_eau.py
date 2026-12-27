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
# # Comparaison exploratoire avec Dans mon eau — 2022
#
# **Les périmètres sont différents : cette comparaison est indicative et ne constitue pas un bilan de conformité.**
#
# - **Notre base** : eaux brutes aux **captages** (`CAP_PLV` / `CAP_RES`), agrégées par commune du captage x année x substance dans `data/processed/pesticides_captage_substance.parquet`.
# - **Côté Dans mon eau (DME)** : eau distribuée par **unités de distribution (UDI)** (`DIS_PLV` / `DIS_RESULT`), rattachée aux communes desservies par `DIS_COM_UDI`.
#
# La base DuckDB de DME v1 n'étant pas lisible publiquement, ce notebook utilise les **fichiers sources publics officiels consommés par le pipeline DME v1**, et non une copie de `data.duckdb`. Le référentiel DME versionné dans ce projet sert uniquement à identifier les codes pesticides.
#
# Sources : [jeu DME « eau distribuée commune par commune »](https://www.data.gouv.fr/datasets/resultats-du-controle-sanitaire-de-leau-distribuee-commune-par-commune/) et [archive DIS 2022 utilisée](https://static.data.gouv.fr/resources/resultats-du-controle-sanitaire-de-leau-distribuee-commune-par-commune/20260717-162714/dis-2022.zip).
#
# ## Reproductibilité
#
# Notre Parquet 2022 est versionné. Pour réexécuter le notebook, placer les trois fichiers `DIS_*_2022.txt` dans `data/raw/dis-2022/` :
#
# ```bash
# mkdir -p data/raw/dis-2022
# curl -L 'https://static.data.gouv.fr/resources/resultats-du-controle-sanitaire-de-leau-distribuee-commune-par-commune/20260717-162714/dis-2022.zip' -o data/raw/dis-2022.zip
# unzip -q data/raw/dis-2022.zip -d data/raw/dis-2022
# uv run jupytext --to py:percent --execute --run-path . notebooks/comparaison_dans_mon_eau.py
# ```
#
# Les valeurs `ng/L` sont converties en `µg/L`. Comme dans le modèle DME v1, les valeurs textuelles traduites à 1 sont remises à zéro. Les résultats sont dédupliqués par prélèvement x substance avant la jointure aux UDI et aux communes.

# %%
from pathlib import Path

import duckdb
import pandas as pd
from IPython.display import display as show_dataframe
from matplotlib import pyplot as plt

from pesticides_eau.constants import DEFAULT_OUTPUT, DIR2RAW, DIR2ROOT, DME_REFERENCE

ANNEE = 2022
DME_DIR = DIR2RAW / f"dis-{ANNEE}"
DME_FILES = {
    "dme_resultats": DME_DIR / f"DIS_RESULT_{ANNEE}.txt",
    "dme_plv": DME_DIR / f"DIS_PLV_{ANNEE}.txt",
    "dme_communes": DME_DIR / f"DIS_COM_UDI_{ANNEE}.txt",
    "dme_reference": DME_REFERENCE,
}

pd.set_option("display.max_columns", 30)
pd.set_option("display.width", 180)


def require_file(path: Path) -> Path:
    if not path.exists():
        msg = f"Fichier absent : {path}. Voir les commandes de reproductibilité dans la première cellule."
        raise FileNotFoundError(msg)
    return path


def relative_path(path: Path) -> str:
    return str(path.relative_to(DIR2ROOT))


con = duckdb.connect()
con.read_parquet(str(require_file(DEFAULT_OUTPUT))).create_view("nos_resultats")
for view, path in DME_FILES.items():
    con.read_csv(str(require_file(path)), header=True, all_varchar=True).create_view(view)

# %% [markdown]
# ## Fichiers effectivement comparés

# %%
sources = pd.DataFrame(
    [
        {
            "Source": "Notre base CAP 2022",
            "Fichier": relative_path(DEFAULT_OUTPUT),
            "Taille (octets)": DEFAULT_OUTPUT.stat().st_size,
        }
    ]
    + [
        {
            "Source": f"DME — {view}",
            "Fichier": relative_path(path),
            "Taille (octets)": path.stat().st_size,
        }
        for view, path in DME_FILES.items()
    ]
)
show_dataframe(sources)

# %% [markdown]
# ## Agrégation de notre base CAP
#
# Les sommes de prélèvements sont des **couples prélèvement x substance** : un prélèvement analysant plusieurs substances contribue une fois pour chacune. Les nombres de communes sont calculés distinctement pour chaque substance.

# %%
_ = con.execute("""
    CREATE VIEW nos_stats AS
    SELECT
        cdparametresiseeaux,
        max(libminparametre) AS libminparametre,
        count(DISTINCT inseecommune) AS n_communes_analysees,
        count(DISTINCT inseecommune) FILTER (WHERE n_prelevements_quantifies > 0) AS n_communes_quantifiees,
        cast(sum(n_prelevements) AS BIGINT) AS n_prelevements,
        cast(sum(n_prelevements_quantifies) AS BIGINT) AS n_prelevements_quantifies,
        max(conc_max) AS conc_max
    FROM nos_resultats
    WHERE annee = 2022
    GROUP BY cdparametresiseeaux
""")

# %% [markdown]
# ## Agrégation du périmètre DME — eau distribuée
#
# La jointure suit le périmètre du projet DME v1 : résultats → prélèvements → UDI → communes desservies. `count(DISTINCT referenceprel)` évite de compter plusieurs fois un prélèvement rattaché à plusieurs communes.

# %%
con.execute("""
    CREATE VIEW dme_valeurs AS
    WITH parsed AS (
        SELECT
            referenceprel,
            cdparametresiseeaux,
            cdunitereferencesiseeaux,
            CASE
                WHEN try_cast(valtraduite AS DOUBLE) = 1
                    AND regexp_matches(coalesce(rqana, ''), '[a-zA-Z]')
                THEN 0.0
                ELSE try_cast(replace(valtraduite, ',', '.') AS DOUBLE)
            END AS valeur_brute
        FROM dme_resultats
        WHERE cdparametresiseeaux IN (SELECT cdparametresiseeaux FROM dme_reference)
    ), converted AS (
        SELECT
            referenceprel,
            cdparametresiseeaux,
            CASE
                WHEN cdunitereferencesiseeaux = 'ng/L' THEN valeur_brute / 1000.0
                ELSE valeur_brute
            END AS valeur
        FROM parsed
    )
    SELECT referenceprel, cdparametresiseeaux, max(valeur) AS valeur
    FROM converted
    GROUP BY referenceprel, cdparametresiseeaux
""")

con.execute("""
    CREATE VIEW dme_mesures AS
    SELECT
        v.referenceprel,
        v.cdparametresiseeaux,
        v.valeur,
        p.cdreseau,
        c.inseecommune
    FROM dme_valeurs v
    JOIN (SELECT DISTINCT referenceprel, cdreseau FROM dme_plv) p USING (referenceprel)
    JOIN (SELECT DISTINCT cdreseau, inseecommune FROM dme_communes) c USING (cdreseau)
""")

con.execute("""
    CREATE VIEW dme_stats AS
    SELECT
        m.cdparametresiseeaux,
        max(r.libminparametre) AS libminparametre,
        count(DISTINCT m.inseecommune) AS n_communes_analysees,
        count(DISTINCT m.inseecommune) FILTER (WHERE m.valeur > 0) AS n_communes_quantifiees,
        count(DISTINCT m.referenceprel) AS n_prelevements,
        count(DISTINCT m.referenceprel) FILTER (WHERE m.valeur > 0) AS n_prelevements_quantifies,
        max(m.valeur) AS conc_max
    FROM dme_mesures m
    JOIN dme_reference r USING (cdparametresiseeaux)
    GROUP BY m.cdparametresiseeaux
""")

nos_stats = con.execute("SELECT * FROM nos_stats").df()
dme_stats = con.execute("SELECT * FROM dme_stats").df()

# %% [markdown]
# ## Vue d'ensemble
#
# Les lignes « couples » additionnent les valeurs par substance et ne doivent pas être lues comme des nombres de prélèvements ou de communes uniques.

# %%
summary = pd.DataFrame([
    {
        "Indicateur": "Substances analysées (codes distincts)",
        "Nous — CAP": len(nos_stats),
        "DME — UDI": len(dme_stats),
    },
    {
        "Indicateur": "Substances quantifiées (codes distincts)",
        "Nous — CAP": int((nos_stats.n_prelevements_quantifies > 0).sum()),
        "DME — UDI": int((dme_stats.n_prelevements_quantifies > 0).sum()),
    },
    {
        "Indicateur": "Communes analysées (distinctes)",
        "Nous — CAP": con.execute(
            "SELECT count(DISTINCT inseecommune) FROM nos_resultats WHERE annee = 2022"
        ).fetchone()[0],
        "DME — UDI": con.execute("SELECT count(DISTINCT inseecommune) FROM dme_mesures").fetchone()[0],
    },
    {
        "Indicateur": "Communes avec au moins une quantification (distinctes)",
        "Nous — CAP": con.execute("""
            SELECT count(DISTINCT inseecommune)
            FROM nos_resultats
            WHERE annee = 2022 AND n_prelevements_quantifies > 0
        """).fetchone()[0],
        "DME — UDI": con.execute("SELECT count(DISTINCT inseecommune) FROM dme_mesures WHERE valeur > 0").fetchone()[0],
    },
    {
        "Indicateur": "Couples commune x substance quantifiés",
        "Nous — CAP": int(nos_stats.n_communes_quantifiees.sum()),
        "DME — UDI": int(dme_stats.n_communes_quantifiees.sum()),
    },
    {
        "Indicateur": "Couples prélèvement x substance analysés",
        "Nous — CAP": int(nos_stats.n_prelevements.sum()),
        "DME — UDI": int(dme_stats.n_prelevements.sum()),
    },
    {
        "Indicateur": "Couples prélèvement x substance quantifiés",
        "Nous — CAP": int(nos_stats.n_prelevements_quantifies.sum()),
        "DME — UDI": int(dme_stats.n_prelevements_quantifies.sum()),
    },
])
show_dataframe(summary)

# %% [markdown]
# ## Comparaison par substance
#
# Le taux de quantification est `prélèvements quantifiés / prélèvements analysés` pour chaque substance. Les concentrations maximales restent difficiles à comparer directement : captage d'eau brute et eau distribuée ne subissent ni les mêmes traitements ni le même plan de sampling.

# %%
comparison = nos_stats.merge(
    dme_stats,
    on="cdparametresiseeaux",
    how="outer",
    suffixes=("_nous", "_dme"),
    indicator=True,
)
comparison["libminparametre"] = comparison["libminparametre_nous"].combine_first(comparison["libminparametre_dme"])
count_columns = [column for column in comparison.columns if column.startswith(("n_communes_", "n_prelevements_"))]
comparison[count_columns] = comparison[count_columns].astype("Int64")
comparison["taux_quantification_nous"] = (
    comparison["n_prelevements_quantifies_nous"] / comparison["n_prelevements_nous"]
)
comparison["taux_quantification_dme"] = comparison["n_prelevements_quantifies_dme"] / comparison["n_prelevements_dme"]
comparison = comparison.sort_values(
    ["n_communes_quantifiees_nous", "n_communes_quantifiees_dme", "cdparametresiseeaux"],
    ascending=[False, False, True],
    na_position="last",
).reset_index(drop=True)

comparison_columns = {
    "cdparametresiseeaux": "Code",
    "libminparametre": "Substance",
    "n_communes_quantifiees_nous": "Communes CAP",
    "n_communes_quantifiees_dme": "Communes DME",
    "taux_quantification_nous": "Taux CAP",
    "taux_quantification_dme": "Taux DME",
    "conc_max_nous": "Max CAP (µg/L)",
    "conc_max_dme": "Max DME (µg/L)",
}
comparison.rename(columns=comparison_columns)[list(comparison_columns.values())].head(15)

# %% [markdown]
# ## Premier classement côté DME
#
# L'ordre diffère sensiblement de celui des captages, notamment pour MTCESA. Cela illustre pourquoi les deux classements ne doivent pas être interprétés comme des mesures interchangeables.

# %%
top_dme = comparison.sort_values(
    ["n_communes_quantifiees_dme", "n_communes_quantifiees_nous"],
    ascending=False,
    na_position="last",
).reset_index(drop=True)
top_dme.rename(columns=comparison_columns)[list(comparison_columns.values())].head(15)

# %% [markdown]
# ## Couverture des codes SISE

# %%
coverage = comparison["_merge"].value_counts().rename_axis("Présence").reset_index(name="Nombre de codes")
coverage["Présence"] = coverage["Présence"].map({
    "both": "Communs aux deux",
    "left_only": "Nous uniquement",
    "right_only": "DME uniquement",
})
show_dataframe(coverage)

# %%
for category, label in [("left_only", "Nous uniquement"), ("right_only", "DME uniquement")]:
    codes = sorted(comparison.loc[comparison["_merge"] == category, "cdparametresiseeaux"])
    print(f"{label} ({len(codes)}) : {', '.join(codes)}")

# %% [markdown]
# ## Graphique Matplotlib — dix premières substances de notre classement
#
# Les barres comparent des nombres de communes, mais **pas le même périmètre** : commune du captage à gauche, communes desservies par une UDI à droite.

# %%
chart_data = comparison.head(10).iloc[::-1]
fig, ax = plt.subplots(figsize=(14, 8))
y = list(range(len(chart_data)))
height = 0.38
ax.barh(
    [position - height / 2 for position in y],
    chart_data["n_communes_quantifiees_nous"],
    height=height,
    label="Nous — captages (CAP)",
    color="#3b528b",
)
ax.barh(
    [position + height / 2 for position in y],
    chart_data["n_communes_quantifiees_dme"],
    height=height,
    label="DME — eau distribuée (UDI)",
    color="#fd8d3c",
)
ax.set_yticks(y)
ax.set_yticklabels(chart_data["cdparametresiseeaux"] + " — " + chart_data["libminparametre"])
ax.set_xlabel("Communes avec au moins une quantification en 2022")
ax.set_title("Comparaison indicative CAP / DME — périmètres différents", fontsize=15)
ax.grid(axis="x", alpha=0.25)
ax.legend(loc="lower right")
fig.tight_layout()
plt.show()
plt.close(fig)

# %% [markdown]
# ## Lecture prudente
#
# - Les nombres DME sont souvent plus élevés, notamment parce qu'une UDI peut desservir plusieurs communes et que le plan de sampling diffère.
# - Une concentration maximale plus faible ou plus élevée ne démontre ni une meilleure ni une moins bonne qualité de l'eau.
# - Ce notebook ne compare volontairement **ni les dépassements réglementaires ni la conformité sanitaire**.
# - Pour une comparaison avec le DuckDB DME lui-même, il faudra remplacer les vues `DIS_*` par ses tables et documenter toute différence de déduplication ou de rattachement communal.
