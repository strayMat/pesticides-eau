Interface en ligne de commande
==============================

La documentation des commandes est maintenue dans ``pesticides_eau.cli``. Elle est disponible dans le
terminal et reprise ci-dessous par Sphinx autodoc :

.. code-block:: console

   $ pesticides-eau --help
   $ pesticides-eau pipeline-captage-substance --help
   $ pesticides-eau familles-pesticides --help
   $ pesticides-eau pipeline-familles-prelevements --help
   $ pesticides-eau plot-carte-substance --help

.. automodule:: pesticides_eau.cli

Groupe principal
----------------

.. autofunction:: pesticides_eau.cli.cli.callback

Construction de la table des pesticides
---------------------------------------

.. autofunction:: pesticides_eau.cli.pipeline_captage_substance.callback

Audit des familles du référentiel PAR
-------------------------------------

.. autofunction:: pesticides_eau.cli.familles_pesticides.callback

Sommes et cartes par famille
----------------------------

.. autofunction:: pesticides_eau.cli.pipeline_familles_prelevements.callback

Carte d’une substance
---------------------

.. autofunction:: pesticides_eau.cli.plot_carte_substance.callback
