Interface en ligne de commande
==============================

La documentation des commandes est maintenue dans ``pesticides_eau.cli``. Elle est disponible dans le
terminal et reprise ci-dessous par Sphinx autodoc :

.. code-block:: console

   $ pesticides-eau --help
   $ pesticides-eau pipeline-captage-substance --help
   $ pesticides-eau pipeline-captage-familles --help
   $ pesticides-eau plot-carte-substance --help
   $ pesticides-eau plot-carte-famille --help
   $ pesticides-eau plot-resultats-annee --help

.. automodule:: pesticides_eau.cli

Groupe principal
----------------

.. autofunction:: pesticides_eau.cli.cli.callback

Construction de la table des pesticides
---------------------------------------

.. autofunction:: pesticides_eau.cli.pipeline_captage_substance.callback

Construction de la table par famille
------------------------------------

.. autofunction:: pesticides_eau.cli.pipeline_captage_familles.callback

Carte d’une substance
---------------------

.. autofunction:: pesticides_eau.cli.plot_carte_substance.callback

Carte d’une famille ou du total
-------------------------------

.. autofunction:: pesticides_eau.cli.plot_carte_famille.callback

Résultats annuels par famille
-----------------------------

.. autofunction:: pesticides_eau.cli.plot_resultats_annee.callback
