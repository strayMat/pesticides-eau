"""Interface Click du projet et documentation des commandes exécutables.

Le point d'entrée console est ``pesticides-eau``. Les docstrings des callbacks ci-dessous sont
réutilisées par Click dans ``--help`` et par Sphinx autodoc dans la page web ``cli.html``. La
documentation publique est disponible à https://straymat.github.io/pesticides-eau/cli.html et le
schéma de la table produite à https://straymat.github.io/pesticides-eau/data_schema.html.
"""

import logging
from pathlib import Path

import click
import ibis

from pesticides_eau.constants import (
    DEFAULT_COMMUNES_GEOJSON,
    DEFAULT_OUTPUT,
    DEFAULT_OUTPUT_FAMILLE,
    DIR2PROCESSED,
    DIR2RAW,
    DIR2RESULTS,
    FIRST_PUBLISHED_YEAR,
    LOG_LEVEL,
    MAX_YEAR,
    MIN_YEAR,
)

# ---------------------------------------------------------------------------
# Pipeline : téléchargement des sources et construction des tables Parquet.
# ---------------------------------------------------------------------------
from pesticides_eau.pipeline.captage import (
    build_pesticides_captage_famille,
    build_pesticides_captage_substance,
    find_par_file,
)
from pesticides_eau.pipeline.download import REF_PERIOD, download_period, list_resources

# ---------------------------------------------------------------------------
# Analyse : cartes et graphiques annuels produits depuis les tables Parquet.
# ---------------------------------------------------------------------------
# Les fonctions d'analyse sont importées dans les commandes concernées.

logging.basicConfig(
    level=logging.getLevelName(LOG_LEVEL),
    format="%(asctime)s %(name)-12s %(levelname)-8s %(message)s",
)
logger = logging.getLogger(__name__)


# ===========================================================================
# Pipeline — helpers, téléchargement et construction des tables Parquet
# ===========================================================================


def _resolve_periods(
    start_year: int, end_year: int, months: tuple[str, ...]
) -> tuple[list[str], int, int]:
    """Détermine les périodes à télécharger et les bornes d'années effectives.

    Avec ``--months``, les périodes sont les mois fournis et les bornes d'années en découlent. Sinon
    les périodes sont les archives annuelles à partir de :data:`FIRST_PUBLISHED_YEAR`.
    """
    if months:
        periods = list(months)
        start_year = min(int(m[:4]) for m in months)
        end_year = max(int(m[:4]) for m in months)
        return periods, start_year, end_year
    if start_year < FIRST_PUBLISHED_YEAR:
        logger.warning(
            "SISE-Eaux n'est publié qu'à partir de %s : les années %s-%s seront absentes.",
            FIRST_PUBLISHED_YEAR,
            start_year,
            FIRST_PUBLISHED_YEAR - 1,
        )
    periods = [str(y) for y in range(max(start_year, FIRST_PUBLISHED_YEAR), end_year + 1)]
    return periods, start_year, end_year


def _load_captage_inputs(periods: list[str], raw_dir: Path, offline: bool) -> tuple[list[Path], Path]:
    """Résout les dossiers de données et le référentiel PAR, en téléchargeant si nécessaire."""
    if offline:
        data_dirs = [raw_dir / f"eaurob-{p}" for p in periods if (raw_dir / f"eaurob-{p}").exists()]
    else:
        resources = list_resources()
        data_dirs = [download_period(p, raw_dir, resources) for p in periods]
        download_period(REF_PERIOD, raw_dir, resources)
    if not data_dirs:
        msg = f"Aucune donnée pour les périodes {periods} dans {raw_dir}"
        raise click.ClickException(msg)
    return data_dirs, find_par_file(raw_dir / f"eaurob-{REF_PERIOD}")


def _write_parquet(con: ibis.BaseBackend, table: ibis.expr.types.Table, output: Path, grain: str) -> None:
    """Écrit une expression Ibis en Parquet et annonce le nombre de lignes écrites."""
    output.parent.mkdir(parents=True, exist_ok=True)
    table.to_parquet(output)
    n = con.read_parquet(output).count().execute()
    click.secho(f"{n} lignes ({grain}) écrites dans {output}", fg="green")


