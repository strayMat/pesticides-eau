"""Interface Click du projet et documentation des commandes exécutables.

Le point d'entrée console est ``pesticides-eau``. Les docstrings des callbacks ci-dessous sont
réutilisées par Click dans ``--help`` et par Sphinx autodoc dans la page web ``cli.html``. La
documentation publique est disponible à https://straymat.github.io/pesticides-eau/cli.html et le
schéma de la table produite à https://straymat.github.io/pesticides-eau/data_schema.html.
"""

import logging
import shutil
from pathlib import Path

import click
import ibis

from pesticides_eau.constants import (
    DEFAULT_COMMUNES_GEOJSON,
    DEFAULT_FAMILY_MAP_CODES,
    DEFAULT_FAMILY_OUTPUT,
    DEFAULT_OUTPUT,
    DEFAULT_OUTPUT_FAMILLE,
    DIR2DATA,
    DIR2RAW,
    DIR2RESULTS,
    DIR2ROOT,
    FIRST_PUBLISHED_YEAR,
    LOG_LEVEL,
    MAX_YEAR,
    MIN_YEAR,
)

logging.basicConfig(
    level=logging.getLevelName(LOG_LEVEL),
    format="%(asctime)s %(name)-12s %(levelname)-8s %(message)s",
)
logger = logging.getLogger(__name__)


