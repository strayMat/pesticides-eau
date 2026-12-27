"""Graphiques annuels des familles de pesticides aux captages.

Les tables annuelles ``pesticides_captage_famille_ANNEE.parquet`` sont produites par
``pesticides-eau pipeline-captage-familles`` (grain commune du captage x année x famille PAR).
Pour chaque famille et chaque année, :func:`aggregate_familles_par_annee` calcule les communes
analysées, les communes où au moins un prélèvement de la famille est quantifié, la part de communes
quantifiées et les moyennes de ``conc_somme_max`` (zéros de non-quantification inclus ou non).

:func:`write_resultats_annee` agrège ces tables et écrit un CSV ainsi que deux graphiques
scatter + ligne : part des communes quantifiées par famille et par année, puis concentration
moyenne dans les communes quantifiées pour les huit familles les plus souvent quantifiées. Les
catégories de métabolites (``LP`` pertinent, ``LN`` non pertinent, ``LC`` pertinence non
caractérisée) viennent du référentiel PAR SISE-Eaux et de la méthodologie « Dans mon eau » v2 du
14 novembre 2025. La définition d'une commune quantifiée est celle de
:mod:`pesticides_eau.data_schema`.
"""

from pathlib import Path

import pandas as pd
from matplotlib import colormaps
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from pesticides_eau.constants import DIR2PROCESSED, DIR2RESULTS

NOTE_METABOLITES = (
    "Catégories de métabolites (LP = pertinent, LN = non pertinent, "
    "LC = pertinence non caractérisée) : référentiel PAR SISE-Eaux ; "
    "méthodologie « Dans mon eau » v2 du 14/11/2025\n"
    "https://dansmoneau.fr/wp-content/uploads/sites/37/2025/11/methodologie-dme_v2_14112025.pdf"
)

COLONNES_ANNUELLES = [
    "annee",
    "inseecommune",
    "cdfamilleparam",
    "libfamilleparam",
    "n_prelevements_quantifies",
    "conc_somme_max",
]
CSV_ANNUEL = "familles_agregees_par_annee.csv"
FIGURE_PART_COMMUNES = "scatter_line_familles_part_communes_quantifiees.png"
FIGURE_CONCENTRATIONS = "scatter_line_familles_conc_somme_max.png"


def load_familles_annuelles(input_dir: Path = DIR2PROCESSED) -> pd.DataFrame:
    """Lit les tables annuelles par famille ``pesticides_captage_famille_*.parquet``.

    Args:
        input_dir: Dossier contenant les tables annuelles produites par le pipeline.

    Returns:
        Les colonnes utiles empilées en un DataFrame, sans modifier les valeurs.

    Raises:
        FileNotFoundError: si aucune table annuelle n'est présente dans ``input_dir``.
    """
    fichiers = sorted(input_dir.glob("pesticides_captage_famille_*.parquet"))
    if not fichiers:
        msg = f"Aucune table annuelle par famille trouvée dans {input_dir}"
        raise FileNotFoundError(msg)
    return pd.concat(
        [pd.read_parquet(fichier, columns=COLONNES_ANNUELLES) for fichier in fichiers],
        ignore_index=True,
    )


def aggregate_familles_par_annee(table: pd.DataFrame) -> pd.DataFrame:
    """Agrège les lignes commune x année x famille par famille et par année.

    Args:
        table: Table issue de :func:`load_familles_annuelles`.

    Returns:
        Un DataFrame trié par famille et année avec ``n_communes_analysees``,
        ``n_communes_quantifiees``, ``part_communes_quantifiees``,
        ``conc_somme_max_moyenne`` et ``conc_somme_max_moyenne_quantifiees``. Une commune est
        quantifiée pour une famille lorsque ``n_prelevements_quantifies > 0``.
    """
    groupes = ["annee", "cdfamilleparam"]
    agrege = (
        table.groupby(groupes, as_index=False)
        .agg(
            libelle=("libfamilleparam", "first"),
            n_communes_analysees=("inseecommune", "nunique"),
            conc_somme_max_moyenne=("conc_somme_max", "mean"),
        )
    )
    quantifie = table["n_prelevements_quantifies"].gt(0)
    par_quantifiees = (
        table.loc[quantifie]
        .groupby(groupes, as_index=False)
        .agg(
            n_communes_quantifiees=("inseecommune", "nunique"),
            conc_somme_max_moyenne_quantifiees=("conc_somme_max", "mean"),
        )
    )
    agrege = agrege.merge(par_quantifiees, on=groupes, how="left")
    agrege["n_communes_quantifiees"] = agrege["n_communes_quantifiees"].fillna(0).astype("int64")
    agrege["part_communes_quantifiees"] = (
        agrege["n_communes_quantifiees"] / agrege["n_communes_analysees"]
    )
    return agrege.sort_values(["cdfamilleparam", "annee"]).reset_index(drop=True)


