"""Cartes Plotly des quantifications d'une substance par commune."""

import json
import math
import shutil
import urllib.request
from collections.abc import Callable
from pathlib import Path

import ibis
import plotly.graph_objects as go
from ibis import _

from pesticides_eau.constants import COMMUNES_GEOJSON_URL


def _simplify_ring(ring: list, tolerance: float = 0.01) -> list:
    points = [[round(value, 3) for value in point] for point in ring]
    if len(points) <= 4:
        return points
    closed = points[0] == points[-1]
    candidates = points[:-1] if closed else points
    simplified = [candidates[0]]
    for point in candidates[1:]:
        previous = simplified[-1]
        distance_squared = (point[0] - previous[0]) ** 2 + (point[1] - previous[1]) ** 2
        if distance_squared >= tolerance**2:
            simplified.append(point)
    simplified.append(simplified[0] if closed else candidates[-1])
    if len(simplified) < 4 or len({tuple(point) for point in simplified}) < 3:
        return points
    return simplified


def _simplify_geometry(geometry: dict) -> dict:
    coordinates = geometry["coordinates"]
    if geometry["type"] == "Polygon":
        simplified = [_simplify_ring(ring) for ring in coordinates]
    elif geometry["type"] == "MultiPolygon":
        simplified = [[_simplify_ring(ring) for ring in polygon] for polygon in coordinates]
    else:
        msg = f"Type de géométrie non pris en charge : {geometry['type']}"
        raise ValueError(msg)
    return {"type": geometry["type"], "coordinates": simplified}


