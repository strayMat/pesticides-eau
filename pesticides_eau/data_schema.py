"""Schémas des tables Parquet produites par ``pesticides-captage`` et ``cartes-familles``.

URL des données
---------------
Le jeu source est « Résultats du contrôle sanitaire de l'eau du robinet », publié sur data.gouv.fr :
https://www.data.gouv.fr/datasets/resultats-du-controle-sanitaire-de-leau-du-robinet

Les tables 2022 versionnées sont disponibles aux adresses :
https://github.com/strayMat/pesticides-eau/blob/main/data/pesticides_captage_substance.parquet
https://github.com/strayMat/pesticides-eau/blob/main/data/pesticides_prelevements_familles_2022.parquet

Premier fichier : agrégation par substance
------------------------------------------
Le chemin par défaut est ``data/pesticides_captage_substance.parquet``, produit par
``pesticides-eau pesticides-captage``. Une ligne représente une **commune du captage x année x
substance analysée**, y compris lorsque la substance n'y a jamais été quantifiée. Les trois colonnes
``inseecommune``, ``annee`` et ``cdparametresiseeaux`` forment la clé logique de la table ; il ne
s'agit pas d'une contrainte d'unicité imposée par Parquet.

Les concentrations et les seuils sont exprimés en **µg/L**. Les comptes de prélèvements sont des
nombres distincts de ``referenceprel``. Les seuils DME sont utilisés comme indicateurs sur les eaux
brutes aux captages : ils ne constituent pas un bilan de conformité de l'eau distribuée.

Schéma des colonnes
-------------------
.. list-table::
   :header-rows: 1
   :widths: 25 15 60

   * - Colonne
     - Type
     - Description
   * - ``inseecommune``
     - ``string``
     - Code INSEE sur cinq caractères de la commune du prélèvement, donc de la commune du point de
       surveillance du captage. **Clé logique.** Ce n'est pas nécessairement une commune desservie
       par le captage.
   * - ``annee``
     - ``int32``
     - Année extraite de ``dateprel`` et restreinte aux bornes demandées. **Clé logique.**
   * - ``cdparametresiseeaux``
     - ``string``
     - Code SISE-Eaux de la substance, nettoyé des espaces environnants. **Clé logique.**
   * - ``libminparametre``
     - ``string``
     - Nom court de la substance dans le référentiel PAR.
   * - ``casparam``
     - ``string``
     - Numéro CAS de la substance, nul s'il est absent du référentiel.
   * - ``categorie_2``
     - ``string``
     - ``sub_active`` pour une substance active ou ``metabolite`` pour un métabolite.
   * - ``categorie_3``
     - ``string``
     - ``pertinent``, ``pertinent_par_defaut`` ou ``non_pertinent`` pour un métabolite ; nul pour
       une substance active. Les reclassements DME sont appliqués selon l'année du prélèvement.
   * - ``limite_qualite``
     - ``float64``
     - Seuil de qualité DME applicable à la substance et à l'année. Il est nul pour un métabolite
       non pertinent. La valeur de repli est 0,1 µg/L pour les autres substances.
   * - ``limite_indicative``
     - ``float64``
     - Valeur indicative DME, généralement 0,9 µg/L pour un métabolite non pertinent et nulle sinon.
       Son dépassement n'est pas compté dans ``n_depassements``.
   * - ``valeur_sanitaire``
     - ``float64``
     - Valeur sanitaire DME : Vmax, VST divisée par 0,7 ou, par repli, 0,1/0,7 µg/L. Elle est nulle
       pour un métabolite non pertinent.
   * - ``n_captages``
     - ``int64``
     - Nombre distinct de captages (``cdreseau``) où la substance a été analysée.
   * - ``n_captages_eso``
     - ``int64``
     - Nombre de ces captages dont ``nature_eau`` vaut ``ESO`` (eau souterraine).
   * - ``n_captages_esu``
     - ``int64``
     - Nombre de ces captages dont ``nature_eau`` vaut ``ESU`` (eau de surface).
   * - ``n_prelevements``
     - ``int64``
     - Nombre distinct de prélèvements où la substance a été analysée, après déduplication des
       archives et des résultats répétés.
   * - ``n_prelevements_quantifies``
     - ``int64``
     - Nombre de ces prélèvements avec une valeur strictement positive. Un résultat sous la limite
       de quantification (``rssigne = "<"``) est converti en zéro et n'est donc pas quantifié.
   * - ``n_depassements``
     - ``int64``
     - Nombre de prélèvements dont la valeur est strictement supérieure à ``limite_qualite``. Le
       compte vaut zéro lorsque ce seuil est nul.
   * - ``ratio_depassements``
     - ``float64``
     - Proportion ``n_depassements / n_prelevements``, comprise entre 0 et 1, et non un pourcentage.
   * - ``n_depassements_indicatifs``
     - ``int64``
     - Nombre de prélèvements strictement au-dessus de ``limite_indicative`` ; zéro si ce seuil est nul.
   * - ``n_sup_valeur_sanitaire``
     - ``int64``
     - Nombre de prélèvements strictement au-dessus de ``valeur_sanitaire`` ; zéro si elle est nulle.
   * - ``n_prel_sup_2``
     - ``int64``
     - Nombre de prélèvements strictement au-dessus du seuil eaux brutes de 2 µg/L par substance.
       Ce compteur est indépendant des seuils DME.
   * - ``conc_max``
     - ``float64``
     - Concentration maximale annuelle de la substance dans la commune, zéros de non-quantification
       inclus. Elle vaut zéro si tous les résultats sont sous la limite de quantification.
   * - ``conc_moyenne``
     - ``float64``
     - Moyenne des seules valeurs strictement positives ; nulle si la substance n'a jamais été quantifiée.
   * - ``codes_bss``
     - ``list[string]``
     - Liste triée et dédupliquée des codes BSS/BRGM non nuls des captages où la substance a été analysée.

Second fichier : sommes par prélèvement et famille
--------------------------------------------------
Le chemin 2022 est ``data/pesticides_prelevements_familles_2022.parquet``, produit par
``pesticides-eau cartes-familles``. Une ligne représente un **prélèvement x famille PAR présente** ;
une ligne supplémentaire ``TOTAL`` est produite pour chaque prélèvement ayant au moins un résultat
pour une substance incluse. Un prélèvement sans aucune substance incluse est donc absent du fichier.
La clé logique est ``(referenceprel, code_famille)``.

Avant les sommes, les résultats répétés d'une même substance dans un prélèvement sont dédupliqués par
leur maximum. Les valeurs ``<`` sont mises à zéro et les ng/L convertis en µg/L en divisant par 1000.
Les substances sont ensuite additionnées **dans chaque prélèvement**, séparément pour chaque famille
et pour ``TOTAL``. Ce total inclut toutes les substances retenues par le filtre PAR du pipeline, y
compris les métabolites non pertinents ``LN``. Les cartes prennent ensuite le maximum annuel de ces
sommes dans chaque commune : elles ne somment pas les maxima annuels déjà calculés par substance.
Les cartes produites par défaut sont ``TOTAL``, ``LP``, ``TR``, ``PD``, ``OP`` et ``OC``. Ce choix
d'affichage ne retire aucune famille du Parquet et ne modifie pas ``TOTAL`` : ``LN`` y reste notamment
incluse, sans carte par défaut. L'option ``--famille`` de la CLI permet de choisir une autre liste.

.. list-table::
   :header-rows: 1
   :widths: 25 15 60

   * - Colonne
     - Type
     - Description
   * - ``referenceprel``
     - ``string``
     - Identifiant SISE-Eaux du prélèvement. **Clé logique**, avec ``code_famille``.
   * - ``inseecommune``
     - ``string``
     - Code INSEE sur cinq caractères de la commune du point de surveillance du captage.
   * - ``annee``
     - ``int32``
     - Année extraite de ``dateprel`` ; le fichier versionné ne contient que 2022.
   * - ``code_famille``
     - ``string``
     - Code de la famille PAR ou ``TOTAL`` pour tous les pesticides inclus. **Clé logique.**
   * - ``famille``
     - ``string``
     - Libellé PAR de la famille, ou « Tous les pesticides inclus » pour ``TOTAL``.
   * - ``valeur``
     - ``float64``
     - Somme en µg/L des substances incluses dans le prélèvement pour cette famille, ou pour toutes
       les familles lorsque ``code_famille = "TOTAL"``. Les non-quantifications valent zéro.
   * - ``n_substances_analysees``
     - ``int64``
     - Nombre de substances incluses distinctes ayant un résultat dans ce prélèvement pour la ligne.
       Ce n'est pas le nombre de tous les paramètres analysés, tous pesticides et autres substances
       confondus.
   * - ``n_substances_quantifiees``
     - ``int64``
     - Nombre de ces substances dont la valeur convertie est strictement positive.
   * - ``total_brut_pestot``
     - ``float64``
     - Maximum du paramètre agrégé brut ``PESTOT`` dans le prélèvement, en µg/L. Renseigné uniquement
       sur les lignes ``TOTAL`` si ce paramètre existe ; nul sur les lignes de famille et en son
       absence. Conservé pour audit, il n'alimente pas les cartes car sa couverture et ses valeurs
       peuvent diverger du total recalculé.

Limites des schémas
-------------------
La première table est agrégée **par substance** et ne contient pas les sommes de 0,5 µg/L pour l'eau
distribuée ou de 5 µg/L pour les eaux brutes. Le second fichier calcule des sommes par prélèvement,
mais ce sont des indicateurs d'exposition sur les eaux brutes aux captages, pas un bilan réglementaire
de conformité de l'eau distribuée. Aucun des deux fichiers ne contient les coordonnées des captages,
qui ne sont pas diffusées en open data.
"""
