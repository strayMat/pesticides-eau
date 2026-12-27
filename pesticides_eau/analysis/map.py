"""Cartes Matplotlib des quantifications d'une substance par commune du captage.

La fonction :func:`write_substance_map` lit le Parquet produit par ``pipeline-captage-substance`` et dessine
la métropole et la Corse. Pour une substance et une année, une commune quantifiée est colorée selon
sa concentration maximale annuelle ; une commune analysée sans quantification est distinguée d'une
commune jamais analysée. Les communes des DROM sont exclues des contours et comptées séparément.

Les couleurs sont une **échelle continue de concentration**, pas les catégories de conformité DME :
gris sombre pour NA, bleu clair pour « 0 quantifié », puis une progression violet → bleu → turquoise
→ orange → rouge pour les valeurs positives. Les valeurs positives sont transformées en logarithme
entre le minimum et le maximum de la carte. Le grain et la signification de ``conc_max`` sont
documentés dans :mod:`pesticides_eau.data_schema`.

Les contours viennent de France GeoJSON et sont simplifiés uniquement pour l'affichage. Le fichier est
téléchargé dans ``data/raw/communes.geojson`` s'il est absent. Source :
https://github.com/gregoiredavid/france-geojson (codes INSEE et tracés IGN/Admin Express 2018 sous
Licence Ouverte).
"""

import json
import math
import shutil
import urllib.request
from collections.abc import Callable
from pathlib import Path

import ibis
import pandas as pd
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
    """Simplifie un anneau polygonal pour l'affichage sans modifier les données source.

    Les coordonnées sont arrondies à trois décimales. Les points consécutifs plus proches que
    ``tolerance`` sont fusionnés, tout en conservant le premier, le dernier et la fermeture de l'anneau.
    Un anneau de quatre positions ou moins, ou dont la simplification deviendrait invalide, est renvoyé
    dans sa version arrondie sans suppression de points.
    """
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
    """Simplifie chaque anneau d'un Polygon ou MultiPolygon GeoJSON.

    Raises:
        ValueError: si le type de géométrie n'est pas ``Polygon`` ou ``MultiPolygon``.
    """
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
    """Charge et simplifie les contours de la métropole et de la Corse.

    Args:
        path: Cache GeoJSON local. S'il est absent, son dossier parent est créé et le fichier est
            téléchargé depuis ``COMMUNES_GEOJSON_URL``.

    Returns:
        Une FeatureCollection GeoJSON. Les features sans géométrie ou sans coordonnées et les codes
        commençant par ``97`` ou ``98`` (DROM) sont exclus. Seules les propriétés ``code`` et ``nom``
        sont conservées.

    Raises:
        ValueError: si une géométrie conservée n'est ni un Polygon ni un MultiPolygon.
    """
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
    """Construit la transformation et la palette de concentration d'une carte.

    Les valeurs négatives sont les sentinelles internes « analysé sans quantification » et valent 0,5
    après transformation ; zéro signifie « jamais analysé » et reste à 0. Les valeurs strictement
    positives sont projetées entre 1 et 2 avec
    ``1 + log10(valeur / minimum) / log10(maximum / minimum)``. Si toutes les valeurs positives sont
    identiques, elles sont projetées à 1 et l'échelle n'est pas logarithmique.

    Args:
        values: Concentrations positives et sentinelles négatives/zéro de toutes les communes.

    Returns:
        Un tuple ``(transform, colorscale, tickvals, ticktext, log_scale)`` contenant la fonction de
        transformation, les positions et couleurs de la palette, les graduations, leurs libellés et
        l'indicateur d'échelle logarithmique.

    Raises:
        ValueError: si aucune concentration strictement positive n'est fournie.

    Note:
        Cette palette continue ne représente ni les seuils DME ni une conformité sanitaire.
    """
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
    """Convertit un Polygon ou MultiPolygon GeoJSON en chemin composé Matplotlib.

    Chaque anneau est fermé si nécessaire. Les géométries sans coordonnées exploitables produisent une
    ``ValueError`` plutôt qu'un polygone vide silencieux.
    """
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


