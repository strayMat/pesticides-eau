import json
from pathlib import Path

import ibis
import pandas as pd
import pytest
from click.testing import CliRunner

from pesticides_eau.analysis.map import _color_mapping, build_family_figure, build_substance_figure, write_family_map
from pesticides_eau.cli import cli
from pesticides_eau.constants import DEFAULT_FAMILY_MAP_CODES
from pesticides_eau.pipeline.captage import build_pesticides_captage_famille, find_par_file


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
            "pipeline-captage-substance",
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
    output = tmp_path / "carte.png"
    _table_2025(raw_dir, table)
    _communes_geojson(communes)

    result = CliRunner().invoke(
        cli,
        [
            "plot-carte-substance",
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
    assert output.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    figure, _ = build_substance_figure(table, communes, "ATRZ", 2025)
    ax = figure.axes[0]
    assert "Atrazine (ATRZ)" in figure._suptitle.get_text()
    assert len(ax.collections) == 1
    assert len(ax.collections[0].get_paths()) == 3


def test_carte_substance_refuse_html(raw_dir: Path, tmp_path: Path) -> None:
    table = tmp_path / "table.parquet"
    communes = tmp_path / "communes.geojson"
    output = tmp_path / "carte.html"
    _table_2025(raw_dir, table)
    _communes_geojson(communes)

    result = CliRunner().invoke(
        cli,
        [
            "plot-carte-substance",
            "ATRZ",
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
    assert result.exit_code == 1
    assert "Le format de sortie doit être PNG" in result.output
    assert not output.exists()


def test_carte_substance_sans_quantification(raw_dir: Path, tmp_path: Path) -> None:
    table = tmp_path / "table.parquet"
    communes = tmp_path / "communes.geojson"
    _table_2025(raw_dir, table)
    _communes_geojson(communes)

    result = CliRunner().invoke(
        cli,
        [
            "plot-carte-substance",
            "ATRZ",
            "--annee",
            "2022",
            "--input",
            str(table),
            "--communes",
            str(communes),
            "--output",
            str(tmp_path / "carte.png"),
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
    figure.canvas.draw()
    colors = figure.axes[0].collections[0].get_facecolors()
    assert len(colors) == 3
    assert len({tuple(color) for color in colors}) == 3
    labels = [tick.get_text() for tick in figure.axes[1].get_yticklabels()]
    assert labels[:2] == ["NA", "0 quantifié"]


def _famille(raw_dir: Path, start: int = 2010, end: int = 2025):
    con = ibis.duckdb.connect()
    return build_pesticides_captage_famille(
        con,
        [raw_dir / "eaurob-202501", raw_dir / "eaurob-202502"],
        find_par_file(raw_dir / "eaurob-ref"),
        start,
        end,
    )


def test_family_map_uses_family_table_and_writes_png(raw_dir: Path, tmp_path: Path) -> None:
    famille_path = tmp_path / "famille.parquet"
    _famille(raw_dir).to_parquet(famille_path)
    communes_path = tmp_path / "communes.geojson"
    _communes_geojson(communes_path)

    figure, missing = build_family_figure(famille_path, communes_path, "TOTAL", 2025)
    assert missing == 0
    assert "Tous les pesticides inclus (TOTAL)" in figure._suptitle.get_text()
    assert "Somme max (µg/L)" in figure.axes[1].get_ylabel()
    assert len(figure.axes[0].collections[0].get_facecolors()) == 3
    assert len({tuple(color) for color in figure.axes[0].collections[0].get_facecolors()}) == 3

    output = tmp_path / "carte_TOTAL_2025.png"
    assert write_family_map(famille_path, communes_path, "TOTAL", 2025, output) == 0
    assert output.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


def test_default_family_map_codes_are_explicit() -> None:
    assert DEFAULT_FAMILY_MAP_CODES == ("LP", "LN", "TR", "PD", "LC", "AM", "US")


def test_cartes_familles_cli_writes_png(raw_dir: Path, tmp_path: Path) -> None:
    famille_path = tmp_path / "famille.parquet"
    _famille(raw_dir).to_parquet(famille_path)
    communes_path = tmp_path / "communes.geojson"
    _communes_geojson(communes_path)
    output = tmp_path / "carte_LC_2025.png"

    result = CliRunner().invoke(
        cli,
        [
            "plot-carte-famille",
            "lc",
            "--annee",
            "2025",
            "--input",
            str(famille_path),
            "--communes",
            str(communes_path),
            "--output",
            str(output),
        ],
    )

    assert result.exit_code == 0, result.output
    assert output.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
    assert "Carte PNG écrite" in result.output
