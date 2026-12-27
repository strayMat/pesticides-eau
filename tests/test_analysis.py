"""Vérifie que l'audit PAR et le pipeline appliquent exactement le même filtre."""

from pathlib import Path

import ibis

from pesticides_eau.analysis.utils import audit_pesticides_ref, format_audit_summary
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
