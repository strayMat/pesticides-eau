from pathlib import Path

import ibis
import pandas as pd
import pytest
from click.testing import CliRunner

from pesticides_eau.cli import cli
from pesticides_eau.pipeline.captage import (
    build_pesticides_captage_famille,
    build_pesticides_captage_substance,
    find_par_file,
    read_pesticides_ref,
)
from pesticides_eau.pipeline.download import REF_PATTERN, RESOURCE_PATTERN


def _build(raw_dir: Path, start: int = 2010, end: int = 2025) -> pd.DataFrame:
    con = ibis.duckdb.connect()
    dirs = [raw_dir / "eaurob-202501", raw_dir / "eaurob-202502"]
    par = find_par_file(raw_dir / "eaurob-ref")
    return (
        build_pesticides_captage_substance(con, dirs, par, start, end)
        .to_pandas()
        .set_index(["inseecommune", "annee", "cdparametresiseeaux"])
    )


def test_grain_commune_annee_substance(raw_dir: Path) -> None:
    df = _build(raw_dir)
    assert set(df.index) == {
        ("01001", 2024, "ATRZ"),
        ("01001", 2025, "AMPA"),
        ("01001", 2025, "ATRZ"),
        ("01001", 2025, "GPST"),
        ("2A004", 2022, "ESAMTC"),
        ("2A004", 2025, "ESAMTC"),
    }


def test_substance_active(raw_dir: Path) -> None:
    df = _build(raw_dir)
    row = df.loc[("01001", 2025, "GPST")]
    assert row.libminparametre == "Glyphosate"
    assert row.casparam == "1071-83-6"
    assert row.categorie_2 == "sub_active"
    assert pd.isna(row.categorie_3)
    assert row.limite_qualite == 0.1
    assert pd.isna(row.limite_indicative)
    assert row.valeur_sanitaire == 1100
    assert row.n_prelevements == 1
    assert row.n_prelevements_quantifies == 1
    assert row.n_depassements == 1
    assert row.ratio_depassements == 1
    assert row.n_sup_valeur_sanitaire == 0
    assert row.n_prel_sup_2 == 0
    assert row.conc_max == pytest.approx(0.3)
    assert row.conc_moyenne == pytest.approx(0.3)


def test_metabolite_non_pertinent(raw_dir: Path) -> None:
    df = _build(raw_dir)
    row = df.loc[("01001", 2025, "AMPA")]
    assert row.categorie_2 == "metabolite"
    assert row.categorie_3 == "non_pertinent"
    assert pd.isna(row.limite_qualite)
    assert row.limite_indicative == 0.9
    assert pd.isna(row.valeur_sanitaire)
    assert row.n_depassements == 0
    assert row.ratio_depassements == 0
    assert row.n_depassements_indicatifs == 1
    assert row.n_sup_valeur_sanitaire == 0
    assert row.n_prel_sup_2 == 1
    assert row.conc_max == pytest.approx(2.5)


def test_reclassement_annuel_metabolite(raw_dir: Path) -> None:
    df = _build(raw_dir)
    avant = df.loc[("2A004", 2022, "ESAMTC")]
    assert avant.categorie_3 == "pertinent"
    assert avant.limite_qualite == 0.1
    assert pd.isna(avant.limite_indicative)
    assert avant.valeur_sanitaire == pytest.approx(0.1 / 0.7)
    assert avant.n_depassements == 1
    assert avant.n_sup_valeur_sanitaire == 1
    assert avant.n_depassements_indicatifs == 0

    apres = df.loc[("2A004", 2025, "ESAMTC")]
    assert apres.categorie_3 == "non_pertinent"
    assert pd.isna(apres.limite_qualite)
    assert apres.limite_indicative == 0.9
    assert pd.isna(apres.valeur_sanitaire)
    assert apres.n_prelevements_quantifies == 0
    assert apres.conc_max == 0
    assert pd.isna(apres.conc_moyenne)


