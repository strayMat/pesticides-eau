# Consignes agents — pesticides-eau

## Notebooks : uniquement en `.py` au format « percent »

Tous les notebooks de ce dépôt vivent dans `notebooks/` sous forme de fichiers **`.py`**
au format Jupytext `py:percent` (cellules délimitées par `# %%`, métadonnées Jupytext en
entête).

- **Aucun fichier `.ipynb`** dans le dépôt : ne créez pas, ne commiteez pas et ne
  régénérez pas de copie `.ipynb`. `notebooks/jupytext.toml` impose `formats =
  "py:percent"` et `.gitignore` ignore `*.ipynb`.
- Pour éditer un notebook, modifiez directement le `.py`.
- Pour exécuter un notebook, utilisez Jupytext sans produire d'`.ipynb` :

  ```bash
  uv run jupytext --to py:percent --execute --run-path . notebooks/<nom>.py
  ```

  ou ouvrez le `.py` directement dans VS Code / Jupyter (extension Jupytext).
- Les sorties persistantes (figures, CSV) vont dans `notebooks/results/`, jamais dans
  des copies `.ipynb`.
