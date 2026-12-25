# pesticides-eau

[![Documentation](https://img.shields.io/badge/docs-GitHub%20Pages-blue)](https://straymat.github.io/pesticides-eau/)

Étude des effets des pesticides sur la santé des nouveau-nés en milieu rural : construction des données d'exposition.

Documentation : <https://straymat.github.io/pesticides-eau/>

## Installation

```bash
make install
```

## CLI summary

Point d'entrée unique : `pesticides-eau` (voir `pesticides_eau/cli.py`).

| Commande | Description | Sortie par défaut |
|---|---|---|
| `pesticides-captage` | Pesticides mesurés aux captages (eaux brutes), par commune du captage × année × substance | `data/pesticides_captage_substance.parquet` |
| `carte-substance SUBSTANCE` | Carte Matplotlib des communes où le code SISE `SUBSTANCE` est quantifié une année donnée | `data/results/carte_SUBSTANCE_ANNEE.png` |

### `pesticides-captage` — options

| Option | Défaut | Description |
|---|---|---|
| `--start-year` | `2010` | Première année à inclure (SISE-Eaux publié à partir de 2016) |
| `--end-year` | `2025` | Dernière année à inclure |
| `--months` | – | Périodes mensuelles `AAAAMM` (mode test) à la place des archives annuelles |
| `--raw-dir` | `data/raw` | Dossier des archives extraites |
| `--offline` | – | Ne rien télécharger, utiliser uniquement `--raw-dir` |
| `--output` | `data/pesticides_captage_substance.parquet` | Chemin du parquet de sortie |

```bash
make pesticides-captage
uv run pesticides-eau pesticides-captage --start-year 2022 --end-year 2022
uv run pesticides-eau pesticides-captage --months 202601 --months 202602
```

### Schéma de sortie (`pesticides_captage_substance.parquet`)

Une ligne par **commune du captage × année × substance analysée**, y compris si la substance n'y a jamais été quantifiée. Le schéma est aussi documenté dans `pesticides_eau/constants.py`, à côté de `DEFAULT_OUTPUT`.

La table 2022 utilisée dans les notebooks est versionnée : [`data/pesticides_captage_substance.parquet`](data/pesticides_captage_substance.parquet) (1 950 473 lignes, 3 086 498 octets).

| Colonne | Type | Description |
|---|---|---|
| `inseecommune` | `string` | Code INSEE de la commune du captage — **clé** |
| `annee` | `int32` | Année du prélèvement — **clé** |
| `cdparametresiseeaux` | `string` | Code SISE de la substance — **clé** |
| `libminparametre` | `string` | Nom de la substance |
| `casparam` | `string` | Numéro CAS |
| `categorie_2` | `string` | `sub_active` ou `metabolite` |
| `categorie_3` | `string` | `pertinent`, `pertinent_par_defaut`, `non_pertinent`, ou nul pour une substance active |
| `limite_qualite` | `float64` | Seuil de qualité DME applicable cette année (µg/L) |
| `limite_indicative` | `float64` | Seuil indicatif des métabolites non pertinents (µg/L) |
| `valeur_sanitaire` | `float64` | Vmax, VST/0,7 ou 0,1/0,7 selon la substance (µg/L) |
| `n_captages` | `int64` | Captages distincts où la substance a été analysée |
| `n_captages_eso` | `int64` | Dont eau souterraine (ESO) |
| `n_captages_esu` | `int64` | Dont eau de surface (ESU) |
| `n_prelevements` | `int64` | Prélèvements où la substance a été analysée |
| `n_prelevements_quantifies` | `int64` | Prélèvements où elle a été quantifiée (> 0) |
| `n_depassements` | `int64` | Prélèvements au-dessus de `limite_qualite` |
| `ratio_depassements` | `float64` | `n_depassements / n_prelevements` |
| `n_depassements_indicatifs` | `int64` | Prélèvements au-dessus de `limite_indicative` |
| `n_sup_valeur_sanitaire` | `int64` | Prélèvements au-dessus de `valeur_sanitaire` |
| `n_prel_sup_2` | `int64` | Prélèvements au-dessus du seuil eaux brutes de 2 µg/L |
| `conc_max` | `float64` | Concentration maximale annuelle (µg/L) |
| `conc_moyenne` | `float64` | Moyenne des valeurs quantifiées (µg/L), nulle si jamais quantifiée |
| `codes_bss` | `list[string]` | Codes BSS (BRGM) des captages où la substance a été analysée |

### `carte-substance` — options

```bash
uv run pesticides-eau carte-substance ADET --annee 2022
uv run pesticides-eau carte-substance ATRZ --annee 2022 --output data/results/carte_ATRZ_2022.png
```

| Option | Défaut | Description |
|---|---|---|
| `SUBSTANCE` | – | Identifiant SISE, converti en majuscules |
| `--annee` | – | Année à cartographier (obligatoire) |
| `--input` | `data/pesticides_captage_substance.parquet` | Table produite par `pesticides-captage` |
| `--communes` | `data/raw/communes.geojson` | Contours communaux, téléchargés si absents |
| `--output` | `data/results/carte_SUBSTANCE_ANNEE.png` | Carte PNG ; toute autre extension est refusée |

La carte couvre la métropole et la Corse. Les communes détectées dans les DROM sont comptées dans le classement mais signalées comme non représentées. Les contours sont simplifiés uniquement pour l'affichage. Source : [France GeoJSON](https://github.com/gregoiredavid/france-geojson), codes INSEE et tracés IGN/Admin Express 2018 sous Licence Ouverte.

## Notebook : substances les plus détectées

[`notebooks/substances_plus_detectees_2022.py`](notebooks/substances_plus_detectees_2022.py) est un notebook Jupytext qui classe les substances par nombre distinct de communes avec au moins une quantification, puis propose les classements substances actives et métabolites.

```bash
uv run jupytext --to ipynb --execute --run-path . notebooks/substances_plus_detectees_2022.py
uv run jupyter notebook notebooks/substances_plus_detectees_2022.ipynb
```

Résultat du test réel 2022 (**1 950 473 lignes** dans la table) :

- **Atrazine déséthyl (`ADET`)** : substance la plus détectée, avec **1 935 communes** quantifiées ; [carte PNG](data/results/carte_ADET_2022.png) (1 922 communes représentées, 13 hors métropole + Corse) ;
- **Atrazine (`ATRZ`)** : substance active la plus détectée, avec **1 176 communes** quantifiées.

Le notebook génère aussi les cartes PNG d’ADET et des **neuf substances suivantes** du classement général 2022 : ESAMTC, ATRZ, ADETD, CLDZ_MD, MTCESA, MTZCESA, CLDZ_D, DIM1ESA et MTCOXA. Les fichiers sont dans [`data/results/`](data/results/) et dans la galerie de documentation.

## Notebook : comparaison exploratoire avec Dans mon eau

[`notebooks/comparaison_dans_mon_eau.py`](notebooks/comparaison_dans_mon_eau.py) compare notre base CAP 2022 au périmètre DME de l’eau distribuée : couverture des codes SISE, communes quantifiées, taux de quantification et concentrations maximales. Le [notebook `.ipynb` exécuté](notebooks/comparaison_dans_mon_eau.ipynb) contient les tableaux et un graphique Matplotlib visibles directement dans la PR.

**Les périmètres ne sont pas identiques** : notre base couvre les eaux brutes aux captages, tandis que DME couvre les UDI et les communes desservies. Cette comparaison est donc indicative et ne compare pas la conformité sanitaire. La base DuckDB DME v1 n’étant pas lisible publiquement, le notebook utilise les fichiers sources officiels `DIS_*` de son pipeline ; les commandes de téléchargement et d’exécution sont documentées dans le notebook.

```bash
uv run jupytext --to ipynb --execute --run-path . notebooks/comparaison_dans_mon_eau.py
```

## Source et méthodologie

Jeu data.gouv [Résultats du contrôle sanitaire de l'eau du robinet](https://www.data.gouv.fr/datasets/resultats-du-controle-sanitaire-de-leau-du-robinet) (SISE-Eaux, ministère de la Santé / ARS) :

- archives `eaurob-AAAA.zip` (annuelles) ou `eaurob-AAAAMM.zip` (mensuelles), dont seuls `CAP_PLV_*.txt` (prélèvements aux captages, eau brute) et `CAP_RES_*.txt` (résultats) sont lus ;
- référentiel `eaurob-ref-AAAAMMJJ.zip`, fichier `PAR_*.csv` (paramètres).

Choix :

- **Commune** = `inseecommune` du prélèvement, c'est-à-dire la commune du point de surveillance du captage. Les coordonnées ne sont pas diffusées pour les captages et le lien captage → communes desservies n'est pas en open data.
- **Valeur** = `rsana`, mise à 0 si `rssigne = "<"` ; les ng/L sont convertis en µg/L.
- **Doublons** : un prélèvement republié dans plusieurs archives mensuelles n'est compté qu'une fois ; pour un même paramètre analysé plusieurs fois, on garde le maximum.
- **Méthodologie DME** : catégories, limites de qualité, valeurs indicatives et valeurs sanitaires reprises de la [méthodologie « Dans mon eau » v2 du 14 novembre 2025](https://dansmoneau.fr/wp-content/uploads/sites/37/2025/11/methodologie-dme_v2_14112025.pdf), pages 8 à 18. La référence versionnée, sa provenance et sa licence sont dans [`pesticides_eau/data/`](pesticides_eau/data/README.md).
- **Reclassements annuels** : les changements de pertinence de R471811, ESA/NOA/OXA métolachlore sont appliqués selon l'année, comme dans la méthodologie DME.
- **Repli PAR** : pour un code absent de la référence DME, `LP` = pertinent, `LN` = non pertinent et `LC` = pertinent par défaut.
- **Eaux brutes** : les seuils DME sont calculés comme indicateurs sur les captages ; ils ne constituent pas un bilan de conformité de l'eau distribuée. Le seuil eaux brutes de 2 µg/L est conservé dans `n_prel_sup_2`.
- **Totaux par prélèvement** : les sommes réglementaires de 0,5/5 µg/L ne sont pas présentes dans cette table agrégée par substance et nécessiteront une table complémentaire.

## Documentation

```bash
make docs
```

La documentation Sphinx utilise le thème PyData et une galerie dans `docs/gallery.md`. Seules les cartes PNG sont conservées dans `docs/_static` ; aucune carte HTML n’est générée. Le workflow `.github/workflows/documentation.yml` construit uniquement la documentation, sans déploiement.

## Vérification

```bash
make test
make check
```
