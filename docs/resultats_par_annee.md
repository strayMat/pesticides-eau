# Résultats par année

Les deux figures ci-dessous sont produites par la commande
`pesticides-eau plot-resultats-annee --output-dir docs/_static` à partir des tables annuelles par famille `data/processed/pesticides_captage_famille_ANNEE.parquet`, elles-mêmes issues de `pesticides-eau pipeline-captage-familles`. L'ensemble est calculé par `pesticides_eau.analysis.plot.write_resultats_annee`.

Pour chaque famille PAR et chaque année, une commune est dite **quantifiée** lorsque `n_prelevements_quantifies > 0`, c'est-à-dire qu'au moins un prélèvement de la famille présente une valeur strictement positive dans la commune. Un résultat sous la limite de quantification (`rssigne = "<"`) est converti en zéro et n'est donc pas quantifié. Le détail de la table et de cette définition est dans la section [Second fichier : agrégation par famille aux captages](https://straymat.github.io/pesticides-eau/data_schema.html#second-fichier-agregation-par-famille-aux-captages).

Les catégories de métabolites (`LP` = pertinent, `LN` = non pertinent, `LC` = pertinence non caractérisée) viennent du référentiel PAR SISE-Eaux et de la méthodologie « Dans mon eau » v2 du 14 novembre 2025 ; cette référence est rappelée sous chaque figure.

## Part des communes quantifiées par famille

Chaque ligne relie les points annuels d'une famille, triées par part moyenne de communes quantifiées sur la période. L'ordonnée est `part_communes_quantifiees` = `n_communes_quantifiees / n_communes_analysees`, en pourcentage.

![Part des communes quantifiées par famille et par année](_static/scatter_line_familles_part_communes_quantifiees.png)

## Concentration moyenne dans les communes quantifiées

Pour rester lisible, la figure montre les huit familles ayant le plus de communes quantifiées en moyenne. La concentration est la moyenne annuelle de `conc_somme_max` (µg/L) dans les communes où la famille est quantifiée.

![Concentration moyenne des familles quantifiées par année](_static/scatter_line_familles_conc_somme_max.png)

Le CSV agrégé écrit par la commande est disponible dans [`docs/_static/familles_agregees_par_annee.csv`](_static/familles_agregees_par_annee.csv).
