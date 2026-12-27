# Cartes

## Sommes par prélèvement : total et familles 2022

Les huit cartes sont produites par `pesticides-eau plot-carte-famille` à partir de la [table par famille 2022](https://github.com/strayMat/pesticides-eau/blob/main/data/processed/pesticides_captage_famille_2022.parquet), elle-même produite par `pesticides-eau pipeline-captage-familles`. Les résultats sont dédupliqués par prélèvement et substance en conservant le maximum, convertis en µg/L, puis **additionnés dans chaque prélèvement**. La valeur cartographiée est `conc_somme_max` : le **maximum annuel de ces sommes dans chaque commune**, et non la somme des maxima annuels des substances.

`TOTAL` inclut tous les pesticides retenus par le pipeline, y compris les métabolites non pertinents `LN` ; c'est une ligne de la table commune x année x famille, au même titre que les familles PAR. Les familles affichées sont les **sept familles ayant le ratio de détection le plus élevé en 2022** : `LP`, `LN`, `TR`, `PD`, `LC`, `AM` et `US`. Les autres familles restent dans la table et dans `TOTAL`. La [méthodologie et le schéma complets](https://straymat.github.io/pesticides-eau/data_schema.html) précisent les colonnes et les limites de ces indicateurs sur les eaux brutes.

Une commune est dite **détectée** (ou quantifiée) lorsque `n_prelevements_quantifies > 0`, c'est-à-dire qu'au moins un prélèvement y présente une somme strictement positive : un résultat sous la limite de quantification (`rssigne = "<"`) est converti en zéro, donc non détecté. Cette définition est détaillée avec le schéma de la table dans la section [Second fichier : agrégation par famille aux captages](https://straymat.github.io/pesticides-eau/data_schema.html#second-fichier-agregation-par-famille-aux-captages).

Pour ces huit cartes, **NA** (gris sombre) signifie qu'aucun prélèvement avec une substance incluse de la famille n'est présent dans la commune ; **0 quantifié** (bleu) signifie que la somme est nulle. Les comptages et maxima ci-dessous concernent les communes représentées en métropole et en Corse. Les valeurs positives suivent une échelle logarithmique. Le **ratio de détection** est le rapport entre les communes détectées et les communes où la famille est mesurée.

````{grid} 1 1 2 2
:gutter: 3

```{grid-item-card} 1. Tous les pesticides inclus (TOTAL)
:img-top: _static/carte_TOTAL_2022.png
:class-card: map-card

**6 919 communes mesurées ; ratio de détection : 56,3 % (3 898 communes détectées).**

Maximum communal des sommes par prélèvement : 30,41 µg/L.
```

```{grid-item-card} 2. MÉTABOLITES PERTINENTS (LP)
:img-top: _static/carte_LP_2022.png
:class-card: map-card

**6 778 communes mesurées ; ratio de détection : 47,8 % (3 243 communes détectées).**

Maximum communal des sommes par prélèvement : 17,584 µg/L.
```

```{grid-item-card} 3. MÉTABOLITES NON PERTINENTS (LN)
:img-top: _static/carte_LN_2022.png
:class-card: map-card

**6 156 communes mesurées ; ratio de détection : 27,5 % (1 690 communes détectées).**

Maximum communal des sommes par prélèvement : 30,410 µg/L.
```

```{grid-item-card} 4. PESTICIDES TRIAZINES (TR)
:img-top: _static/carte_TR_2022.png
:class-card: map-card

**6 619 communes mesurées ; ratio de détection : 21,6 % (1 431 communes détectées).**

Maximum communal des sommes par prélèvement : 0,703 µg/L.
```

```{grid-item-card} 5. PESTICIDES DIVERS (PD)
:img-top: _static/carte_PD_2022.png
:class-card: map-card

**6 778 communes mesurées ; ratio de détection : 16,5 % (1 115 communes détectées).**

Maximum communal des sommes par prélèvement : 5,080 µg/L.
```

```{grid-item-card} 6. MÉTABOLITES DONT LA PERTINENCE N’A PAS ÉTÉ CARACTÉRISÉE (LC)
:img-top: _static/carte_LC_2022.png
:class-card: map-card

**6 782 communes mesurées ; ratio de détection : 11,3 % (768 communes détectées).**

Maximum communal des sommes par prélèvement : 4,608 µg/L.
```

```{grid-item-card} 7. PESTICIDES AMIDES, ACETAMIDES, ... (AM)
:img-top: _static/carte_AM_2022.png
:class-card: map-card

**6 680 communes mesurées ; ratio de détection : 9,1 % (608 communes détectées).**

Maximum communal des sommes par prélèvement : 3,100 µg/L.
```

```{grid-item-card} 8. PESTICIDES UREES SUBSTITUEES (US)
:img-top: _static/carte_US_2022.png
:class-card: map-card

**6 611 communes mesurées ; ratio de détection : 7,0 % (465 communes détectées).**

Maximum communal des sommes par prélèvement : 2,778 µg/L.
```

````
