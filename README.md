# pesticides-eau

[![Documentation](https://img.shields.io/badge/docs-GitHub%20Pages-blue)](https://straymat.github.io/pesticides-eau/)

Étude des effets des pesticides sur la santé des nouveau-nés en milieu rural : construction des données d'exposition à partir du contrôle sanitaire SISE-Eaux.

## Documentation

La documentation de référence est générée depuis les docstrings du code et publiée sur GitHub Pages :

- [Guide de la CLI](https://straymat.github.io/pesticides-eau/cli.html) : commandes, options, sélection des pesticides et transformations ;
- [Schéma des données produites](https://straymat.github.io/pesticides-eau/data_schema.html) : URL du jeu source et des deux tables versionnées, grains, types et description de chaque colonne ;
- [Référence de l’API](https://straymat.github.io/pesticides-eau/api.html) : téléchargement, pipeline des captages, audit du référentiel PAR et cartes, générée par Sphinx autodoc ;
- [Cartes](https://straymat.github.io/pesticides-eau/cartes.html) et [résultats par année](https://straymat.github.io/pesticides-eau/resultats_par_annee.html).

Ces pages sont la référence pour les règles de filtrage, les catégories DME, les seuils et le schéma de sortie ; le README ne duplique pas ces détails.

## Installation

```bash
make install
```

## Démarrage rapide

```bash
make pipeline-captage-substance
uv run pesticides-eau pipeline-captage-substance --start-year 2022 --end-year 2022
uv run pesticides-eau pipeline-captage-substance --months 202601 --months 202602
uv run pesticides-eau pipeline-captage-familles --start-year 2016 --end-year 2025
uv run pesticides-eau plot-carte-substance ADET --annee 2022
uv run pesticides-eau plot-carte-substance ATRZ --annee 2022 --output data/results/carte_ATRZ_2022.png
uv run pesticides-eau plot-carte-famille TOTAL --annee 2022
uv run pesticides-eau plot-carte-famille LP --annee 2022 --output data/results/carte_LP_2022.png
uv run pesticides-eau plot-resultats-annee --output-dir docs/_static
```

Les tables versionnées sont :

- [`data/processed/pesticides_captage_substance.parquet`](data/processed/pesticides_captage_substance.parquet) : grain commune x année x substance, produit par `pipeline-captage-substance` ; les tables annuelles `data/processed/pesticides_captage_substance_ANNEE.parquet` (2016 à 2025) sont également versionnées ;
- `data/processed/pesticides_captage_famille_ANNEE.parquet` : grain commune x année x famille PAR pour 2016 à 2025, produit par `pipeline-captage-familles`, avec une ligne `TOTAL` par commune et année qui somme toutes les substances retenues par le filtre PAR, métabolites non pertinents `LN` inclus.

Leur méthodologie et leur schéma de référence sont dans la [documentation des données](https://straymat.github.io/pesticides-eau/data_schema.html). Les commandes et toutes leurs options sont aussi disponibles avec `pesticides-eau --help` et dans le [guide de la CLI](https://straymat.github.io/pesticides-eau/cli.html).

## Notebooks

- [`notebooks/communes_quantifiees_non_nulles_2022.py`](notebooks/communes_quantifiees_non_nulles_2022.py) compte les communes quantifiées et celles avec une valeur `conc_max` non nulle, globalement et par substance, directement depuis le Parquet 2022.
- [`notebooks/substances_plus_detectees_2022.py`](notebooks/substances_plus_detectees_2022.py) classe les substances par nombre de communes quantifiées et génère les cartes des dix premières.
- [`notebooks/comparaison_dans_mon_eau.py`](notebooks/comparaison_dans_mon_eau.py) compare exploratoirement les captages CAP aux unités de distribution DME, avec des périmètres différents.
- [`notebooks/audit_familles_pesticides.py`](notebooks/audit_familles_pesticides.py) liste chaque paramètre du référentiel PAR avec son statut d'inclusion, sa famille et le motif, selon le filtre exact du pipeline.

```bash
uv run jupytext --to py:percent --execute --run-path . notebooks/communes_quantifiees_non_nulles_2022.py
uv run jupytext --to py:percent --execute --run-path . notebooks/substances_plus_detectees_2022.py
uv run jupytext --to py:percent --execute --run-path . notebooks/comparaison_dans_mon_eau.py
uv run jupytext --to py:percent --execute --run-path . notebooks/audit_familles_pesticides.py
```

Les traitements, hypothèses et commandes propres à chaque analyse sont documentés dans les cellules Markdown des notebooks.

## Documentation locale

```bash
make docs
```

La construction utilise Sphinx, MyST et autodoc. Le workflow `.github/workflows/documentation.yml` publie le site sur GitHub Pages après une poussée sur `main`.

## Vérification

```bash
make test
make check
make docs
```