@click.group()
@click.version_option(package_name="pesticides_eau")
def cli() -> None:
    """Construit les données d'exposition aux pesticides et leurs cartes communales.

    Commandes : ``pipeline-captage-substance`` produit le Parquet des eaux brutes aux captages par
    substance, ``pipeline-captage-familles`` produit le Parquet agrégé par famille aux captages,
    ``plot-carte-substance`` produit une carte PNG par substance, ``plot-carte-famille`` une carte
    PNG par famille PAR ou pour le total ``TOTAL`` et ``plot-resultats-annee`` le CSV et les figures
    annuelles par famille.

    Guide web : https://straymat.github.io/pesticides-eau/cli.html
    Schéma des données : https://straymat.github.io/pesticides-eau/data_schema.html
    """


# ===========================================================================
# Pipeline — construction des tables Parquet par substance et par famille
# ===========================================================================


@cli.command("pipeline-captage-substance")
@click.option(
    "--start-year",
    type=click.IntRange(MIN_YEAR, MAX_YEAR),
    default=MIN_YEAR,
    show_default=True,
    help="Première année des prélèvements à inclure.",
)
@click.option(
    "--end-year",
    type=click.IntRange(MIN_YEAR, MAX_YEAR),
    default=MAX_YEAR,
    show_default=True,
    help="Dernière année des prélèvements à inclure.",
)
@click.option(
    "--months",
    multiple=True,
    help="Périodes mensuelles AAAAMM (test), à la place des archives annuelles et sans borne d'années (ex. --months 202601 --months 202602).",
)
@click.option(
    "--raw-dir",
    type=click.Path(path_type=Path),
    default=DIR2RAW,
    show_default=True,
    help="Dossier des archives extraites.",
)
@click.option("--offline", is_flag=True, help="Ne rien télécharger, utiliser uniquement --raw-dir.")
@click.option(
    "--output",
    type=click.Path(path_type=Path),
    default=DEFAULT_OUTPUT,
    show_default=True,
    help="Chemin du Parquet de sortie.",
)
def pipeline_captage_substance(
    start_year: int, end_year: int, months: tuple[str, ...], raw_dir: Path, offline: bool, output: Path
) -> None:
    """Construit la table des pesticides aux captages par commune, année et substance.

    Seuls les fichiers CAP_PLV (prélèvements d'eaux brutes) et CAP_RES (résultats) sont lus ; les
    fichiers UDI, TTP, DIS et les autres installations sont ignorés.

    Les pesticides sont séparés des autres substances en deux étapes. D'abord, le référentiel PAR est
    filtré sur les familles dont le libellé commence par PESTICIDES ou dont le code est LP, LN ou LC
    (métabolites), en excluant les codes agrégés. Ensuite, une jointure interne entre les résultats et
    cette référence supprime les nitrates, les autres non-pesticides et les agrégats exclus. Les
    catégories et seuils DME sont joints par code SISE, avec repli sur les familles PAR si nécessaire.

    Les valeurs sont converties en µg/L, les résultats « < » en zéro, les prélèvements republiés sont
    dédupliqués et la valeur maximale est conservée en cas de résultats répétés. La sortie contient une
    ligne par commune du captage x année x substance analysée, même sans quantification. Avec --months,
    les bornes d'années sont déduites des périodes mensuelles.

    URL source : https://www.data.gouv.fr/datasets/resultats-du-controle-sanitaire-de-leau-du-robinet
    Schéma complet : https://straymat.github.io/pesticides-eau/data_schema.html
    """
    periods, start_year, end_year = _resolve_periods(start_year, end_year, months)
    data_dirs, par_path = _load_captage_inputs(periods, raw_dir, offline)
    con = ibis.duckdb.connect()
    table = build_pesticides_captage_substance(con, data_dirs, par_path, start_year, end_year)
    _write_parquet(con, table, output, "commune x année x substance")


