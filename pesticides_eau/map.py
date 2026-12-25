"""Cartes Matplotlib des quantifications d'une substance par commune."""

import json
import math
import shutil
import urllib.request
from collections.abc import Callable
from pathlib import Path

import ibis
from ibis import _
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.cm import ScalarMappable
from matplotlib.collections import PatchCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.figure import Figure
from matplotlib.patches import PathPatch
from matplotlib.path import Path as MplPath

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


def _geometry_path(geometry: dict) -> MplPath:
    polygons = [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]
    paths = []
    for polygon in polygons:
        for ring in polygon:
            points = [(float(point[0]), float(point[1])) for point in ring]
            if len(points) < 3:
                continue
            if points[0] != points[-1]:
                points.append(points[0])
            codes = [MplPath.MOVETO] + [MplPath.LINETO] * (len(points) - 2) + [MplPath.CLOSEPOLY]
            paths.append(MplPath(points, codes))
    if not paths:
        msg = "Géométrie communale vide."
        raise ValueError(msg)
    return MplPath.make_compound_path(*paths)


def build_substance_figure(table_path: Path, communes_path: Path, substance: str, annee: int) -> tuple[Figure, int]:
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
    values = []
    for feature in features:
        commune = feature["properties"]["code"]
        if commune in detected.index:
            values.append(float(detected.loc[commune].conc_max))
        elif commune in analyzed.index:
            values.append(-1.0)
        else:
            values.append(0.0)

    transform, colorscale, tickvals, ticktext, log_scale = _color_mapping(values)
    colormap = LinearSegmentedColormap.from_list(
        "pesticides_eau",
        [(float(position), str(color)) for position, color in colorscale],
    )
    norm = Normalize(vmin=0.0, vmax=2.0)
    colors = [colormap(norm(transform(value))) for value in values]
    patches = [PathPatch(_geometry_path(feature["geometry"])) for feature in features]
    collection = PatchCollection(
        patches,
        match_original=False,
        facecolors=colors,
        edgecolors="#ffffff",
        linewidths=0.2,
    )

    figure = Figure(figsize=(12, 9), dpi=100, facecolor="white")
    FigureCanvasAgg(figure)
    ax = figure.add_subplot(111)
    ax.add_collection(collection)
    ax.set_xlim(-6, 10)
    ax.set_ylim(41, 52)
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")

    name = detected.libminparametre.dropna().iloc[0]
    subtitle = f"{len(detected) - len(missing)} communes représentées"
    if missing:
        subtitle += f"\nsur {len(detected)} quantifiées ({len(missing)} hors métropole + Corse)"
    subtitle += "\nCouleur = concentration maximale annuelle"
    if log_scale:
        subtitle += " (échelle log)"
    subtitle += "\nNA = jamais analysé ; 0 quantifié = analysé sans quantification"
    figure.suptitle(f"{name} ({code}) — quantifications en {annee}", fontsize=16, y=0.97)
    figure.text(0.5, 0.90, subtitle, ha="center", va="top", fontsize=11, linespacing=1.4)

    colorbar = figure.colorbar(
        ScalarMappable(norm=norm, cmap=colormap),
        ax=ax,
        fraction=0.035,
        pad=0.02,
    )
    colorbar.set_ticks(tickvals)
    colorbar.set_ticklabels(ticktext)
    colorbar.set_label("Conc. max (µg/L)\néchelle log" if log_scale else "Conc. max (µg/L)")
    figure.subplots_adjust(left=0.02, right=0.88, top=0.76, bottom=0.04)
    return figure, len(missing)


def write_substance_map(
    table_path: Path,
    communes_path: Path,
    substance: str,
    annee: int,
    output: Path,
) -> int:
    """Écrit une carte PNG et retourne le nombre de communes non représentées."""
    if output.suffix.lower() != ".png":
        msg = "Le format de sortie doit être PNG, avec une extension .png."
        raise ValueError(msg)
    figure, missing = build_substance_figure(table_path, communes_path, substance, annee)
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, format="png", dpi=200, facecolor="white")
    return missing
