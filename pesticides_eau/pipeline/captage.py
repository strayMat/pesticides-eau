"""Construit la table des pesticides mesurés aux captages, par commune, année et substance.

Source et périmètre
-------------------
Le pipeline lit le jeu SISE-Eaux « Résultats du contrôle sanitaire de l'eau du robinet » :
https://www.data.gouv.fr/datasets/resultats-du-controle-sanitaire-de-leau-du-robinet

Seuls les fichiers ``CAP_PLV_*.txt`` (prélèvements aux captages, eaux brutes) et ``CAP_RES_*.txt``
(résultats associés) sont lus. Les fichiers des autres installations, notamment ``UDI_*``, ``TTP_*``
et ``DIS_*``, sont ignorés. La commune retenue est ``inseecommune`` du prélèvement, c'est-à-dire la
commune du point de surveillance du captage, et non la liste des communes desservies.

Sélection des pesticides
------------------------
Les pesticides sont séparés des autres substances par **deux filtres complémentaires** :

1. ``read_pesticides_ref`` ne conserve dans le référentiel PAR que les paramètres dont
   ``libfamilleparam`` commence par ``PESTICIDES`` **ou** dont ``cdfamilleparam`` vaut ``LP``, ``LN``
   ou ``LC``. Le premier critère capture les familles de pesticides ; le second capture les
   métabolites pertinents (``LP``), non pertinents (``LN``) et pertinents par défaut (``LC``), même
   lorsque leur libellé de famille ne commence pas par ``PESTICIDES``. Les codes d'agrégats listés
   dans ``CODES_AGREGATS`` (totaux pesticides et regroupements de substances) sont exclus.
2. ``build_pesticides_captage_substance`` effectue une **jointure interne** entre les résultats et
   cette référence filtrée. Un code absent de la référence — nitrate, paramètre microbiologique,
   total exclu ou autre substance — est donc supprimé du résultat final. Les lignes PAR sont aussi
   dédupliquées par code SISE avant cette jointure.

Catégorie et seuils DME
-----------------------
La référence ``references_dme_v2_14112025.csv`` est jointe par code SISE. Ses catégories et ses seuils
ont priorité. Pour un code absent de cette référence, le repli PAR classe les familles ``LP``, ``LN``
et ``LC`` comme métabolites respectivement pertinents, non pertinents et pertinents par défaut ; les
autres paramètres retenus sont des substances actives. Les seuils de repli sont 0,1 µg/L pour la
limite de qualité, 0,9 µg/L pour l'indicateur d'un métabolite non pertinent et 0,1/0,7 µg/L pour la
valeur sanitaire des substances pertinentes sans valeur DME spécifique.

Les changements de pertinence datés de R471811 et des métabolites ESA/NOA/OXA du métolachlore sont
appliqués selon l'année. La méthodologie source est « Dans mon eau », version 2 du 14 novembre 2025,
pages 8 à 18 :
https://dansmoneau.fr/wp-content/uploads/sites/37/2025/11/methodologie-dme_v2_14112025.pdf

Transformations et agrégation
-----------------------------
Les valeurs ``rsana`` sont converties en nombres, mises à zéro lorsque ``rssigne = "<"`` et converties
de ng/L en µg/L. Les prélèvements republiés sont dédupliqués par ``referenceprel`` ; lorsque le même
paramètre apparaît plusieurs fois dans un prélèvement, sa valeur maximale est conservée. La table
finale est agrégée par commune du captage x année x substance et conserve les substances analysées
même sans quantification.

Le grain, l'URL des données et la description de chaque colonne sont centralisés dans
:mod:`pesticides_eau.data_schema`. Les seuils DME y sont utilisés comme indicateurs sur les eaux
brutes, pas comme un bilan de conformité de l'eau distribuée. Les sommes réglementaires par
prélèvement ne sont pas calculées dans cette table agrégée par substance.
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
    SEUIL_BRUTE_SUBSTANCE,
    SEUIL_EDCH_SUBSTANCE,
    SEUIL_METABOLITE_NON_PERTINENT,
    TOTAL_FAMILY_CODE,
    TOTAL_FAMILY_LABEL,
)
from pesticides_eau.pipeline.utils import (
    CODES_AGREGATS as CODES_AGREGATS,
)
from pesticides_eau.pipeline.utils import (
    FAMILLES_METABOLITES,
    pesticide_family_predicates,
)

logger = logging.getLogger(__name__)

RECLASSEMENTS_NON_PERTINENTS = {
    2025: ("471811R", "R471811"),
    2023: ("ESAMTC", "MTCESA", "MTCNOA", "NOAMTC"),
    2022: ("OXAMTC", "MTCOXA"),
}

COLONNES_SUBSTANCE = (
    "cdparametresiseeaux",
    "libminparametre",
    "casparam",
    "cdfamilleparam",
    "libfamilleparam",
    "categorie_2",
    "categorie_3",
    "limite_qualite",
    "limite_indicative",
    "valeur_sanitaire",
)


def find_cap_files(dirs: Iterable[Path], kind: str) -> list[Path]:
    """Trouve uniquement les fichiers CAP d'un type donné dans les dossiers fournis.

    Args:
        dirs: Dossiers d'archives extraites, parcourus récursivement.
        kind: ``PLV`` pour les prélèvements ou ``RES`` pour les résultats.

    Returns:
        Les chemins ``CAP_PLV_*.txt`` ou ``CAP_RES_*.txt``, triés par dossier puis par nom.

    Raises:
        FileNotFoundError: si aucun fichier ne correspond. Les fichiers UDI, TTP, DIS et les autres types
            d'installation ne sont jamais retournés.
    """
    dirs = list(dirs)
    files = [f for d in dirs for f in sorted(Path(d).rglob(f"CAP_{kind}_*.txt"))]
    if not files:
        msg = f"Aucun fichier CAP_{kind}_*.txt trouvé dans {dirs}"
        raise FileNotFoundError(msg)
    return files


def find_par_file(ref_dir: Path) -> Path:
    """Retourne le référentiel PAR le plus récent selon le tri lexicographique des noms.

    Args:
        ref_dir: Dossier de l'archive ``eaurob-ref-AAAAMMJJ`` extraite.

    Returns:
        Le dernier chemin ``PAR_*.csv`` trié par nom, parcouru récursivement.

    Raises:
        FileNotFoundError: si le dossier ne contient aucun référentiel PAR.
    """
    files = sorted(Path(ref_dir).rglob("PAR_*.csv"))
    if not files:
        msg = f"Aucun référentiel PAR_*.csv dans {ref_dir}"
        raise FileNotFoundError(msg)
    return files[-1]


def _read(con: ibis.BaseBackend, files: list[Path]) -> ir.Table:
    """Lit des CSV SISE en varchar, avec en-tête et union par nom de colonne.

    La lecture en varchar évite que DuckDB ne devine des types différents entre archives mensuelles ;
    les conversions sont faites explicitement dans les étapes suivantes.
    """
    return con.read_csv([str(f) for f in files], all_varchar=True, union_by_name=True, header=True)


def _null_string() -> ir.StringValue:
    """Retourne une expression NULL typée string pour les branches Ibis."""
    return ibis.null().cast("string")


def _null_float() -> ir.FloatingValue:
    """Retourne une expression NULL typée float64 pour les branches Ibis."""
    return ibis.null().cast("float64")


def read_pesticides_ref(con: ibis.BaseBackend, par_path: Path) -> ir.Table:
    """Construit la référence des seuls pesticides, avec catégories et seuils DME ou repli PAR.

    Le filtre PAR retient ``libfamilleparam LIKE 'PESTICIDES%'`` ou les familles de métabolites
    ``LP``, ``LN`` et ``LC``. Les agrégats de ``CODES_AGREGATS`` sont exclus et une seule ligne est
    conservée par code SISE. Cette table sert ensuite de filtre par jointure interne dans le pipeline :
    les nitrates et toutes les autres substances hors référence ne sont pas propagés.

    Exemple daté — familles incluses dans ``PAR_20260812.csv`` :

    Les 13 familles entièrement incluses, soit 477 paramètres, sont :

    - ``AM`` — PESTICIDES AMIDES, ACETAMIDES, … (56) ;
    - ``AR`` — PESTICIDES ARYLOXYACIDES (25) ;
    - ``CR`` — PESTICIDES CARBAMATES (75) ;
    - ``LC`` — MÉTABOLITES DONT LA PERTINENCE N'A PAS ÉTÉ CARACTÉRISÉE (140) ;
    - ``LN`` — MÉTABOLITES NON PERTINENTS (14) ;
    - ``LP`` — MÉTABOLITES PERTINENTS (22) ;
    - ``NA`` — PESTICIDES NITROPHENOLS ET ALCOOLS (16) ;
    - ``PS`` — PESTICIDES SULFONYLUREES (26) ;
    - ``PT`` — PESTICIDES PYRETHRINOIDES (27) ;
    - ``ST`` — PESTICIDES STROBILURINES (8) ;
    - ``TC`` — PESTICIDES TRICETONES (3) ;
    - ``TZ`` — PESTICIDES TRIAZOLES (33) ;
    - ``US`` — PESTICIDES UREES SUBSTITUEES (32).

    Quatre familles sont partiellement incluses après exclusion de codes agrégés :

    - ``OC`` — PESTICIDES ORGANOCHLORES (38/40) ;
    - ``OP`` — PESTICIDES ORGANOPHOSPHORES (105/106) ;
    - ``PD`` — PESTICIDES DIVERS (271/273) ;
    - ``TR`` — PESTICIDES TRIAZINES (27/31).

    Cette liste illustre un référentiel daté, pas une liste figée. Pour auditer une autre version,
    utiliser le notebook ``notebooks/audit_familles_pesticides.py``.

    La jointure avec la référence DME est une jointure gauche afin de conserver les codes PAR absents
    de DME. Les catégories et seuils DME non nuls ont priorité. À défaut, ``LP``, ``LN`` et ``LC``
    déterminent la pertinence du métabolite ; les autres codes retenus sont des substances actives.
    Les replis de seuils sont 0,1 µg/L pour la qualité, 0,9 µg/L pour l'indicateur des métabolites non
    pertinents et 0,1/0,7 µg/L pour leur valeur sanitaire lorsqu'elle est applicable.

    Args:
        con: Connexion Ibis utilisée pour lire les CSV.
        par_path: Chemin du fichier ``PAR_*.csv`` le plus récent.

    Returns:
        Une expression Ibis avec une ligne par code SISE pesticide et les colonnes ``cdfamilleparam``,
        ``libfamilleparam``, ``categorie_2``, ``categorie_3``, ``limite_qualite``,
        ``limite_indicative`` et ``valeur_sanitaire``.
    """
    par = _read(con, [par_path])
    famille_pesticides, famille_metabolite, aggregate = pesticide_family_predicates(par)
    par = (
        par.filter((famille_pesticides | famille_metabolite) & ~aggregate)
        .select(
            cdparametresiseeaux=par.cdparametresiseeaux.strip(),
            libminparametre=par.libminparametre,
            casparam=par.casparam.nullif(""),
            cdfamilleparam=par.cdfamilleparam.strip(),
            libfamilleparam=par.libfamilleparam,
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
        "cdfamilleparam",
        "libfamilleparam",
        categorie_2=categorie_2,
        categorie_3=categorie_3,
        limite_qualite=limite_qualite,
        limite_indicative=limite_indicative,
        valeur_sanitaire=valeur_sanitaire,
    )


def _valeur_ug_l(res: ir.Table) -> ir.FloatingValue:
    """Convertit le résultat SISE en µg/L et transforme les non-quantifications en zéro.

    Si ``rsana`` existe, cette colonne est utilisée et ``rssigne = "<"`` force la valeur à zéro.
    Sinon, ``valtraduite`` est utilisée. Les virgules décimales sont remplacées par des points et les
    valeurs ``ng/L`` sont divisées par 1 000 ; les autres unités sont supposées être déjà en µg/L.
    """
    if "rsana" in res.columns:
        brute = res.rsana.replace(",", ".").try_cast("float64")
        brute = ibis.ifelse(res.rssigne.strip() == "<", 0.0, brute)
    else:
        brute = res.valtraduite.replace(",", ".").try_cast("float64")
    unite = res.cdunitereferencesiseeaux.strip()
    return ibis.ifelse(unite == "ng/L", brute / 1000, brute)


def _appliquer_reclassements(mesures: ir.Table) -> ir.Table:
    """Applique les changements de pertinence DME en vigueur à l'année du prélèvement.

    Pour chaque année de bascule de ``RECLASSEMENTS_NON_PERTINENTS``, les années antérieures sont
    forcées à ``pertinent`` avec les seuils de 0,1 et 0,1/0,7 µg/L. À partir de l'année de bascule,
    la catégorie et les seuils de la référence DME sont conservés.
    """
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


def _lire_resultats(con: ibis.BaseBackend, data_dirs: Iterable[Path]) -> ir.Table:
    """Lit les fichiers ``CAP_RES`` en µg/L avec ``referenceprel`` et le code SISE nettoyé."""
    res_raw = _read(con, find_cap_files(data_dirs, "RES"))
    return res_raw.select(
        "referenceprel",
        cdparametresiseeaux=_.cdparametresiseeaux.strip(),
        valeur=_valeur_ug_l(res_raw),
    )


def prepare_measurements(
    con: ibis.BaseBackend,
    data_dirs: Iterable[Path],
    par_path: Path,
    start_year: int,
    end_year: int,
) -> ir.Table:
    """Prépare les mesures pesticide par prélèvement et substance, seuils DME appliqués.

    Socle commun aux deux tables (substance et famille aux captages) :

    1. lire seulement ``CAP_PLV`` et ``CAP_RES`` avec :func:`find_cap_files` ;
    2. extraire l'année, la commune INSEE, le captage, la nature de l'eau et le code BSS des
       prélèvements, filtrer les bornes d'années et dédupliquer par ``referenceprel`` ;
    3. convertir les résultats en µg/L avec :func:`_valeur_ug_l` ;
    4. joindre les résultats à :func:`read_pesticides_ref` par une **jointure interne**, qui écarte
       tous les paramètres non retenus comme pesticides, puis garder le maximum par prélèvement et
       substance et joindre les prélèvements CAP ;
    5. appliquer les reclassements DME annuels (:func:`_appliquer_reclassements`).

    Args:
        con: Connexion Ibis, normalement DuckDB.
        data_dirs: Dossiers contenant les archives annuelles ou mensuelles extraites.
        par_path: Référentiel PAR utilisé pour sélectionner les pesticides.
        start_year: Première année incluse.
        end_year: Dernière année incluse.

    Returns:
        Une ligne par prélèvement x substance pesticide, avec ``referenceprel``, ``valeur`` (µg/L,
        non-quantifications à zéro), les colonnes de toute substance retenue
        (:data:`COLONNES_SUBSTANCE`) et celles du prélèvement : ``code_captage``, ``inseecommune``,
        ``nature_eau``, ``codebss`` et ``annee``.
    """
    data_dirs = list(data_dirs)
    plv_raw = _read(con, find_cap_files(data_dirs, "PLV"))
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
    res = _lire_resultats(con, data_dirs)
    ref = read_pesticides_ref(con, par_path).rename(code_substance="cdparametresiseeaux")
    joined = res.join(ref, res.cdparametresiseeaux == ref.code_substance)
    mesures = (
        joined.select("referenceprel", "valeur", *COLONNES_SUBSTANCE)
        .group_by(["referenceprel", *COLONNES_SUBSTANCE])
        .aggregate(valeur=_.valeur.max())
        .join(plv, "referenceprel")
    )
    return _appliquer_reclassements(mesures)


def _indicateurs_seuils(mesures: ir.Table) -> ir.Table:
    """Ajoute les indicateurs booléens de quantification et de dépassement des seuils DME."""
    return mesures.mutate(
        est_quantifie=_.valeur > 0,
        est_depassement=_.valeur > _.limite_qualite,
        est_depassement_indicatif=_.valeur > _.limite_indicative,
        est_depassement_sanitaire=_.valeur > _.valeur_sanitaire,
    )


def _aggregate_commune(
    table: ir.Table,
    maille: list[str],
    metriques: dict[str, ir.Value],
) -> ir.Table:
    """Agrège des lignes par prélèvement au grain commune du captage x année + ``maille``.

    La table doit porter ``referenceprel``, ``code_captage``, ``nature_eau`` et les indicateurs
    booléens ``est_quantifie``, ``est_depassement``, ``est_depassement_indicatif`` et
    ``est_depassement_sanitaire`` (voir :func:`_indicateurs_seuils`), calculés sur la quantité qui
    intéresse l'appelant (substance ou famille). Les ``metriques`` propres à chaque grain sont
    agrégées dans le même passage ; ``ratio_depassements`` est ajouté ensuite.
    """
    agg = table.group_by(maille).aggregate(
        n_captages=_.code_captage.nunique(),
        n_captages_eso=_.code_captage.nunique(where=_.nature_eau == "ESO"),
        n_captages_esu=_.code_captage.nunique(where=_.nature_eau == "ESU"),
        n_prelevements=_.referenceprel.nunique(),
        n_prelevements_quantifies=_.referenceprel.nunique(where=_.est_quantifie),
        n_depassements=_.referenceprel.nunique(where=_.est_depassement),
        n_depassements_indicatifs=_.referenceprel.nunique(where=_.est_depassement_indicatif),
        n_sup_valeur_sanitaire=_.referenceprel.nunique(where=_.est_depassement_sanitaire),
        **metriques,
    )
    return agg.mutate(ratio_depassements=_.n_depassements.cast("float64") / _.n_prelevements)


def build_pesticides_captage_substance(
    con: ibis.BaseBackend,
    data_dirs: Iterable[Path],
    par_path: Path,
    start_year: int,
    end_year: int,
) -> ir.Table:
    """Construit l'expression Ibis commune du captage x année x substance pesticide.

    Les mesures par prélèvement et substance viennent de :func:`prepare_measurements` (lecture des
    seuls ``CAP_PLV`` et ``CAP_RES``, filtre PAR, conversion en µg/L, reclassements DME annuels).
    Elles sont ensuite agrégées par ``inseecommune``, ``annee`` et substance via
    :func:`_aggregate_commune`, avec les compteurs propres aux substances : dépassement du seuil
    eaux brutes de 2 µg/L, concentration moyenne et codes BSS des captages.

    Args:
        con: Connexion Ibis, normalement DuckDB.
        data_dirs: Dossiers contenant les archives annuelles ou mensuelles extraites.
        par_path: Référentiel PAR utilisé pour sélectionner les pesticides.
        start_year: Première année incluse.
        end_year: Dernière année incluse.

    Returns:
        Une expression Ibis triée par commune, année et code SISE. Le schéma détaillé, les types et
        l'URL des données sont documentés dans :mod:`pesticides_eau.data_schema`.
    """
    mesures = _indicateurs_seuils(prepare_measurements(con, data_dirs, par_path, start_year, end_year))
    agg = _aggregate_commune(
        mesures,
        ["inseecommune", "annee", *COLONNES_SUBSTANCE],
        {
            "n_prel_sup_2": _.referenceprel.nunique(where=_.valeur > SEUIL_BRUTE_SUBSTANCE),
            "conc_max": _.valeur.max(),
            "conc_moyenne": _.valeur.mean(where=_.est_quantifie),
            "codes_bss": _.codebss.collect(where=_.codebss.notnull(), distinct=True, order_by=_.codebss),
        },
    )
    return agg.select(
        "inseecommune",
        "annee",
        *COLONNES_SUBSTANCE,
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


def build_pesticides_captage_famille(
    con: ibis.BaseBackend,
    data_dirs: Iterable[Path],
    par_path: Path,
    start_year: int,
    end_year: int,
) -> ir.Table:
    """Construit l'expression Ibis agrégée par commune, année et famille de pesticides.

    L'agrégation par famille part des mêmes mesures au niveau prélèvement x substance que
    :func:`build_pesticides_captage_substance`, puis regroupe par famille PAR (``cdfamilleparam``).
    Une ligne ``TOTAL`` (libellé « Tous les pesticides inclus ») est ajoutée par prélèvement avant
    l'agrégation communale : elle somme toutes les substances retenues par le filtre PAR, y compris
    les métabolites non pertinents ``LN``. Pour ``TOTAL`` comme pour une famille, ``conc_max`` est
    le maximum d'une concentration individuelle et ``conc_somme_max`` le maximum annuel par commune
    de la somme calculée dans un prélèvement.

    Les comptes de prélèvements sont des nombres distincts : un prélèvement analysant plusieurs
    substances de la même famille n'est compté qu'une fois. Les dépassements comptent les
    prélèvements où au moins une substance de la famille dépasse son propre seuil.

    Args:
        con: Connexion Ibis, normalement DuckDB.
        data_dirs: Dossiers contenant les archives annuelles ou mensuelles extraites.
        par_path: Référentiel PAR utilisé pour sélectionner les pesticides.
        start_year: Première année incluse.
        end_year: Dernière année incluse.

    Returns:
        Une expression Ibis triée par commune, année et code famille, avec une ligne par
        commune x année x famille de pesticides, ligne ``TOTAL`` incluse.
    """
    mesures = _indicateurs_seuils(prepare_measurements(con, data_dirs, par_path, start_year, end_year))
    par_prelevement_famille = mesures.group_by([
        "referenceprel",
        "code_captage",
        "inseecommune",
        "annee",
        "nature_eau",
        "cdfamilleparam",
        "libfamilleparam",
    ]).aggregate(
        n_substances=_.cdparametresiseeaux.nunique(),
        concentration_somme=_.valeur.sum(),
        est_quantifie=_.est_quantifie.any(),
        est_depassement=_.est_depassement.any(),
        est_depassement_indicatif=_.est_depassement_indicatif.any(),
        est_depassement_sanitaire=_.est_depassement_sanitaire.any(),
        conc_max=_.valeur.max(),
    )
    total_prelevement = (
        mesures.group_by([
            "referenceprel",
            "code_captage",
            "inseecommune",
            "annee",
            "nature_eau",
        ])
        .aggregate(
            n_substances=_.cdparametresiseeaux.nunique(),
            concentration_somme=_.valeur.sum(),
            est_quantifie=_.est_quantifie.any(),
            est_depassement=_.est_depassement.any(),
            est_depassement_indicatif=_.est_depassement_indicatif.any(),
            est_depassement_sanitaire=_.est_depassement_sanitaire.any(),
            conc_max=_.valeur.max(),
        )
        .mutate(
            cdfamilleparam=ibis.literal(TOTAL_FAMILY_CODE),
            libfamilleparam=ibis.literal(TOTAL_FAMILY_LABEL),
        )
    )
    colonnes_prelevement = [
        "referenceprel",
        "code_captage",
        "inseecommune",
        "annee",
        "nature_eau",
        "cdfamilleparam",
        "libfamilleparam",
        "n_substances",
        "concentration_somme",
        "est_quantifie",
        "est_depassement",
        "est_depassement_indicatif",
        "est_depassement_sanitaire",
        "conc_max",
    ]
    par_prelevement_famille = par_prelevement_famille.select(*colonnes_prelevement).union(
        total_prelevement.select(*colonnes_prelevement), distinct=False
    )

    agg = _aggregate_commune(
        par_prelevement_famille,
        ["inseecommune", "annee", "cdfamilleparam", "libfamilleparam"],
        {
            "n_substances_max": _.n_substances.max(),
            "conc_max": _.conc_max.max(),
            "conc_somme_max": _.concentration_somme.max(),
            "conc_somme_moyenne": _.concentration_somme.mean(where=_.concentration_somme > 0),
        },
    )
    return agg.select(
        "inseecommune",
        "annee",
        "cdfamilleparam",
        "libfamilleparam",
        "n_captages",
        "n_captages_eso",
        "n_captages_esu",
        "n_prelevements",
        "n_prelevements_quantifies",
        "n_depassements",
        "ratio_depassements",
        "n_depassements_indicatifs",
        "n_sup_valeur_sanitaire",
        "n_substances_max",
        "conc_max",
        "conc_somme_max",
        "conc_somme_moyenne",
    ).order_by(["inseecommune", "annee", "cdfamilleparam"])
