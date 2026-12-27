# Galerie de cartes

## Sommes par prélèvement : total et familles 2022

Les six premières cartes sont produites par `pesticides-eau plot-carte-famille` à partir de la [table par famille 2022](https://github.com/strayMat/pesticides-eau/blob/main/data/processed/pesticides_captage_famille_2022.parquet), elle-même produite par `pesticides-eau pipeline-captage-familles`. Les résultats sont dédupliqués par prélèvement et substance en conservant le maximum, convertis en µg/L, puis **additionnés dans chaque prélèvement**. La valeur cartographiée est `conc_somme_max` : le **maximum annuel de ces sommes dans chaque commune**, et non la somme des maxima annuels des substances.

`TOTAL` inclut tous les pesticides retenus par le pipeline, y compris les métabolites non pertinents `LN` ; c'est une ligne de la table commune x année x famille, au même titre que les familles PAR. Les familles affichées sont choisies explicitement : `LP`, `TR`, `PD`, `OP` et `OC`. `LN` reste dans la table et dans `TOTAL`, mais n'a pas de carte dans cette galerie. La [méthodologie et le schéma complets](https://straymat.github.io/pesticides-eau/data_schema.html) précisent les colonnes et les limites de ces indicateurs sur les eaux brutes.

Pour ces six cartes, **NA** (gris sombre) signifie qu'aucun prélèvement avec une substance incluse de la famille n'est présent dans la commune ; **0 quantifié** (bleu) signifie que la somme est nulle. Les comptages et maxima ci-dessous concernent les communes représentées en métropole et en Corse. Les valeurs positives suivent une échelle logarithmique.

## Substances les plus quantifiées en 2022

Les cartes 7 à 16 sont agrégées par commune du captage, année et substance. **NA** signifie que la substance n'a pas été analysée dans la commune et l'année ; **0 quantifié** signifie qu'elle a été analysée sans résultat quantifié. Leur classement utilise le nombre de communes avec au moins une quantification, dans le même ordre que le notebook `substances_plus_detectees_2022`.

````{grid} 1 1 2 2
:gutter: 3

```{grid-item-card} 1. Total des pesticides inclus (TOTAL)
:img-top: _static/carte_TOTAL_2022.png
:class-card: map-card

**3 862 communes représentées et quantifiées.**

Maximum communal des sommes par prélèvement : 30,41 µg/L.
```

```{grid-item-card} 2. Métabolites pertinents (LP)
:img-top: _static/carte_LP_2022.png
:class-card: map-card

**3 230 communes représentées et quantifiées.**

Maximum communal des sommes par prélèvement : 17,584 µg/L.
```

```{grid-item-card} 3. Pesticides triazines (TR)
:img-top: _static/carte_TR_2022.png
:class-card: map-card

**1 417 communes représentées et quantifiées.**

Maximum communal des sommes par prélèvement : 0,703 µg/L.
```

```{grid-item-card} 4. Pesticides divers (PD)
:img-top: _static/carte_PD_2022.png
:class-card: map-card

**1 104 communes représentées et quantifiées.**

Maximum communal des sommes par prélèvement : 5,08 µg/L.
```

```{grid-item-card} 5. Pesticides organophosphorés (OP)
:img-top: _static/carte_OP_2022.png
:class-card: map-card

**32 communes représentées et quantifiées.**

Maximum communal des sommes par prélèvement : 0,86 µg/L.
```

```{grid-item-card} 6. Pesticides organochlorés (OC)
:img-top: _static/carte_OC_2022.png
:class-card: map-card

**112 communes représentées et quantifiées.**

Maximum communal des sommes par prélèvement : 0,323 µg/L.
```

```{grid-item-card} 7. Atrazine déséthyl (ADET)
:img-top: _static/carte_ADET_2022.png
:class-card: map-card

**Métabolite — 1 935 communes quantifiées.**

Concentration maximale : 0,63 µg/L.
```

```{grid-item-card} 8. ESA metolachlore (ESAMTC)
:img-top: _static/carte_ESAMTC_2022.png
:class-card: map-card

**Métabolite — 1 501 communes quantifiées.**

Concentration maximale : 5,8 µg/L.
```

```{grid-item-card} 9. Atrazine (ATRZ)
:img-top: _static/carte_ATRZ_2022.png
:class-card: map-card

**Substance active — 1 176 communes quantifiées.**

Concentration maximale : 0,22 µg/L.
```

```{grid-item-card} 10. Atrazine déséthyl déisopropyl (ADETD)
:img-top: _static/carte_ADETD_2022.png
:class-card: map-card

**Métabolite — 934 communes quantifiées.**

Concentration maximale : 2,2 µg/L.
```

```{grid-item-card} 11. Chloridazone méthyl desphényl (CLDZ_MD)
:img-top: _static/carte_CLDZ_MD_2022.png
:class-card: map-card

**Métabolite — 867 communes quantifiées.**

Concentration maximale : 4,42 µg/L.
```

```{grid-item-card} 12. ESA metolachlore (MTCESA)
:img-top: _static/carte_MTCESA_2022.png
:class-card: map-card

**Métabolite — 794 communes quantifiées.**

Concentration maximale : 6,7 µg/L.
```

```{grid-item-card} 13. ESA metazachlore (MTZCESA)
:img-top: _static/carte_MTZCESA_2022.png
:class-card: map-card

**Métabolite — 788 communes quantifiées.**

Concentration maximale : 6,173 µg/L.
```

```{grid-item-card} 14. Chloridazone desphényl (CLDZ_D)
:img-top: _static/carte_CLDZ_D_2022.png
:class-card: map-card

**Métabolite — 782 communes quantifiées.**

Concentration maximale : 15,17 µg/L.
```

```{grid-item-card} 15. CGA 369873 (DIM1ESA)
:img-top: _static/carte_DIM1ESA_2022.png
:class-card: map-card

**Métabolite — 636 communes quantifiées.**

Concentration maximale : 0,511 µg/L.
```

```{grid-item-card} 16. OXA metolachlore (MTCOXA)
:img-top: _static/carte_MTCOXA_2022.png
:class-card: map-card

**Métabolite — 412 communes quantifiées.**

Concentration maximale : 4 µg/L.
```

````
