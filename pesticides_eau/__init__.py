"""Construction de données d'exposition aux pesticides dans les eaux brutes aux captages.

Le paquet télécharge les archives SISE-Eaux, sélectionne les pesticides, applique les catégories et
seuils « Dans mon eau » avec repli sur le référentiel PAR, puis agrège les résultats par commune du
captage x année x substance. Il additionne aussi les substances dans chaque prélèvement pour le total
et les familles PAR. Il produit des cartes PNG des maxima annuels communaux de ces deux grains.

La référence générée depuis ces docstrings est publiée à l'adresse :
https://straymat.github.io/pesticides-eau/api.html

Le schéma de la table produite et les URL des données sont dans :mod:`pesticides_eau.data_schema` ;
le pipeline de sélection est dans :mod:`pesticides_eau.pipeline.captage` et la CLI dans
:mod:`pesticides_eau.cli`.
"""