def _build_commune_figure(
    analyzed: pd.DataFrame,
    detected: pd.DataFrame,
    communes_path: Path,
    title: str,
    value_label: str,
    colorbar_label: str,
) -> tuple[Figure, int]:
    """Dessine des valeurs communales indexées par ``inseecommune``.

    ``analyzed`` et ``detected`` doivent contenir ``conc_max`` et ``n_prelevements_quantifies`` ;
    ``detected`` est le sous-ensemble des communes avec au moins une quantification. Les valeurs
    ``title``, ``value_label`` et ``colorbar_label`` permettent de réutiliser le rendu pour les
    substances et les sommes par famille sans dupliquer la logique cartographique.
    """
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

    subtitle = f"{len(detected) - len(missing)} communes représentées"
    if missing:
        subtitle += f"\nsur {len(detected)} quantifiées ({len(missing)} en DROM, non représentées sur la carte)"
    subtitle += f"\nCouleur = {value_label}"
    if log_scale:
        subtitle += " (échelle log)"
    subtitle += "\nNA = jamais analysé ; 0 quantifié = analysé sans quantification"
    figure.suptitle(title, fontsize=16, y=0.97)
    figure.text(0.5, 0.90, subtitle, ha="center", va="top", fontsize=11, linespacing=1.4)

    colorbar = figure.colorbar(
        ScalarMappable(norm=norm, cmap=colormap),
        ax=ax,
        fraction=0.035,
        pad=0.02,
    )
    colorbar.set_ticks(tickvals)
    colorbar.set_ticklabels(ticktext)
    colorbar.set_label(f"{colorbar_label}\néchelle log" if log_scale else colorbar_label)
    figure.subplots_adjust(left=0.02, right=0.88, top=0.76, bottom=0.04)
    return figure, len(missing)


def build_substance_figure(table_path: Path, communes_path: Path, substance: str, annee: int) -> tuple[Figure, int]:
    """Construit la figure d'une substance pour une année, sans l'écrire sur disque.

    La table est filtrée par code SISE insensible à la casse et par année. Seules les lignes avec
    ``n_prelevements_quantifies > 0`` sont dites détectées. Pour chaque contour communal, la valeur
    utilisée est ``conc_max`` si la commune est détectée, la sentinelle ``-1`` si elle est analysée
    sans quantification et ``0`` si elle est absente de la table pour cette substance et cette année.

    Args:
        table_path: Parquet produit par ``pipeline-captage-substance``.
        communes_path: GeoJSON des contours, téléchargé par :func:`load_communes` s'il est absent.
        substance: Code SISE de la substance, nettoyé et converti en majuscules.
        annee: Année à cartographier.

    Returns:
        La figure Matplotlib et le nombre de communes détectées en DROM, non représentées sur la
        carte (la métropole et la Corse sont dessinées).

    Raises:
        FileNotFoundError: si le Parquet d'entrée est absent.
        ValueError: si la substance n'a aucune quantification pour l'année demandée.
    """
    if not table_path.exists():
        msg = f"Table absente : {table_path}. Exécutez d'abord `pesticides-eau pipeline-captage-substance`."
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

    name = detected.libminparametre.dropna().iloc[0]
    title = f"{name} ({code}) — quantifications en {annee}"
    return _build_commune_figure(
        analyzed,
        detected,
        communes_path,
        title,
        "concentration maximale annuelle",
        "Conc. max (µg/L)",
    )