def test_doublons_et_valeurs_multiples(raw_dir: Path) -> None:
    df = _build(raw_dir)
    row = df.loc[("01001", 2025, "ATRZ")]
    assert row.n_captages == 2
    assert (row.n_captages_eso, row.n_captages_esu) == (1, 1)
    assert row.n_prelevements == 2
    assert row.n_prelevements_quantifies == 1
    assert row.n_depassements == 0
    assert row.conc_max == pytest.approx(0.05)
    assert row.conc_moyenne == pytest.approx(0.05)
    assert list(row.codes_bss) == ["06754X0071"]

    gpst = df.loc[("01001", 2025, "GPST")]
    assert gpst.n_prelevements == 1
    assert gpst.conc_max == pytest.approx(0.3)


def test_reference_dme_et_repli_par(raw_dir: Path) -> None:
    con = ibis.duckdb.connect()
    ref = read_pesticides_ref(con, find_par_file(raw_dir / "eaurob-ref")).to_pandas().set_index("cdparametresiseeaux")
    assert ref.loc["ALDR", "limite_qualite"] == 0.03
    assert ref.loc["ALDR", "valeur_sanitaire"] == 0.03
    assert ref.loc["NEWLC", "categorie_2"] == "metabolite"
    assert ref.loc["NEWLC", "categorie_3"] == "pertinent_par_defaut"
    assert ref.loc["NEWLC", "limite_qualite"] == 0.1
    assert ref.loc["NEWLC", "valeur_sanitaire"] == pytest.approx(0.1 / 0.7)
    assert "PESTOT" not in ref.index
    assert "NO3" not in ref.index


def test_year_filter(raw_dir: Path) -> None:
    df = _build(raw_dir, start=2025)
    assert len(df) == 4
    assert all(annee == 2025 for _, annee, _ in df.index)


def test_cli_two_months_offline(raw_dir: Path, tmp_path: Path) -> None:
    out = tmp_path / "out.parquet"
    result = CliRunner().invoke(
        cli,
        [
            "pipeline-captage-substance",
            "--months",
            "202501",
            "--months",
            "202502",
            "--raw-dir",
            str(raw_dir),
            "--offline",
            "--output",
            str(out),
        ],
    )
    assert result.exit_code == 0, result.output
    df = pd.read_parquet(out)
    assert sorted(df.inseecommune.unique()) == ["01001", "2A004"]
    assert len(df) == 4
    assert set(df.cdparametresiseeaux) == {"AMPA", "ATRZ", "GPST", "ESAMTC"}


def test_resource_pattern() -> None:
    assert RESOURCE_PATTERN.search("eaurob-2024.zip").group(1) == "2024"
    assert RESOURCE_PATTERN.search("eaurob-202601.zip").group(1) == "202601"
    assert RESOURCE_PATTERN.search("eaurob-ref-20260812.zip") is None
    assert REF_PATTERN.search("eaurob-ref-20260812.zip").group(1) == "20260812"


def _build_famille(raw_dir: Path, start: int = 2010, end: int = 2025) -> pd.DataFrame:
    con = ibis.duckdb.connect()
    dirs = [raw_dir / "eaurob-202501", raw_dir / "eaurob-202502"]
    par = find_par_file(raw_dir / "eaurob-ref")
    return (
        build_pesticides_captage_famille(con, dirs, par, start, end)
        .to_pandas()
        .set_index(["inseecommune", "annee", "cdfamilleparam"])
    )


def test_grain_commune_annee_famille(raw_dir: Path) -> None:
    df = _build_famille(raw_dir)
    assert set(df.index) == {
        ("01001", 2024, "TR"),
        ("01001", 2024, "TOTAL"),
        ("01001", 2025, "TR"),
        ("01001", 2025, "PD"),
        ("01001", 2025, "LC"),
        ("01001", 2025, "TOTAL"),
        ("2A004", 2022, "LP"),
        ("2A004", 2022, "TOTAL"),
        ("2A004", 2025, "LP"),
        ("2A004", 2025, "TOTAL"),
    }