def load_communes(path: Path) -> dict:
    """Charge les contours métropole + Corse, avec une précision adaptée à l'affichage national."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(COMMUNES_GEOJSON_URL, timeout=120) as response, path.open("wb") as output:  # noqa: S310
            shutil.copyfileobj(response, output)
    with path.open(encoding="utf-8") as source:
        data = json.load(source)
    features = []
    for feature in data["features"]:
        properties = feature["properties"]
        code = properties["code"]
        geometry = feature.get("geometry")
        if code.startswith(("97", "98")) or not geometry or not geometry.get("coordinates"):
            continue
        features.append({
            "type": "Feature",
            "properties": {"code": code, "nom": properties["nom"]},
            "geometry": _simplify_geometry(geometry),
        })
    return {"type": "FeatureCollection", "features": features}


ColorScale = list[list[float | str]]


def _color_mapping(values: list[float]) -> tuple[Callable[[float], float], ColorScale, list[float], list[str], bool]:
    """Distingue NA, zéro quantifié et concentrations positives sur une échelle logarithmique."""
    positive = [value for value in values if value > 0]
    if not positive:
        msg = "Au moins une concentration positive est nécessaire pour construire l'échelle."
        raise ValueError(msg)
    minimum = min(positive)
    maximum = max(positive)
    log_range = math.log10(maximum / minimum) if maximum > minimum else 0.0

    def transform(value: float) -> float:
        if value < 0:
            return 0.5
        if value == 0:
            return 0.0
        if log_range == 0:
            return 1.0
        return 1.0 + math.log10(value / minimum) / log_range

    def label(position: float) -> str:
        if position == 0:
            return "NA"
        if position == 0.5:
            return "0 quantifié"
        if log_range == 0:
            return f"{minimum:.3g}"
        value = minimum * 10 ** ((position - 1) * log_range)
        return f"{value:.3g}"

    colorscale: ColorScale = [
        [0.0, "#525252"],
        [0.25, "#9ecae1"],
        [0.5, "#440154"],
        [0.625, "#3b528b"],
        [0.75, "#21918c"],
        [0.875, "#fd8d3c"],
        [1.0, "#cb181d"],
    ]
    tickvals = [0.0, 0.5, 1.0, 1.25, 1.5, 1.75, 2.0] if log_range else [0.0, 0.5, 1.0]
    ticktext = [label(position) for position in tickvals]
    return transform, colorscale, tickvals, ticktext, log_range > 0


def build_substance_figure(table_path: Path, communes_path: Path, substance: str, annee: int) -> tuple[go.Figure, int]:
    """Construit la carte et retourne aussi le nombre de communes détectées hors métropole."""
    if not table_path.exists():
        msg = f"Table absente : {table_path}. Exécutez d'abord `pesticides-eau pesticides-captage`."
        raise FileNotFoundError(msg)
    con = ibis.duckdb.connect()
    table = con.read_parquet(table_path)
    code = substance.strip().upper()
    analyzed = (
        table.filter(
            _.cdparametresiseeaux == code,
            _.annee == annee,
        )
        .execute()
        .set_index("inseecommune", drop=False)
    )
    detected = analyzed[analyzed.n_prelevements_quantifies > 0]
    if detected.empty:
        msg = f"Aucune quantification de {code} en {annee} dans {table_path}."
        raise ValueError(msg)

    geojson = load_communes(communes_path)
    features = geojson["features"]
    feature_codes = {feature["properties"]["code"] for feature in features}
    missing = sorted(set(detected.index) - feature_codes)
    z = []
    hover_text = []
    for feature in features:
        properties = feature["properties"]
        commune = properties["code"]
        label = f"<b>{properties['nom']} ({commune})</b>"
        if commune in detected.index:
            row = detected.loc[commune]
            z.append(float(row.conc_max))
            hover_text.append(
                f"{label}<br>Concentration max : {row.conc_max:.3g} µg/L"
                f"<br>Prélèvements quantifiés : {row.n_prelevements_quantifies} / {row.n_prelevements}"
                f"<br>Dépassements du seuil de qualité DME : {row.n_depassements}"
            )
        elif commune in analyzed.index:
            row = analyzed.loc[commune]
            z.append(-1.0)
            hover_text.append(
                f"{label}<br>0 quantifié — analysé mais non quantifié en {annee}"
                f"<br>Prélèvements analysés : {row.n_prelevements}"
            )
        else:
            z.append(0.0)
            hover_text.append(f"{label}<br>NA — aucune analyse de {code} en {annee}")

    transform, colorscale, tickvals, ticktext, log_scale = _color_mapping(z)
    z = [transform(value) for value in z]
    name = detected.libminparametre.dropna().iloc[0]
    figure = go.Figure(
        go.Choropleth(
            geojson=geojson,
            locations=[feature["properties"]["code"] for feature in features],
            featureidkey="properties.code",
            z=z,
            zmin=0,
            zmax=2,
            text=hover_text,
            hoverinfo="text",
            colorscale=colorscale,
            marker={"line": {"color": "#ffffff", "width": 0.2}},
            colorbar={
                "title": "Conc. max (µg/L)<br>échelle log" if log_scale else "Conc. max (µg/L)",
                "tickvals": tickvals,
                "ticktext": ticktext,
            },
        )
    )
    figure.update_geos(
        visible=False,
        scope="europe",
        projection_type="equirectangular",
        lonaxis_range=[-6, 10],
        lataxis_range=[41, 52],
    )
    subtitle = f"{len(detected) - len(missing)} communes représentées"
    if missing:
        subtitle += f" sur {len(detected)} quantifiées ({len(missing)} hors métropole + Corse)"
    subtitle += ", couleur = concentration maximale annuelle"
    if log_scale:
        subtitle += " (échelle log)"
    subtitle += "<br>NA = jamais analysé ; 0 quantifié = analysé sans quantification"
    figure.update_layout(
        title={"text": f"{name} ({code}) — quantifications en {annee}<br><sup>{subtitle}</sup>"},
        width=1200,
        height=900,
        margin={"l": 20, "r": 20, "t": 100, "b": 20},
        paper_bgcolor="white",
    )
    return figure, len(missing)


def write_substance_map(
    table_path: Path,
    communes_path: Path,
    substance: str,
    annee: int,
    output: Path,
) -> int:
    """Écrit une carte HTML autonome et retourne le nombre de communes non représentées."""
    figure, missing = build_substance_figure(table_path, communes_path, substance, annee)
    output.parent.mkdir(parents=True, exist_ok=True)
    html = figure.to_html(include_plotlyjs=True, full_html=True)
    cleaned = "\n".join(line.rstrip() for line in html.splitlines())
    output.write_text(f"{cleaned}\n", encoding="utf-8")
    return missing