@cli.command("pipeline-captage-familles")
@click.option(
    "--start-year",
    type=click.IntRange(MIN_YEAR, MAX_YEAR),
    default=MIN_YEAR,
    show_default=True,
    help="Première année des prélèvements à inclure.",
)
@click.option(
    "--end-year",
    type=click.IntRange(MIN_YEAR, MAX_YEAR),
    default=MAX_YEAR,
    show_default=True,
    help="Dernière année des prélèvements à inclure.",
)
@click.option(
    "--months",
    multiple=True,
    help="Périodes mensuelles AAAAMM (test), à la place des archives annuelles et sans borne d'années (ex. --months 202601 --months 202602).",
)
@click.option(
    "--raw-dir",
    type=click.Path(path_type=Path),
    default=DIR2RAW,
    show_default=True,
    help="Dossier des archives extraites.",
)
@click.option("--offline", is_flag=True, help="Ne rien télécharger, utiliser uniquement --raw-dir.")
@click.option(
    "--output",
    type=click.Path(path_type=Path),
    default=DEFAULT_OUTPUT_FAMILLE,
    show_default=True,
    help="Chemin du Parquet de sortie.",
)
def pipeline_captage_familles(
    start_year: int, end_year: int, months: tuple[str, ...], raw_dir: Path, offline: bool, output: Path
) -> None:
    """Construit la table des pesticides aux captages agrégée par commune, année et famille.

    Même source et mêmes filtres que ``pipeline-captage-substance``, mais l'agrégation finale se fait par
    famille PAR (``cdfamilleparam``) au lieu de par substance. Une ligne ``TOTAL`` est ajoutée pour
    chaque prélèvement avant l'agrégation communale : elle somme toutes les substances retenues par le
    filtre PAR, y compris les métabolites non pertinents ``LN``. Pour chaque famille comme pour
    ``TOTAL``, ``conc_somme_max`` est le maximum annuel par commune de la somme calculée dans un
    prélèvement, et non la somme des maxima annuels des substances.

    Les comptes de prélèvements sont des nombres distincts : un prélèvement analysant plusieurs
    substances de la même famille n'est compté qu'une fois. Les dépassements comptent les prélèvements
    où au moins une substance de la famille dépasse son propre seuil DME.

    URL source : https://www.data.gouv.fr/datasets/resultats-du-controle-sanitaire-de-leau-du-robinet
    Schéma complet : https://straymat.github.io/pesticides-eau/data_schema.html
    """
    periods, start_year, end_year = _resolve_periods(start_year, end_year, months)
    data_dirs, par_path = _load_captage_inputs(periods, raw_dir, offline)
    con = ibis.duckdb.connect()
    table = build_pesticides_captage_famille(con, data_dirs, par_path, start_year, end_year)
    _write_parquet(con, table, output, "commune x année x famille")


# ===========================================================================
# Analyse — cartes communales et graphiques annuels
# ===========================================================================


@cli.command("plot-carte-substance")
@click.argument("substance")
@click.option("--annee", type=click.IntRange(MIN_YEAR, MAX_YEAR), required=True, help="Année à cartographier.")
@click.option(
    "--input",
    "input_path",
    type=click.Path(path_type=Path),
    default=DEFAULT_OUTPUT,
    show_default=True,
    help="Table parquet produite par pipeline-captage-substance.",
)
@click.option(
    "--communes",
    type=click.Path(path_type=Path),
    default=DEFAULT_COMMUNES_GEOJSON,
    show_default=True,
    help="Contours GeoJSON des communes, téléchargés si absents.",
)
@click.option(
    "--output",
    type=click.Path(path_type=Path),
    help="PNG de sortie. Défaut : data/results/carte_SUBSTANCE_ANNEE.png.",
)
def plot_carte_substance(
    substance: str,
    annee: int,
    input_path: Path,
    communes: Path,
    output: Path | None,
) -> None:
    """Cartographie les quantifications de SUBSTANCE (code SISE) pour une année.

    La commune du captage est colorée selon sa concentration maximale annuelle. Gris sombre : jamais
    analysé ; bleu clair : analysé sans quantification ; valeurs positives : échelle logarithmique du
    violet au rouge. Cette échelle continue n'est pas le code couleur de conformité DME.

    Seules la métropole et la Corse sont dessinées. Les communes détectées dans les DROM sont comptées
    et signalées comme non représentées. Le contour GeoJSON est téléchargé s'il est absent et seules
    les extensions .png sont acceptées pour la sortie.

    Schéma de l'entrée : https://straymat.github.io/pesticides-eau/data_schema.html
    """
    from pesticides_eau.analysis.map import write_substance_map

    code = substance.strip().upper()
    output = output or DIR2RESULTS / f"carte_{code}_{annee}.png"
    try:
        missing = write_substance_map(input_path, communes, code, annee, output)
    except (FileNotFoundError, ValueError) as error:
        raise click.ClickException(str(error)) from error
    if missing:
        click.secho(
            f"{missing} communes détectées en DROM ne sont pas représentées sur la carte.",
            fg="yellow",
        )
    click.secho(f"Carte PNG écrite dans {output}", fg="green")


