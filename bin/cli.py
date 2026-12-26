#! /usr/bin/env python
"""Lanceur historique du script ``bin/cli.py`` vers :func:`pesticides_eau.cli.cli`.

L'installation console recommandée reste ``pesticides-eau``, déclarée dans ``pyproject.toml``.
"""

from pesticides_eau.cli import cli

if __name__ == "__main__":
    cli()
