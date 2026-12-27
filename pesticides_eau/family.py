"""Sommes de pesticides par prélèvement et par famille PAR.

:func:`build_family_samples` produit le grain du second Parquet : une ligne par prélèvement x famille
présente, plus une ligne ``TOTAL`` par prélèvement. Les résultats sont dédupliqués par prélèvement et
substance en conservant le maximum, convertis en µg/L, puis additionnés dans chaque prélèvement. Les
valeurs sous la limite de quantification (``rssigne = "<"``) valent zéro, comme dans le pipeline principal.

Le total inclut toutes les substances retenues par le filtre PAR, y compris les métabolites non
pertinents ``LN``. La colonne ``total_brut_pestot`` conserve le total ``PESTOT`` déjà présent dans les
données brutes lorsqu'il existe ; elle est nulle sur les lignes de famille et sur les prélèvements sans
``PESTOT``. Les cartes utilisent ``valeur`` sur les lignes ``TOTAL``, pas ce total brut incomplet.

Les cartes produites par défaut sont ``TOTAL``, ``LP``, ``TR``, ``PD``, ``OP`` et ``OC``. Ce choix
éditorial est explicite, et non un classement de fréquence : ``LN`` reste dans le Parquet et dans
``TOTAL``, mais n'a pas de carte par défaut. La fonction :func:`top_family_codes` reste disponible
pour établir un classement différent.
"""

from collections.abc import Iterable
from pathlib import Path

import ibis
import ibis.expr.types as ir
from ibis import _

from pesticides_eau.captage import _lire_resultats, prepare_measurements
from pesticides_eau.constants import PESTOT_CODE

TOTAL_FAMILY_CODE = "TOTAL"
TOTAL_FAMILY_LABEL = "Tous les pesticides inclus"


def build_family_samples(
    con: ibis.BaseBackend,
    data_dirs: Iterable[Path],
    par_path: Path,
    annee: int,
) -> ir.Table:
    """Construit les sommes par prélèvement pour le total et chaque famille PAR.

    Args:
        con: Connexion Ibis, normalement DuckDB.
        data_dirs: Dossiers contenant les fichiers ``CAP_PLV`` et ``CAP_RES`` de l'année.
        par_path: Référentiel PAR fournissant les familles et le filtre des pesticides.
        annee: Année de prélèvement à conserver.

    Returns:
        Une expression Ibis avec ``referenceprel``, ``inseecommune``, ``annee``, ``code_famille``,
        ``famille``, ``valeur``, ``n_substances_analysees``, ``n_substances_quantifiees`` et
        ``total_brut_pestot``. ``valeur`` est une somme en µg/L dans le prélèvement, pas encore un
        maximum annuel communal.
    """
    data_dirs = list(data_dirs)
    measurements = prepare_measurements(con, data_dirs, par_path, annee, annee).select(
        "referenceprel",
        "inseecommune",
        "annee",
        "valeur",
        code_sise=_.cdparametresiseeaux,
        code_famille=_.cdfamilleparam,
        famille=_.libfamilleparam,
    )
    res = _lire_resultats(con, data_dirs)

    family_samples = measurements.group_by([
        "referenceprel",
        "inseecommune",
        "annee",
        "code_famille",
        "famille",
    ]).aggregate(
        valeur=_.valeur.sum(),
        n_substances_analysees=_.code_sise.nunique(),
        n_substances_quantifiees=_.code_sise.nunique(where=_.valeur > 0),
    )
    total_samples = (
        measurements.group_by(["referenceprel", "inseecommune", "annee"])
        .aggregate(
            valeur=_.valeur.sum(),
            n_substances_analysees=_.code_sise.nunique(),
            n_substances_quantifiees=_.code_sise.nunique(where=_.valeur > 0),
        )
        .left_join(
            res.filter(_.cdparametresiseeaux == PESTOT_CODE)
            .group_by("referenceprel")
            .aggregate(total_brut_pestot=_.valeur.max()),
            "referenceprel",
        )
        .mutate(
            code_famille=ibis.literal(TOTAL_FAMILY_CODE),
            famille=ibis.literal(TOTAL_FAMILY_LABEL),
        )
    )
    family_samples = family_samples.mutate(total_brut_pestot=ibis.null().cast("float64"))

    colonnes = [
        "referenceprel",
        "inseecommune",
        "annee",
        "code_famille",
        "famille",
        "valeur",
        "n_substances_analysees",
        "n_substances_quantifiees",
        "total_brut_pestot",
    ]
    return (
        family_samples.select(*colonnes)
        .union(total_samples.select(*colonnes), distinct=False)
        .order_by("inseecommune", "referenceprel", "code_famille")
    )


def top_family_codes(samples: ir.Table, limit: int = 4) -> list[str]:
    """Retourne les familles avec le plus de communes quantifiées, avec départage par code.

    Args:
        samples: Table produite par :func:`build_family_samples` ou relue depuis son Parquet.
        limit: Nombre maximal de codes à retourner, hors ``TOTAL``.

    Returns:
        Les codes famille triés par nombre distinct de communes où leur somme est positive, puis par
        code famille croissant en cas d'égalité.
    """
    ranking = (
        samples.filter(_.code_famille != TOTAL_FAMILY_CODE, _.valeur > 0)
        .group_by(["code_famille", "famille"])
        .aggregate(n_communes=_.inseecommune.nunique())
        .order_by(ibis.desc("n_communes"), "code_famille")
        .limit(limit)
    )
    return [str(code) for code in ranking.execute()["code_famille"].tolist()]