@cli.command("plot-carte-famille")
@click.argument("code_famille")
@click.option("--annee", type=click.IntRange(MIN_YEAR, MAX_YEAR), required=True, help="Année à cartographier.")
@click.option(
    "--input",
    "input_path",
    type=click.Path(path_type=Path),
    default=DEFAULT_OUTPUT_FAMILLE,
    show_default=True,
    help="Table parquet produite par pipeline-captage-familles.",
)
@click.option(
    "--communes",
    type=click.Path(path_type=Path),
    default=DEFAULT_COMMUNES_GEOJSON,
    show_default=True,
    help="Contours GeoJSON des communes, téléchargés si absents.",
)
@click.option(
    "--output",
    type=click.Path(path_type=Path),
    help="PNG de sortie. Défaut : data/results/carte_FAMILLE_ANNEE.png.",
)
def plot_carte_famille(
    code_famille: str,
    annee: int,
    input_path: Path,
    communes: Path,
    output: Path | None,
) -> None:
    """Cartographie une famille PAR ou le total TOTAL pour une année.

    Le code famille est un code PAR (LP, TR, PD, OP, OC, LN, LC, etc.) ou ``TOTAL``. La commune du
    captage est colorée selon ``conc_somme_max``, maximum annuel des
    sommes des substances calculées dans chaque prélèvement, et non la somme des maxima annuels des
    substances. ``TOTAL`` inclut toutes les substances retenues par le filtre PAR, y compris les
    métabolites non pertinents ``LN``. Les cartes de la galerie utilisent explicitement ``TOTAL`` et
    les sept familles aux ratios de détection les plus élevés en 2022 (``LP``, ``LN``, ``TR``,
    ``PD``, ``LC``, ``AM``, ``US``) ; ce choix d'affichage ne retire aucune famille de la table.

    Gris sombre : jamais analysé ; bleu clair : analysé sans quantification ; valeurs positives :
    échelle logarithmique du violet au rouge. Seules la métropole et la Corse sont dessinées. Les
    communes détectées dans les DROM sont comptées et signalées comme non représentées. Seules les
    extensions .png sont acceptées pour la sortie.

    Schéma de l'entrée : https://straymat.github.io/pesticides-eau/data_schema.html
    """
    from pesticides_eau.analysis.map import write_family_map

    code = code_famille.strip().upper()
    output = output or DIR2RESULTS / f"carte_{code}_{annee}.png"
    try:
        missing = write_family_map(input_path, communes, code, annee, output)
    except (FileNotFoundError, ValueError) as error:
        raise click.ClickException(str(error)) from error
    if missing:
        click.secho(
            f"{code} : {missing} communes en DROM non représentées sur la carte.",
            fg="yellow",
        )
    click.secho(f"Carte PNG écrite dans {output}", fg="green")


@cli.command("plot-resultats-annee")
@click.option(
    "--input-dir",
    type=click.Path(path_type=Path, file_okay=False),
    default=DIR2PROCESSED,
    show_default=True,
    help="Dossier des tables annuelles par famille produites par pipeline-captage-familles.",
)
@click.option(
    "--output-dir",
    type=click.Path(path_type=Path, file_okay=False),
    default=DIR2RESULTS,
    show_default=True,
    help="Dossier de sortie du CSV agrégé et des deux figures PNG.",
)
def plot_resultats_annee(input_dir: Path, output_dir: Path) -> None:
    """Produit les résultats annuels par famille de pesticides à partir des tables annuelles.

    Lit toutes les tables ``pesticides_captage_famille_*.parquet`` de ``--input-dir`` et agrège par
    famille PAR et par année : communes analysées, communes où au moins un prélèvement est quantifié
    (``n_prelevements_quantifies > 0``), part de communes quantifiées et moyennes de
    ``conc_somme_max``. Écrit le CSV ``familles_agregees_par_annee.csv`` et deux figures scatter +
    ligne : part des communes quantifiées par famille, puis concentration moyenne dans les communes
    quantifiées pour les huit familles les plus souvent quantifiées.

    Les catégories de métabolites (``LP`` pertinent, ``LN`` non pertinent, ``LC`` pertinence non
    caractérisée) viennent du référentiel PAR SISE-Eaux et de la méthodologie « Dans mon eau » v2 du
    14 novembre 2025 ; cette référence est rappelée sous chaque figure.

    Schéma des entrées : https://straymat.github.io/pesticides-eau/data_schema.html
    """
    from pesticides_eau.analysis.plot import write_resultats_annee

    try:
        outputs = write_resultats_annee(input_dir, output_dir)
    except (FileNotFoundError, ValueError) as error:
        raise click.ClickException(str(error)) from error
    for output in outputs:
        click.secho(f"Fichier écrit dans {output}", fg="green")


if __name__ == "__main__":
    cli()
