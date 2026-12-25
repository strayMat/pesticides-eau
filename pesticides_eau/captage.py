"""Table des pesticides mesurés aux captages, par commune du captage, année et substance.

Source : SISE-Eaux, fichiers CAP_PLV / CAP_RES du jeu data.gouv « Résultats du contrôle sanitaire de
l'eau du robinet ». La commune retenue est `inseecommune` du prélèvement. Les catégories et les seuils
suivent la méthodologie Dans mon eau v2 du 14 novembre 2025, avec un repli sur les familles PAR pour
les codes absents de cette référence.
"""

import logging
from collections.abc import Iterable
from pathlib import Path

import ibis
import ibis.expr.types as ir
from ibis import _

from pesticides_eau.constants import (
    DME_REFERENCE,
    INCERTITUDE_MESURE,
    PESTOT_CODE,
    SEUIL_BRUTE_SUBSTANCE,
    SEUIL_EDCH_SUBSTANCE,
    SEUIL_METABOLITE_NON_PERTINENT,
)

logger = logging.getLogger(__name__)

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
RECLASSEMENTS_NON_PERTINENTS = {
    2025: ("471811R", "R471811"),
    2023: ("ESAMTC", "MTCESA", "MTCNOA", "NOAMTC"),
    2022: ("OXAMTC", "MTCOXA"),
}


def find_cap_files(dirs: Iterable[Path], kind: str) -> list[Path]:
    """Fichiers CAP_PLV_* ou CAP_RES_* dans les dossiers extraits."""
    dirs = list(dirs)
    files = [f for d in dirs for f in sorted(Path(d).rglob(f"CAP_{kind}_*.txt"))]
    if not files:
        msg = f"Aucun fichier CAP_{kind}_*.txt trouvé dans {dirs}"
        raise FileNotFoundError(msg)
    return files


def find_par_file(ref_dir: Path) -> Path:
    """Référentiel des paramètres le plus récent (PAR_AAAAMMJJ.csv)."""
    files = sorted(Path(ref_dir).rglob("PAR_*.csv"))
    if not files:
        msg = f"Aucun référentiel PAR_*.csv dans {ref_dir}"
        raise FileNotFoundError(msg)
    return files[-1]


def _read(con: ibis.BaseBackend, files: list[Path]) -> ir.Table:
    return con.read_csv([str(f) for f in files], all_varchar=True, union_by_name=True, header=True)


def _null_string() -> ir.StringValue:
    return ibis.null().cast("string")


def _null_float() -> ir.FloatingValue:
    return ibis.null().cast("float64")


def read_pesticides_ref(con: ibis.BaseBackend, par_path: Path) -> ir.Table:
    """Substances pesticides avec catégories et seuils DME, ou famille PAR en repli."""
    par = _read(con, [par_path])
    par = (
        par.filter(
            par.libfamilleparam.startswith("PESTICIDES") | par.cdfamilleparam.isin(list(FAMILLES_METABOLITES)),
            ~par.cdparametresiseeaux.strip().isin(list(CODES_AGREGATS)),
        )
        .select(
            cdparametresiseeaux=par.cdparametresiseeaux.strip(),
            libminparametre=par.libminparametre,
            casparam=par.casparam.nullif(""),
            cdfamilleparam=par.cdfamilleparam.strip(),
        )
        .distinct(on="cdparametresiseeaux", keep="first")
    )
    dme = _read(con, [DME_REFERENCE]).select(
        code_dme=_.cdparametresiseeaux.strip(),
        dme_categorie_2=_.categorie_2.nullif(""),
        dme_categorie_3=_.categorie_3.nullif(""),
        dme_limite_qualite=_.limite_qualite.nullif("").try_cast("float64"),
        dme_limite_indicative=_.limite_indicative.nullif("").try_cast("float64"),
        dme_valeur_sanitaire=_.valeur_sanitaire.nullif("").try_cast("float64"),
    )
    joined = par.left_join(dme, par.cdparametresiseeaux == dme.code_dme)

    categorie_2 = ibis.ifelse(
        joined.dme_categorie_2.notnull(),
        joined.dme_categorie_2,
        ibis.ifelse(joined.cdfamilleparam.isin(list(FAMILLES_METABOLITES)), "metabolite", "sub_active"),
    )
    categorie_3_par = joined.cdfamilleparam.substitute(FAMILLES_METABOLITES, else_="").nullif("")
    categorie_3 = ibis.ifelse(
        joined.dme_categorie_2 == "sub_active",
        _null_string(),
        ibis.ifelse(joined.dme_categorie_3.notnull(), joined.dme_categorie_3, categorie_3_par),
    )
    non_pertinent = categorie_3 == "non_pertinent"
    limite_qualite = ibis.ifelse(
        joined.dme_limite_qualite.notnull(),
        joined.dme_limite_qualite,
        ibis.ifelse(non_pertinent, _null_float(), SEUIL_EDCH_SUBSTANCE),
    )
    limite_indicative = ibis.ifelse(
        joined.dme_limite_indicative.notnull(),
        joined.dme_limite_indicative,
        ibis.ifelse(non_pertinent, SEUIL_METABOLITE_NON_PERTINENT, _null_float()),
    )
    valeur_sanitaire = ibis.ifelse(
        joined.dme_valeur_sanitaire.notnull(),
        joined.dme_valeur_sanitaire,
        ibis.ifelse(non_pertinent, _null_float(), SEUIL_EDCH_SUBSTANCE / INCERTITUDE_MESURE),
    )
    return joined.select(
        "cdparametresiseeaux",
        "libminparametre",
        "casparam",
        categorie_2=categorie_2,
        categorie_3=categorie_3,
        limite_qualite=limite_qualite,
        limite_indicative=limite_indicative,
        valeur_sanitaire=valeur_sanitaire,
    )


