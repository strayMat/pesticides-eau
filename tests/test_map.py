import json
from pathlib import Path

from click.testing import CliRunner

from pesticides_eau.cli import cli


def _communes_geojson(path: Path) -> None:
    features = []
    for code, nom, lon, lat in [("01001", "Ambérieux", 2.0, 46.0), ("2A004", "Ajaccio", 8.7, 41.9)]:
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
    assert "Non quantifi\\u00e9 en 2025" in html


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