@click.group()
@click.version_option(package_name="pesticides_eau")
def cli() -> None:
    """Construit les données d'exposition aux pesticides et leurs cartes communales.

    Commandes : ``pipeline-captage-substance`` produit le Parquet des eaux brutes aux captages par
    substance, ``pipeline-captage-familles`` produit le Parquet agrégé par famille aux captages,
    ``familles-pesticides`` audite le référentiel PAR, ``pipeline-familles-prelevements`` additionne
    les substances dans chaque prélèvement et ``plot-carte-substance`` produit une carte PNG par
    substance.

    Guide web : https://straymat.github.io/pesticides-eau/cli.html
    Schéma des données : https://straymat.github.io/pesticides-eau/data_schema.html
    """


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
    from pesticides_eau.captage import build_pesticides_captage_substance, find_par_file
    from pesticides_eau.download import REF_PERIOD, download_period, list_resources

    if months:
        periods = list(months)
        start_year = min(int(m[:4]) for m in months)
        end_year = max(int(m[:4]) for m in months)
    else:
        if start_year < FIRST_PUBLISHED_YEAR:
            logger.warning(
                "SISE-Eaux n'est publié qu'à partir de %s : les années %s-%s seront absentes.",
                FIRST_PUBLISHED_YEAR,
                start_year,
                FIRST_PUBLISHED_YEAR - 1,
            )
        periods = [str(y) for y in range(max(start_year, FIRST_PUBLISHED_YEAR), end_year + 1)]

    if offline:
        data_dirs = [raw_dir / f"eaurob-{p}" for p in periods if (raw_dir / f"eaurob-{p}").exists()]
    else:
        resources = list_resources()
        data_dirs = [download_period(p, raw_dir, resources) for p in periods]
        download_period(REF_PERIOD, raw_dir, resources)
    if not data_dirs:
        msg = f"Aucune donnée pour les périodes {periods} dans {raw_dir}"
        raise click.ClickException(msg)

    con = ibis.duckdb.connect()
    par_path = find_par_file(raw_dir / f"eaurob-{REF_PERIOD}")
    table = build_pesticides_captage_substance(con, data_dirs, par_path, start_year, end_year)
    output.parent.mkdir(parents=True, exist_ok=True)
    table.to_parquet(output)
    n = con.read_parquet(output).count().execute()
    click.secho(f"{n} lignes (commune x année x substance) écrites dans {output}", fg="green")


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
    famille PAR (``cdfamilleparam``) au lieu de par substance. Les comptes de prélèvements sont des
    nombres distincts : un prélèvement analysant plusieurs substances de la même famille n'est compté
    qu'une fois. Les dépassements comptent les prélèvements où au moins une substance de la famille
    dépasse son propre seuil DME.

    URL source : https://www.data.gouv.fr/datasets/resultats-du-controle-sanitaire-de-leau-du-robinet
    """
    from pesticides_eau.captage import build_pesticides_captage_famille, find_par_file
    from pesticides_eau.download import REF_PERIOD, download_period, list_resources

    if months:
        periods = list(months)
        start_year = min(int(m[:4]) for m in months)
        end_year = max(int(m[:4]) for m in months)
    else:
        if start_year < FIRST_PUBLISHED_YEAR:
            logger.warning(
                "SISE-Eaux n'est publié qu'à partir de %s : les années %s-%s seront absentes.",
                FIRST_PUBLISHED_YEAR,
                start_year,
                FIRST_PUBLISHED_YEAR - 1,
            )
        periods = [str(y) for y in range(max(start_year, FIRST_PUBLISHED_YEAR), end_year + 1)]

    if offline:
        data_dirs = [raw_dir / f"eaurob-{p}" for p in periods if (raw_dir / f"eaurob-{p}").exists()]
    else:
        resources = list_resources()
        data_dirs = [download_period(p, raw_dir, resources) for p in periods]
        download_period(REF_PERIOD, raw_dir, resources)
    if not data_dirs:
        msg = f"Aucune donnée pour les périodes {periods} dans {raw_dir}"
        raise click.ClickException(msg)

    con = ibis.duckdb.connect()
    par_path = find_par_file(raw_dir / f"eaurob-{REF_PERIOD}")
    table = build_pesticides_captage_famille(con, data_dirs, par_path, start_year, end_year)
    output.parent.mkdir(parents=True, exist_ok=True)
    table.to_parquet(output)
    n = con.read_parquet(output).count().execute()
    click.secho(f"{n} lignes (commune x année x famille) écrites dans {output}", fg="green")


@cli.command("familles-pesticides")
@click.option(
    "--par",
    "par_path",
    type=click.Path(path_type=Path, exists=True, dir_okay=False),
    help="Fichier PAR_*.csv à auditer. Défaut : dernier référentiel dans --raw-dir/eaurob-ref.",
)
@click.option(
    "--raw-dir",
    type=click.Path(path_type=Path),
    default=DIR2RAW,
    show_default=True,
    help="Cache du référentiel utilisé si --par est absent.",
)
def familles_pesticides(par_path: Path | None, raw_dir: Path) -> None:
    """Liste explicitement les paramètres PAR inclus et exclus par le pipeline.

    Chaque ligne de sortie donne le statut, le code et le libellé de famille, le code SISE, la substance
    et le motif. Le filtre est celui du pipeline : familles commençant par PESTICIDES ou codes LP, LN et
    LC, puis exclusion prioritaire des codes agrégés. La référence DME n'ajoute aucun code à cet audit.

    Sans --par, le référentiel en cache est réutilisé s'il existe, sinon le plus récent est téléchargé.
    Les doublons éventuels du fichier PAR sont conservés dans la sortie.
    """
    from pesticides_eau.analysis import audit_pesticides_ref
    from pesticides_eau.captage import find_par_file
    from pesticides_eau.download import REF_PERIOD, download_period

    if par_path is None:
        par_path = find_par_file(download_period(REF_PERIOD, raw_dir))

    con = ibis.duckdb.connect()
    audit = audit_pesticides_ref(con, par_path).execute()
    audit.insert(0, "statut", audit["inclus"].map(lambda inclus: "INCLUS" if inclus else "EXCLUS"))
    colonnes = ["statut", "code_famille", "famille", "code_sise", "substance", "motif"]
    click.echo(audit[colonnes].to_string(index=False, max_rows=None))
    n_inclus = int(audit["inclus"].sum())
    n_exclus = len(audit) - n_inclus
    click.secho(
        f"\n{n_inclus} paramètres inclus, {n_exclus} paramètres exclus.\nSource : {par_path}",
        fg="green",
    )


@cli.command("pipeline-familles-prelevements")
@click.option("--annee", type=click.IntRange(MIN_YEAR, MAX_YEAR), default=2022, show_default=True)
@click.option(
    "--famille",
    "family_codes",
    multiple=True,
    default=DEFAULT_FAMILY_MAP_CODES,
    show_default=True,
    help="Famille PAR à cartographier, répétable. Défaut : LP, TR, PD, OP, OC.",
)
@click.option(
    "--raw-dir",
    type=click.Path(path_type=Path),
    default=DIR2RAW,
    show_default=True,
    help="Cache des archives sources et du référentiel PAR.",
)
@click.option(
    "--par",
    "par_path",
    type=click.Path(path_type=Path, exists=True, dir_okay=False),
    help="Fichier PAR_*.csv. Défaut : dernier référentiel dans --raw-dir/eaurob-ref.",
)
@click.option(
    "--data-dir",
    "data_dirs",
    type=click.Path(path_type=Path, exists=True, file_okay=False),
    multiple=True,
    help="Dossier CAP_PLV/CAP_RES, répétable. Défaut : extraction capacitaire de l'archive de l'année.",
)
@click.option(
    "--output",
    type=click.Path(path_type=Path),
    help="Second Parquet. Défaut : data/pesticides_prelevements_familles_ANNEE.parquet.",
)
@click.option(
    "--maps-dir",
    "maps_dirs",
    type=click.Path(path_type=Path),
    multiple=True,
    default=(DIR2RESULTS, DIR2ROOT / "docs" / "_static"),
    show_default=True,
    help="Dossier des PNG, répétable. Les cartes sont copiées dans chaque dossier.",
)
@click.option(
    "--communes",
    type=click.Path(path_type=Path),
    default=DEFAULT_COMMUNES_GEOJSON,
    show_default=True,
    help="Contours GeoJSON des communes, téléchargés si absents.",
)
def pipeline_familles_prelevements(
    annee: int,
    family_codes: tuple[str, ...],
    raw_dir: Path,
    par_path: Path | None,
    data_dirs: tuple[Path, ...],
    output: Path | None,
    maps_dirs: tuple[Path, ...],
    communes: Path,
) -> None:
    """Additionne les pesticides dans chaque prélèvement et carte le total et cinq familles.

    Les résultats sont dédupliqués par prélèvement et substance en gardant le maximum, convertis en
    µg/L puis sommés dans chaque prélèvement. Les valeurs ``<`` valent zéro. Le total ``TOTAL``
    inclut toutes les familles retenues par le pipeline, dont les métabolites non pertinents ``LN``.
    Par défaut, les cartes sont ``TOTAL``, ``LP``, ``TR``, ``PD``, ``OP`` et ``OC``, dans cet ordre.
    Ce choix est explicite et ne dépend pas du classement de fréquence : ``LN`` reste dans le Parquet
    et dans ``TOTAL``, mais n'a pas de carte par défaut. L'option ``--famille`` répétable permet de
    choisir une autre liste de familles.

    Chaque carte communale représente le maximum annuel de ces sommes, et non la somme des maxima
    annuels des substances. Le ``PESTOT`` brut est conservé pour audit dans ``total_brut_pestot``,
    mais n'alimente pas les cartes car sa couverture et ses valeurs sont incomplètes ou divergentes.

    Sans --data-dir, seuls les membres CAP_PLV et CAP_RES de l'archive sont extraits. Le second
    Parquet est écrit une fois puis relu pour produire les PNG. Schéma :
    https://straymat.github.io/pesticides-eau/data_schema.html
    """
    from pesticides_eau.captage import find_par_file
    from pesticides_eau.download import REF_PERIOD, download_period
    from pesticides_eau.family import TOTAL_FAMILY_CODE, build_family_samples
    from pesticides_eau.map import write_family_map

    if par_path is None:
        par_path = find_par_file(download_period(REF_PERIOD, raw_dir))
    if not data_dirs:
        data_dirs = (
            download_period(
                str(annee),
                raw_dir,
                patterns=(rf"CAP_PLV_{annee}\.txt", rf"CAP_RES_{annee}\.txt"),
            ),
        )
    output = output or (
        DEFAULT_FAMILY_OUTPUT if annee == 2022 else DIR2DATA / f"pesticides_prelevements_familles_{annee}.parquet"
    )
    con = ibis.duckdb.connect()
    try:
        samples = build_family_samples(con, data_dirs, par_path, annee)
        output.parent.mkdir(parents=True, exist_ok=True)
        samples.to_parquet(output)
        codes = [TOTAL_FAMILY_CODE, *(code.strip().upper() for code in family_codes)]
        codes = list(dict.fromkeys(codes))
        for code in codes:
            destination = maps_dirs[0] / f"carte_{code}_{annee}.png"
            missing = write_family_map(output, communes, code, annee, destination)
            for maps_dir in maps_dirs[1:]:
                maps_dir.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(destination, maps_dir / destination.name)
            if missing:
                click.secho(f"{code} : {missing} communes hors métropole + Corse non représentées.", fg="yellow")
    except (FileNotFoundError, KeyError, ValueError) as error:
        raise click.ClickException(str(error)) from error
    n = con.read_parquet(output).count().execute()
    click.secho(f"{n} lignes (prélèvement x famille) écrites dans {output}", fg="green")
    click.secho(f"Cartes {', '.join(codes)} écrites dans {', '.join(map(str, maps_dirs))}", fg="green")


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
    from pesticides_eau.map import write_substance_map

    code = substance.strip().upper()
    output = output or DIR2RESULTS / f"carte_{code}_{annee}.png"
    try:
        missing = write_substance_map(input_path, communes, code, annee, output)
    except (FileNotFoundError, ValueError) as error:
        raise click.ClickException(str(error)) from error
    if missing:
        click.secho(f"{missing} communes détectées hors métropole + Corse ne sont pas représentées.", fg="yellow")
    click.secho(f"Carte PNG écrite dans {output}", fg="green")


if __name__ == "__main__":
    cli()