def _valeur_ug_l(res: ir.Table) -> ir.FloatingValue:
    """Valeur numérique en µg/L ; 0 si inférieure à la limite de quantification (rssigne '<')."""
    if "rsana" in res.columns:
        brute = res.rsana.replace(",", ".").try_cast("float64")
        brute = ibis.ifelse(res.rssigne.strip() == "<", 0.0, brute)
    else:
        brute = res.valtraduite.replace(",", ".").try_cast("float64")
    unite = res.cdunitereferencesiseeaux.strip()
    return ibis.ifelse(unite == "ng/L", brute / 1000, brute)


def _appliquer_reclassements(mesures: ir.Table) -> ir.Table:
    """Applique les changements de pertinence datés explicitement dans la méthodologie DME."""
    for annee_bascule, codes in RECLASSEMENTS_NON_PERTINENTS.items():
        avant = mesures.cdparametresiseeaux.isin(list(codes)) & (mesures.annee < annee_bascule)
        mesures = mesures.mutate(
            categorie_3=ibis.ifelse(avant, "pertinent", mesures.categorie_3),
            limite_qualite=ibis.ifelse(avant, SEUIL_EDCH_SUBSTANCE, mesures.limite_qualite),
            limite_indicative=ibis.ifelse(avant, _null_float(), mesures.limite_indicative),
            valeur_sanitaire=ibis.ifelse(
                avant,
                SEUIL_EDCH_SUBSTANCE / INCERTITUDE_MESURE,
                mesures.valeur_sanitaire,
            ),
        )
    return mesures


def build_pesticides_captage_substance(
    con: ibis.BaseBackend,
    data_dirs: Iterable[Path],
    par_path: Path,
    start_year: int,
    end_year: int,
) -> ir.Table:
    """Construit l'expression ibis de la table commune du captage x année x substance."""
    data_dirs = list(data_dirs)
    plv_raw = _read(con, find_cap_files(data_dirs, "PLV"))
    res_raw = _read(con, find_cap_files(data_dirs, "RES"))

    plv = (
        plv_raw.select(
            "referenceprel",
            code_captage=_.cdreseau,
            inseecommune=_.inseecommune.strip().lpad(5, "0"),
            nature_eau=_.inae.strip(),
            codebss=_.codebss.strip().nullif(""),
            annee=_.dateprel.re_extract(r"(\d{4})", 1).try_cast("int32"),
        )
        .filter(_.annee.between(start_year, end_year), _.inseecommune.notnull())
        .distinct(on="referenceprel", keep="first")
    )
    res = res_raw.select(
        "referenceprel",
        cdparametresiseeaux=_.cdparametresiseeaux.strip(),
        valeur=_valeur_ug_l(res_raw),
    )

    ref = read_pesticides_ref(con, par_path).rename(code_substance="cdparametresiseeaux")
    joined = res.join(ref, res.cdparametresiseeaux == ref.code_substance)
    colonnes_substance = [
        "cdparametresiseeaux",
        "libminparametre",
        "casparam",
        "categorie_2",
        "categorie_3",
        "limite_qualite",
        "limite_indicative",
        "valeur_sanitaire",
    ]
    mesures = (
        joined.select("referenceprel", "valeur", *colonnes_substance)
        .group_by(["referenceprel", *colonnes_substance])
        .aggregate(valeur=_.valeur.max())
        .join(plv, "referenceprel")
    )
    mesures = _appliquer_reclassements(mesures)

    quantifie = _.valeur > 0
    maille = [
        "inseecommune",
        "annee",
        *colonnes_substance,
    ]
    agg = mesures.group_by(maille).aggregate(
        n_captages=_.code_captage.nunique(),
        n_captages_eso=_.code_captage.nunique(where=_.nature_eau == "ESO"),
        n_captages_esu=_.code_captage.nunique(where=_.nature_eau == "ESU"),
        n_prelevements=_.referenceprel.nunique(),
        n_prelevements_quantifies=_.referenceprel.nunique(where=quantifie),
        n_depassements=_.referenceprel.nunique(where=_.valeur > _.limite_qualite),
        n_depassements_indicatifs=_.referenceprel.nunique(where=_.valeur > _.limite_indicative),
        n_sup_valeur_sanitaire=_.referenceprel.nunique(where=_.valeur > _.valeur_sanitaire),
        n_prel_sup_2=_.referenceprel.nunique(where=_.valeur > SEUIL_BRUTE_SUBSTANCE),
        conc_max=_.valeur.max(),
        conc_moyenne=_.valeur.mean(where=quantifie),
        codes_bss=_.codebss.collect(where=_.codebss.notnull(), distinct=True, order_by=_.codebss),
    )
    agg = agg.mutate(ratio_depassements=_.n_depassements.cast("float64") / _.n_prelevements)
    return agg.select(
        "inseecommune",
        "annee",
        *colonnes_substance,
        "n_captages",
        "n_captages_eso",
        "n_captages_esu",
        "n_prelevements",
        "n_prelevements_quantifies",
        "n_depassements",
        "ratio_depassements",
        "n_depassements_indicatifs",
        "n_sup_valeur_sanitaire",
        "n_prel_sup_2",
        "conc_max",
        "conc_moyenne",
        "codes_bss",
    ).order_by(["inseecommune", "annee", "cdparametresiseeaux"])
