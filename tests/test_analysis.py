"""Vérifie que l'audit PAR et le pipeline appliquent exactement le même filtre."""

from pathlib import Path

import ibis
import pandas as pd
from click.testing import CliRunner

from pesticides_eau.analysis.utils import audit_pesticides_ref, format_audit_summary
from pesticides_eau.cli import cli
from pesticides_eau.pipeline.captage import find_par_file, read_pesticides_ref


def test_audit_matches_pipeline_inclusion(raw_dir: Path) -> None:
    con = ibis.duckdb.connect()
    par_path = find_par_file(raw_dir / "eaurob-ref")
    audit = audit_pesticides_ref(con, par_path).execute().set_index("code_sise")
    reference = read_pesticides_ref(con, par_path).execute()

    assert set(audit[audit["inclus"]].index) == set(reference["cdparametresiseeaux"])
    assert list(audit.columns) == ["substance", "code_famille", "famille", "inclus", "motif"]
    expected = {
        "ATRZ": (True, "famille PESTICIDES"),
        "AMPA": (True, "famille métabolite"),
        "ESAMTC": (True, "famille métabolite"),
        "PESTOT": (False, "code agrégat exclu"),
        "NO3": (False, "hors périmètre"),
    }
    for code, (inclus, motif) in expected.items():
        assert bool(audit.loc[code, "inclus"]) is inclus
        assert audit.loc[code, "motif"] == motif


def test_format_audit_summary(raw_dir: Path) -> None:
    con = ibis.duckdb.connect()
    par_path = find_par_file(raw_dir / "eaurob-ref")
    audit = audit_pesticides_ref(con, par_path).execute()

    assert format_audit_summary(audit, par_path) == (
        f"6 paramètres inclus, 2 paramètres exclus.\nSource : {par_path}"
    )


def test_plot_resultats_annee_cli_writes_csv_and_figures(tmp_path: Path) -> None:
    input_dir = tmp_path / "processed"
    input_dir.mkdir()
    frames = []
    for annee in (2021, 2022):
        for code, libelle, quantifiees in (("LP", "MÉTABOLITES PERTINENTS", [1, 0]), ("TR", "PESTICIDES TRIAZINES", [0, 0])):
            frames.append(
                pd.DataFrame(
                    {
                        "annee": [annee, annee],
                        "inseecommune": ["01001", "01002"],
                        "cdfamilleparam": [code, code],
                        "libfamilleparam": [libelle, libelle],
                        "n_prelevements_quantifies": quantifiees,
                        "conc_somme_max": [0.5, 0.0],
                    }
                )
            )
        pd.concat(frames[-2:], ignore_index=True).to_parquet(
            input_dir / f"pesticides_captage_famille_{annee}.parquet"
        )
    output_dir = tmp_path / "results"
    result = CliRunner().invoke(
        cli,
        ["plot-resultats-annee", "--input-dir", str(input_dir), "--output-dir", str(output_dir)],
    )

    assert result.exit_code == 0, result.output
    assert (output_dir / "familles_agregees_par_annee.csv").exists()
    assert (output_dir / "scatter_line_familles_part_communes_quantifiees.png").exists()
    assert (output_dir / "scatter_line_familles_conc_somme_max.png").exists()
