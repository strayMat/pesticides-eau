import json
from pathlib import Path

import pandas as pd
import pytest
from click.testing import CliRunner

from pesticides_eau.cli import cli
from pesticides_eau.map import _color_mapping, build_substance_figure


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
    features.append({
        "type": "Feature",
        "properties": {"code": "99999", "nom": "Sans contour"},
        "geometry": None,
    })
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8")


def _table_2025(raw_dir: Path, output: Path) -> None:
    result = CliRunner().invoke(
        cli,
        [
            "pesticides-captage",
            "--months",
            "202501",
            "--months",
            "202502",
            "--raw-dir",
            str(raw_dir),
            "--offline",
            "--output",
            str(output),
        ],
    )
    assert result.exit_code == 0, result.output


def test_carte_substance_cli(raw_dir: Path, tmp_path: Path) -> None:
    table = tmp_path / "table.parquet"
    communes = tmp_path / "communes.geojson"
    output = tmp_path / "carte.html"
    _table_2025(raw_dir, table)
    _communes_geojson(communes)

    result = CliRunner().invoke(
        cli,
        [
            "carte-substance",
            "atrz",
            "--annee",
            "2025",
            "--input",
            str(table),
            "--communes",
            str(communes),
            "--output",
            str(output),
        ],
    )
    assert result.exit_code == 0, result.output
    html = output.read_text(encoding="utf-8")
    assert "Atrazine (ATRZ)" in html
    assert "Amb\\u00e9rieux (01001)" in html
    assert "Ajaccio (2A004)" in html
    assert "aucune analyse de ATRZ en 2025" in html


def test_carte_substance_sans_quantification(raw_dir: Path, tmp_path: Path) -> None:
    table = tmp_path / "table.parquet"
    communes = tmp_path / "communes.geojson"
    _table_2025(raw_dir, table)
    _communes_geojson(communes)

    result = CliRunner().invoke(
        cli,
        [
            "carte-substance",
            "ATRZ",
            "--annee",
            "2022",
            "--input",
            str(table),
            "--communes",
            str(communes),
            "--output",
            str(tmp_path / "carte.html"),
        ],
    )
    assert result.exit_code == 1
    assert "Aucune quantification de ATRZ en 2022" in result.output


def test_color_mapping_distinguishes_na_zero_quantified_and_positive_values() -> None:
    transform, colorscale, tickvals, ticktext, log_scale = _color_mapping([-1.0, 0.0, 0.001, 0.01, 0.1, 1.0])
    assert transform(-1.0) == 0.5
    assert transform(0.0) == 0.0
    assert transform(0.001) == 1.0
    assert transform(0.01) == pytest.approx(1 + 1 / 3)
    assert transform(0.1) == pytest.approx(1 + 2 / 3)
    assert transform(1.0) == 2.0
    assert colorscale[0][1] == "#525252"
    assert colorscale[1][1] == "#9ecae1"
    assert colorscale[2][1] == "#440154"
    assert colorscale[-1][1] == "#cb181d"
    assert tickvals[:2] == [0.0, 0.5]
    assert ticktext[:2] == ["NA", "0 quantifié"]
    assert log_scale


def test_color_mapping_with_one_positive_value() -> None:
    transform, _, tickvals, ticktext, log_scale = _color_mapping([-1.0, 0.0, 0.05])
    assert transform(-1.0) == 0.5
    assert transform(0.0) == 0.0
    assert transform(0.05) == 1.0
    assert tickvals == [0.0, 0.5, 1.0]
    assert ticktext == ["NA", "0 quantifié", "0.05"]
    assert not log_scale


def test_carte_distinguishes_na_and_zero_quantified(raw_dir: Path, tmp_path: Path) -> None:
    table = tmp_path / "table.parquet"
    communes = tmp_path / "communes.geojson"
    _table_2025(raw_dir, table)
    _communes_geojson(communes)
    frame = pd.read_parquet(table)
    negative = frame[
        (frame.cdparametresiseeaux == "ATRZ") & (frame.inseecommune == "01001") & (frame.annee == 2025)
    ].copy()
    negative["inseecommune"] = "2A004"
    negative["n_prelevements_quantifies"] = 0
    negative["conc_max"] = 0.0
    negative["conc_moyenne"] = float("nan")
    negative["n_depassements"] = 0
    negative["ratio_depassements"] = 0.0
    frame = pd.concat([frame, negative], ignore_index=True)
    frame.to_parquet(table)

    figure, _ = build_substance_figure(table, communes, "ATRZ", 2025)
    trace = figure.data[0]
    assert list(trace.z) == [1.0, 0.5, 0.0]
    assert "0 quantifié" in trace.text[1]
    assert "NA" in trace.text[2]
    assert list(trace.colorbar.ticktext[:2]) == ["NA", "0 quantifié"]