def test_famille_libelle(raw_dir: Path) -> None:
    df = _build_famille(raw_dir)
    row = df.loc[("01001", 2025, "TR")]
    assert row.libfamilleparam == "PESTICIDES TRIAZINES"


def test_famille_aggregation_comptes(raw_dir: Path) -> None:
    df = _build_famille(raw_dir)
    row = df.loc[("01001", 2025, "TR")]
    assert row.n_captages == 2
    assert (row.n_captages_eso, row.n_captages_esu) == (1, 1)
    assert row.n_prelevements == 2
    assert row.n_prelevements_quantifies == 1
    assert row.n_depassements == 0
    assert row.conc_max == pytest.approx(0.05)


def test_famille_metabolite_non_pertinent(raw_dir: Path) -> None:
    df = _build_famille(raw_dir)
    row = df.loc[("01001", 2025, "LC")]
    assert row.libfamilleparam.startswith("MÉTABOLITES")
    assert row.n_prelevements == 1
    assert row.n_prelevements_quantifies == 1
    assert row.n_depassements == 0
    assert row.n_depassements_indicatifs == 1
    assert row.conc_max == pytest.approx(2.5)
    assert row.conc_somme_max == pytest.approx(2.5)


def test_famille_concentration_somme(raw_dir: Path) -> None:
    df = _build_famille(raw_dir)
    row = df.loc[("01001", 2025, "PD")]
    assert row.libfamilleparam == "PESTICIDES DIVERS"
    assert row.n_prelevements == 1
    assert row.n_substances_max == 1
    assert row.conc_max == pytest.approx(0.3)
    assert row.conc_somme_max == pytest.approx(0.3)


def test_famille_reclassement_annuel(raw_dir: Path) -> None:
    df = _build_famille(raw_dir)
    avant = df.loc[("2A004", 2022, "LP")]
    assert avant.n_depassements == 1
    assert avant.n_sup_valeur_sanitaire == 1

    apres = df.loc[("2A004", 2025, "LP")]
    assert apres.n_prelevements_quantifies == 0
    assert apres.n_depassements == 0
    assert apres.conc_max == 0


def test_famille_total_somme_par_prelevement(raw_dir: Path) -> None:
    df = _build_famille(raw_dir)
    total_2025 = df.loc[("01001", 2025, "TOTAL")]
    assert total_2025.libfamilleparam == "Tous les pesticides inclus"
    assert total_2025.n_captages == 2
    assert total_2025.n_prelevements == 2
    assert total_2025.n_prelevements_quantifies == 2
    assert total_2025.n_substances_max == 2
    assert total_2025.conc_max == pytest.approx(2.5)
    assert total_2025.conc_somme_max == pytest.approx(2.5)
    assert total_2025.n_depassements == 1
    assert total_2025.n_depassements_indicatifs == 1
    assert total_2025.n_sup_valeur_sanitaire == 0

    assert df.loc[("01001", 2024, "TOTAL")].conc_somme_max == pytest.approx(1.0)
    assert df.loc[("2A004", 2022, "TOTAL")].conc_somme_max == pytest.approx(0.2)
    total_2025_corse = df.loc[("2A004", 2025, "TOTAL")]
    assert total_2025_corse.n_prelevements == 1
    assert total_2025_corse.n_prelevements_quantifies == 0
    assert total_2025_corse.conc_max == 0
    assert total_2025_corse.conc_somme_max == 0


def test_cli_familles_offline(raw_dir: Path, tmp_path: Path) -> None:
    out = tmp_path / "out_famille.parquet"
    result = CliRunner().invoke(
        cli,
        [
            "pipeline-captage-familles",
            "--months",
            "202501",
            "--months",
            "202502",
            "--raw-dir",
            str(raw_dir),
            "--offline",
            "--output",
            str(out),
        ],
    )
    assert result.exit_code == 0, result.output
    df = pd.read_parquet(out)
    assert sorted(df.inseecommune.unique()) == ["01001", "2A004"]
    assert set(df.cdfamilleparam) == {"TR", "PD", "LC", "LP", "TOTAL"}
    assert "libfamilleparam" in df.columns
