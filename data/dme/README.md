# Référence « Dans mon eau »

`references_dme_v2_14112025.csv` contient les substances actives et les métabolites de pesticides utilisés par la méthodologie **Dans mon eau**, version 2 du 14 novembre 2025.

## Sources

- [Méthodologie Dans mon eau, version 2 du 14 novembre 2025](https://dansmoneau.fr/wp-content/uploads/sites/37/2025/11/methodologie-dme_v2_14112025.pdf), pages 8 à 18.
- [Référentiel `references_generations_futures.csv` du projet Data For Good](https://github.com/dataforgoodfr/13_pollution_eau/blob/e4fe9f20836460ec4b45d1fa6884dfff13c98e5e/dbt_/seeds/references_generations_futures.csv), commit `e4fe9f20836460ec4b45d1fa6884dfff13c98e5e` (14 octobre 2025), version alors en vigueur pour la méthodologie citée.
- Le paramètre `124TAZ` (1,2,4-triazole, Vmax Anses 2025 de 51 µg/L), mentionné dans la méthodologie mais absent du référentiel à ce commit, est complété depuis [la version courante du référentiel](https://github.com/dataforgoodfr/13_pollution_eau/blob/main/dbt_/seeds/references_generations_futures.csv).

## Transformation

Le fichier conserve uniquement les paramètres `pesticide` ayant une sous-catégorie `sub_active` ou `metabolite`, à l’exclusion des totaux `PESTOT`, `TOTALPESTICIDE` et `TOTALPESTICIDEALL`. Les colonnes sont renommées et limitées à l’identifiant SISE, au nom, au numéro CAS, aux catégories et aux trois seuils en µg/L :

- `limite_qualite` ;
- `limite_indicative` ;
- `valeur_sanitaire` (colonne `valeur_sanitaire_1` de la source, VST déjà divisées par 0,7 lorsque la méthodologie l’applique).

Les codes absents de cette référence sont classés dans `pesticides_eau/pipeline/captage.py` à partir des familles du référentiel PAR : `LP` = pertinent, `LN` = non pertinent et `LC` = pertinent par défaut. Les seuils de qualité de 0,1 µg/L, indicatif de 0,9 µg/L et sanitaire de 0,1/0,7 µg/L sont alors appliqués selon cette catégorie.

Le projet Data For Good est publié sous licence MIT ; le texte de sa licence est conservé dans `LICENSE-dans-mon-eau.txt`.