def build_family_figure(
    table_path: Path,
    communes_path: Path,
    code_famille: str,
    annee: int,
) -> tuple[Figure, int]:
    """Construit la carte d'un total ou d'une famille à partir de la table par famille.

    La table est produite par ``pesticides-eau pipeline-captage-familles`` : une ligne par commune,
    année et code famille PAR, plus une ligne ``TOTAL``. La valeur cartographiée est
    ``conc_somme_max``, maximum annuel dans la commune des sommes calculées dans chaque prélèvement.
    ``n_prelevements_quantifies`` compte les prélèvements dont la somme est strictement positive.
    ``TOTAL`` représente tous les pesticides inclus ; les autres codes représentent une famille PAR.

    Args:
        table_path: Parquet produit par ``pesticides-eau pipeline-captage-familles``.
        communes_path: GeoJSON des contours communaux.
        code_famille: ``TOTAL`` ou code famille PAR, converti en majuscules.
        annee: Année à cartographier.

    Returns:
        La figure Matplotlib et le nombre de communes détectées en DROM, non représentées sur la
        carte (la métropole et la Corse sont dessinées).

    Raises:
        FileNotFoundError: si la table par famille est absente.
        ValueError: si le code famille n'a aucune quantification pour l'année demandée.
    """
    if not table_path.exists():
        msg = f"Table absente : {table_path}. Exécutez d'abord `pesticides-eau pipeline-captage-familles`."
        raise FileNotFoundError(msg)
    con = ibis.duckdb.connect()
    code = code_famille.strip().upper()
    analyzed = (
        con.read_parquet(table_path)
        .filter(_.cdfamilleparam == code, _.annee == annee)
        .select(
            "inseecommune",
            n_prelevements=_.n_prelevements,
            n_prelevements_quantifies=_.n_prelevements_quantifies,
            conc_max=_.conc_somme_max,
            famille=_.libfamilleparam,
        )
        .execute()
        .set_index("inseecommune", drop=False)
    )
    detected = analyzed[analyzed.n_prelevements_quantifies > 0]
    if detected.empty:
        msg = f"Aucune quantification de {code} en {annee} dans {table_path}."
        raise ValueError(msg)

    name = analyzed.famille.dropna().iloc[0]
    title = f"{name} ({code}) — sommes par prélèvement en {annee}"
    return _build_commune_figure(
        analyzed,
        detected,
        communes_path,
        title,
        "somme des substances dans chaque prélèvement, maximum annuel",
        "Somme max (µg/L)",
    )


def write_substance_map(
    table_path: Path,
    communes_path: Path,
    substance: str,
    annee: int,
    output: Path,
) -> int:
    """Écrit une carte PNG à 200 DPI et retourne le nombre de communes non représentées.

    Args:
        table_path: Parquet produit par ``pipeline-captage-substance``.
        communes_path: GeoJSON des contours communaux.
        substance: Code SISE de la substance.
        annee: Année à cartographier.
        output: Chemin de destination, obligatoirement terminé par ``.png`` ; son dossier parent est
            créé si nécessaire.

    Raises:
        ValueError: si l'extension n'est pas PNG ou si aucune quantification n'existe pour l'année.
        FileNotFoundError: si le Parquet d'entrée est absent.
    """
    if output.suffix.lower() != ".png":
        msg = "Le format de sortie doit être PNG, avec une extension .png."
        raise ValueError(msg)
    figure, missing = build_substance_figure(table_path, communes_path, substance, annee)
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, format="png", dpi=200, facecolor="white")
    return missing


def write_family_map(
    table_path: Path,
    communes_path: Path,
    code_famille: str,
    annee: int,
    output: Path,
) -> int:
    """Écrit en PNG la carte d'un total ou d'une famille et retourne les communes hors zone.

    Args:
        table_path: Parquet produit par ``pesticides-eau pipeline-captage-familles``.
        communes_path: GeoJSON des contours communaux.
        code_famille: ``TOTAL`` ou code famille PAR.
        annee: Année à cartographier.
        output: Destination ``.png`` ; son dossier parent est créé si nécessaire.

    Raises:
        ValueError: si l'extension n'est pas PNG ou si aucune quantification n'existe.
        FileNotFoundError: si la table par famille est absente.
    """
    if output.suffix.lower() != ".png":
        msg = "Le format de sortie doit être PNG, avec une extension .png."
        raise ValueError(msg)
    figure, missing = build_family_figure(table_path, communes_path, code_famille, annee)
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(output, format="png", dpi=200, facecolor="white")
    return missing
