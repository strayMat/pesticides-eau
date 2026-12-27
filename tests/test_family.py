"""Tests des sommes par prélèvement et des classements de familles."""

import json
from pathlib import Path

import ibis
import pytest
from click.testing import CliRunner

from pesticides_eau.captage import find_par_file
from pesticides_eau.cli import cli
from pesticides_eau.constants import DEFAULT_FAMILY_MAP_CODES
from pesticides_eau.family import TOTAL_FAMILY_CODE, build_family_samples, top_family_codes
from pesticides_eau.map import build_family_figure, write_family_map


def _samples(raw_dir: Path):
    con = ibis.duckdb.connect()
    return build_family_samples(
        con,
        [raw_dir / "eaurob-202501", raw_dir / "eaurob-202502"],
        find_par_file(raw_dir / "eaurob-ref"),
        2025,
    )


def test_family_samples_sum_within_each_sample(raw_dir: Path) -> None:
    samples = _samples(raw_dir).execute()
    total = samples[samples["code_famille"] == TOTAL_FAMILY_CODE].set_index("referenceprel")

    assert set(total.index) == {"00100000001", "00100000002", "02A00000003"}
    assert total.loc["00100000001", "valeur"] == pytest.approx(0.35)
    assert total.loc["00100000001", "total_brut_pestot"] == pytest.approx(0.35)
    assert total.loc["00100000001", "n_substances_analysees"] == 2
    assert total.loc["00100000001", "n_substances_quantifiees"] == 2
    assert total.loc["00100000002", "valeur"] == pytest.approx(2.5)
    assert total.loc["00100000002", "n_substances_quantifiees"] == 1
    assert total.loc["02A00000003", "valeur"] == 0
    assert total.loc["02A00000003", "n_substances_quantifiees"] == 0

    family = samples[samples["code_famille"] != TOTAL_FAMILY_CODE].set_index(["referenceprel", "code_famille"])
    assert family.loc[("00100000001", "TR"), "valeur"] == pytest.approx(0.05)
    assert family.loc[("00100000001", "PD"), "valeur"] == pytest.approx(0.3)
    assert family.loc[("00100000002", "TR"), "valeur"] == 0
    assert family.loc[("00100000002", "LC"), "valeur"] == pytest.approx(2.5)
    assert "NP" not in family.index.get_level_values("code_famille")
    assert family["total_brut_pestot"].isna().all()


def test_top_family_codes_uses_quantified_communes_and_deterministic_ties(raw_dir: Path) -> None:
    samples = _samples(raw_dir)
    assert top_family_codes(samples, limit=2) == ["LC", "PD"]
    assert top_family_codes(samples, limit=4) == ["LC", "PD", "TR"]


def _communes_geojson(path: Path) -> None:
    features = []
    for code, nom, lon, lat in [
        ("01001", "Ambérieux", 2.0, 46.0),
        ("2A004", "Ajaccio", 8.7, 41.9),
        ("03003", "Jamais analysé", 3.0, 46.0),
    ]:
        features.append({
            "type": "Feature",
            "properties": {"code": code, "nom": nom},
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[lon, lat], [lon + 0.1, lat], [lon + 0.1, lat + 0.1], [lon, lat + 0.1], [lon, lat]]],
            },
        })
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8")


def test_family_map_uses_sample_sums_and_writes_png(raw_dir: Path, tmp_path: Path) -> None:
    samples_path = tmp_path / "samples.parquet"
    _samples(raw_dir).to_parquet(samples_path)
    communes_path = tmp_path / "communes.geojson"
    _communes_geojson(communes_path)

    figure, missing = build_family_figure(samples_path, communes_path, "TOTAL", 2025)
    assert missing == 0
    assert "Tous les pesticides inclus (TOTAL)" in figure._suptitle.get_text()
    assert "Somme max (µg/L)" in figure.axes[1].get_ylabel()
    assert len(figure.axes[0].collections[0].get_facecolors()) == 3
    assert len({tuple(color) for color in figure.axes[0].collections[0].get_facecolors()}) == 3

    output = tmp_path / "carte_TOTAL_2025.png"
    assert write_family_map(samples_path, communes_path, "TOTAL", 2025, output) == 0
    assert output.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


def test_default_family_map_codes_are_explicit() -> None:
    assert DEFAULT_FAMILY_MAP_CODES == ("LP", "TR", "PD", "OP", "OC")


def test_cartes_familles_cli_writes_parquet_and_copies_maps(raw_dir: Path, tmp_path: Path) -> None:
    communes_path = tmp_path / "communes.geojson"
    _communes_geojson(communes_path)
    output = tmp_path / "familles.parquet"
    maps = tmp_path / "maps"
    copies = tmp_path / "copies"

    result = CliRunner().invoke(
        cli,
        [
            "pipeline-familles-prelevements",
            "--annee",
            "2025",
            "--famille",
            "LC",
            "--famille",
            "PD",
            "--famille",
            "TR",
            "--raw-dir",
            str(raw_dir),
            "--data-dir",
            str(raw_dir / "eaurob-202501"),
            "--data-dir",
            str(raw_dir / "eaurob-202502"),
            "--par",
            str(find_par_file(raw_dir / "eaurob-ref")),
            "--output",
            str(output),
            "--maps-dir",
            str(maps),
            "--maps-dir",
            str(copies),
            "--communes",
            str(communes_path),
        ],
    )

    assert result.exit_code == 0, result.output
    assert output.exists()
    assert "lignes (prélèvement x famille)" in result.output
    for code in ["TOTAL", "LC", "PD", "TR"]:
        name = f"carte_{code}_2025.png"
        assert (maps / name).read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        assert (copies / name).read_bytes() == (maps / name).read_bytes()
