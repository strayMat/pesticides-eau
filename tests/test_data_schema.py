"""Vérifie que les docstrings publiques restent synchronisées avec le pipeline et la CLI."""

from pathlib import Path

import ibis
from click.testing import CliRunner

from pesticides_eau import data_schema
from pesticides_eau.cli import cli
from pesticides_eau.pipeline.captage import (
    build_pesticides_captage_famille,
    build_pesticides_captage_substance,
    find_par_file,
)


def test_data_schema_docstring_covers_source_urls_and_output_columns(raw_dir: Path) -> None:
    """Les deux grains et toutes leurs colonnes sont documentés dans le module public."""
    con = ibis.duckdb.connect()
    dirs = [raw_dir / "eaurob-202501", raw_dir / "eaurob-202502"]
    par = find_par_file(raw_dir / "eaurob-ref")
    table = build_pesticides_captage_substance(con, dirs, par, 2010, 2025)
    famille = build_pesticides_captage_famille(con, dirs, par, 2010, 2025)
    documentation = data_schema.__doc__ or ""

    assert "https://www.data.gouv.fr/datasets/resultats-du-controle-sanitaire-de-leau-du-robinet" in documentation
    assert (
        "https://github.com/strayMat/pesticides-eau/blob/main/data/processed/pesticides_captage_substance.parquet"
        in documentation
    )
    assert (
        "https://github.com/strayMat/pesticides-eau/blob/main/data/processed/pesticides_captage_famille_2022.parquet"
        in documentation
    )
    assert "pesticides_prelevements_familles" not in documentation
    for column in [*table.columns, *famille.columns]:
        assert f"``{column}``" in documentation
    for column in ["code_famille", "valeur", "n_substances_analysees", "n_substances_quantifiees", "total_brut_pestot"]:
        assert f"``{column}``" not in documentation
    assert "TOTAL" in documentation
    assert "métabolites non pertinents ``LN``" in documentation


def test_cli_help_documents_pesticide_filter_and_schema_url() -> None:
    result = CliRunner().invoke(cli, ["pipeline-captage-substance", "--help"])
    output = " ".join(result.output.split())

    assert result.exit_code == 0
    assert "CAP_PLV" in output
    assert "CAP_RES" in output
    assert "PESTICIDES" in output
    assert "jointure interne" in output
    assert "https://straymat.github.io/pesticides-eau/data_schema.html" in output


def test_cli_help_documents_family_total_and_map() -> None:
    pipeline = " ".join(
        CliRunner().invoke(cli, ["pipeline-captage-familles", "--help"]).output.split()
    )
    assert "TOTAL" in pipeline
    assert "conc_somme_max" in pipeline
    assert "métabolites non pertinents ``LN``" in pipeline

    result = CliRunner().invoke(cli, ["plot-carte-famille", "--help"])
    output = " ".join(result.output.split())
    assert result.exit_code == 0
    assert "conc_somme_max" in output
    assert "TOTAL" in output
    assert "métabolites non pertinents" in output
    assert "LN" in output
    assert "LP, TR, PD, OP, OC" in output
    assert "https://straymat.github.io/pesticides-eau/data_schema.html" in output.replace("- ", "-")
