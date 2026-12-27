"""Règles de sélection des pesticides partagées par le pipeline et l'audit PAR.

Le pipeline inclut les paramètres dont ``libfamilleparam`` commence par ``PESTICIDES`` ou dont
``cdfamilleparam`` vaut ``LP`` (métabolite pertinent), ``LN`` (non pertinent) ou ``LC`` (pertinent par
défaut). Les codes de ``CODES_AGREGATS`` sont ensuite exclus, y compris lorsque leur famille est
incluse. Tous les autres paramètres sont hors périmètre.
"""

import ibis.expr.types as ir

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