def _finalize_figure(fig: Figure, ax, fontsize: int) -> None:
    """Ajoute la légende, la note méthodologique et ajuste les marges de la figure."""
    ax.legend(title="Famille PAR", loc="best", fontsize=fontsize, framealpha=0.9)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.text(0.5, 0.015, NOTE_METABOLITES, ha="center", va="bottom", fontsize=7, color="#555555")


def build_part_communes_figure(agrege: pd.DataFrame) -> Figure:
    """Construit le scatter + ligne de la part des communes quantifiées par famille.

    Les familles sont triées par part moyenne de communes quantifiées sur la période. L'ordonnée est
    ``part_communes_quantifiees`` exprimée en pourcentage.
    """
    annees = sorted(agrege["annee"].unique())
    ordre_familles = (
        agrege.groupby("cdfamilleparam")["part_communes_quantifiees"]
        .mean()
        .sort_values(ascending=False)
        .index.tolist()
    )
    cmap = colormaps["tab20"]
    periode = f"{min(annees)}-{max(annees)}"

    fig = Figure(figsize=(14, 8))
    FigureCanvasAgg(fig)
    ax = fig.add_subplot()
    for rang, code in enumerate(ordre_familles):
        serie = agrege.loc[agrege["cdfamilleparam"].eq(code)].sort_values("annee")
        ax.plot(
            serie["annee"],
            serie["part_communes_quantifiees"] * 100,
            marker="o",
            markersize=4,
            linewidth=1.5,
            color=cmap(rang % cmap.N),
            label=serie["libelle"].iloc[0],
        )
    ax.set_xlabel("Année")
    ax.set_ylabel("Part des communes quantifiées (%)")
    ax.set_title(f"Familles de pesticides : part des communes quantifiées par an ({periode})")
    ax.set_xticks(annees)
    ax.grid(True, alpha=0.3)
    _finalize_figure(fig, ax, fontsize=7)
    return fig


def build_concentrations_figure(agrege: pd.DataFrame) -> Figure:
    """Construit le scatter + ligne de la concentration moyenne des familles quantifiées.

    Pour rester lisible, la figure montre les huit familles ayant le plus de communes quantifiées en
    moyenne. La concentration est la moyenne annuelle de ``conc_somme_max`` (µg/L) dans les communes
    où la famille est quantifiée.
    """
    annees = sorted(agrege["annee"].unique())
    ordre_quantites = (
        agrege.groupby("cdfamilleparam")["n_communes_quantifiees"]
        .mean()
        .sort_values(ascending=False)
        .index.tolist()
    )
    familles = ordre_quantites[:8]
    cmap = colormaps["tab20"]

    fig = Figure(figsize=(14, 8))
    FigureCanvasAgg(fig)
    ax = fig.add_subplot()
    for rang, code in enumerate(familles):
        serie = agrege.loc[agrege["cdfamilleparam"].eq(code)].sort_values("annee")
        ax.plot(
            serie["annee"],
            serie["conc_somme_max_moyenne_quantifiees"],
            marker="o",
            markersize=5,
            linewidth=1.5,
            color=cmap(rang % cmap.N),
            label=serie["libelle"].iloc[0],
        )
    ax.set_xlabel("Année")
    ax.set_ylabel("Moyenne de conc_somme_max (µg/L)")
    ax.set_title("Familles de pesticides : concentration moyenne dans les communes quantifiées")
    ax.set_xticks(annees)
    ax.grid(True, alpha=0.3)
    _finalize_figure(fig, ax, fontsize=8)
    return fig


def write_resultats_annee(
    input_dir: Path = DIR2PROCESSED,
    output_dir: Path = DIR2RESULTS,
) -> list[Path]:
    """Écrit le CSV agrégé et les deux figures annuelles des familles de pesticides.

    Args:
        input_dir: Dossier des tables annuelles ``pesticides_captage_famille_*.parquet``.
        output_dir: Dossier de destination ; il est créé si nécessaire.

    Returns:
        Les chemins écrits : CSV agrégé, figure de la part des communes quantifiées et figure des
        concentrations moyennes.

    Raises:
        FileNotFoundError: si aucune table annuelle n'est présente dans ``input_dir``.
    """
    table = load_familles_annuelles(input_dir)
    agrege = aggregate_familles_par_annee(table)
    output_dir.mkdir(parents=True, exist_ok=True)

    csv_path = output_dir / CSV_ANNUEL
    agrege.to_csv(csv_path, index=False)

    figure_part = output_dir / FIGURE_PART_COMMUNES
    build_part_communes_figure(agrege).savefig(
        figure_part, format="png", dpi=150, bbox_inches="tight", facecolor="white"
    )

    figure_concentrations = output_dir / FIGURE_CONCENTRATIONS
    build_concentrations_figure(agrege).savefig(
        figure_concentrations, format="png", dpi=150, bbox_inches="tight", facecolor="white"
    )

    return [csv_path, figure_part, figure_concentrations]
