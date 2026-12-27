"""Audit explicite de la sélection des pesticides dans le référentiel PAR.

Le pipeline inclut les paramètres dont ``libfamilleparam`` commence par ``PESTICIDES`` ou dont
``cdfamilleparam`` vaut ``LP`` (métabolite pertinent), ``LN`` (non pertinent) ou ``LC`` (pertinent par
défaut). Les codes de ``CODES_AGREGATS`` sont ensuite exclus, y compris lorsque leur famille est
incluse. Tous les autres paramètres sont hors périmètre.

:func:`pesticide_family_predicates` partage ces règles avec :mod:`pesticides_eau.captage`.
:func:`audit_pesticides_ref` les applique à chaque ligne du fichier PAR et retourne le code SISE, la
substance, la famille, un booléen ``inclus`` et un ``motif`` explicite. La référence DME n'intervient
pas dans cet audit : elle enrichit les catégories et seuils après la sélection PAR, sans ajouter de
codes.
"""

from pathlib import Path

import ibis
import ibis.expr.types as ir
import pandas as pd

from pesticides_eau.constants import PESTOT_CODE

FAMILLES_METABOLITES = {
    "LP": "pertinent",
    "LN": "non_pertinent",
    "LC": "pertinent_par_defaut",
}
CODES_AGREGATS = {
    PESTOT_CODE,
    "TOTALPESTICIDE",
    "TOTALPESTICIDEALL",
    "ATRZMET",
    "DD_S1",
    "MM_INC",
    "OCT",
    "OPT",
    "TBZMETA",
    "TERBMME",
    "TRZ_TOT",
}


def pesticide_family_predicates(par: ir.Table) -> tuple[ir.BooleanValue, ir.BooleanValue, ir.BooleanValue]:
    """Retourne les indicateurs famille pesticide, famille métabolite et agrégat.

    Les valeurs nulles sont traitées comme ``False``. Dans le pipeline, cela équivaut au rejet des
    lignes incomplètes par le filtre, tout en permettant à l'audit de les afficher explicitement.
    """
    famille_pesticides = par.libfamilleparam.startswith("PESTICIDES").fill_null(False)
    famille_metabolite = par.cdfamilleparam.isin(list(FAMILLES_METABOLITES)).fill_null(False)
    aggregate = par.cdparametresiseeaux.strip().isin(list(CODES_AGREGATS)).fill_null(False)
    return famille_pesticides, famille_metabolite, aggregate


def audit_pesticides_ref(con: ibis.BaseBackend, par_path: Path) -> ir.Table:
    """Audite chaque paramètre du référentiel PAR avec le filtre exact du pipeline.

    Args:
        con: Connexion Ibis utilisée pour lire le CSV.
        par_path: Fichier ``PAR_*.csv`` à analyser.

    Returns:
        Une expression Ibis triée avec les colonnes ``code_sise``, ``substance``, ``code_famille``,
        ``famille``, ``inclus`` et ``motif``. Les doublons éventuels du PAR sont conservés pour rendre
        l'audit fidèle au fichier source. Le motif ``code agrégat exclu`` est prioritaire sur les
        motifs de famille.
    """
    par = con.read_csv([str(par_path)], all_varchar=True, union_by_name=True, header=True)
    famille_pesticides, famille_metabolite, aggregate = pesticide_family_predicates(par)
    inclus = (famille_pesticides | famille_metabolite) & ~aggregate
    motif = ibis.ifelse(
        aggregate,
        "code agrégat exclu",
        ibis.ifelse(
            famille_pesticides & famille_metabolite,
            "famille PESTICIDES et famille métabolite",
            ibis.ifelse(
                famille_pesticides,
                "famille PESTICIDES",
                ibis.ifelse(famille_metabolite, "famille métabolite", "hors périmètre"),
            ),
        ),
    )
    return par.select(
        code_sise=par.cdparametresiseeaux.strip(),
        substance=par.libminparametre,
        code_famille=par.cdfamilleparam.strip(),
        famille=par.libfamilleparam,
        inclus=inclus,
        motif=motif,
    ).order_by(ibis.desc("inclus"), "code_famille", "famille", "code_sise")


def format_audit_summary(audit: pd.DataFrame, source: Path | str) -> str:
    """Met en forme le décompte des paramètres inclus et exclus, avec la source auditée.

    Args:
        audit: Résultat de :func:`audit_pesticides_ref` exécuté, avec la colonne booléenne ``inclus``.
        source: Chemin du fichier ``PAR_*.csv`` analysé.

    Returns:
        Une chaîne de la forme ``"N paramètres inclus, M paramètres exclus.\\nSource : ..."``.
    """
    n_inclus = int(audit["inclus"].sum())
    n_exclus = len(audit) - n_inclus
    return f"{n_inclus} paramètres inclus, {n_exclus} paramètres exclus.\nSource : {source}"
