"""Vérifie que l'audit PAR et le pipeline appliquent exactement le même filtre."""

from pathlib import Path

import ibis
from click.testing import CliRunner

from pesticides_eau.analysis import audit_pesticides_ref
from pesticides_eau.captage import find_par_file, read_pesticides_ref
from pesticides_eau.cli import cli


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


def test_familles_pesticides_cli(raw_dir: Path) -> None:
    par_path = find_par_file(raw_dir / "eaurob-ref")
    result = CliRunner().invoke(cli, ["familles-pesticides", "--par", str(par_path)])

    assert result.exit_code == 0, result.output
    assert "statut" in result.output
    assert "code_famille" in result.output
    assert "PESTOT" in result.output
    assert "code agrégat exclu" in result.output
    assert "NO3" in result.output
    assert "hors périmètre" in result.output
    assert "6 paramètres inclus, 2 paramètres exclus." in result.output
    assert f"Source : {par_path}" in result.output
