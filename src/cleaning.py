"""Nettoyage de products_nutrition : chaque règle est une fonction pure qui prend un DataFrame et renvoie le DataFrame
nettoyé avec son compte rendu. Cette même signature permet de tester chaque règle seule et de les enchaîner dans clean.
"""

import re
from dataclasses import dataclass, field

import pandas as pd

# Constantes métier
KJ_PER_KCAL = 4.184
SALT_PER_SODIUM = 2.5
KCAL_MAX = 900.0                    # 100 g de lipides purs = 900 kcal
KJ_MAX = KCAL_MAX * KJ_PER_KCAL
SODIUM_MAX = 40.0                   # le sodium représente environ 40 % de la masse du sel
# Rapport kJ / kcal plausible, autour de 4,184
KJ_KCAL_RATIO_MIN = 3.9
KJ_KCAL_RATIO_MAX = 4.5
SUGARS_TOLERANCE = 0.5
SATURATED_TOLERANCE = 0.5
SALT_SODIUM_TOLERANCE = 0.1
ENERGY_RELATIVE_TOLERANCE = 0.5
# Sous 50 kcal, un écart de 50 % au calcul 4/4/9 ne fait que quelques kcal : on corrigerait des valeurs justes
ENERGY_MIN_REFERENCE = 50.0
LOW_FAT_THRESHOLD = 0.5             # sous ce seuil, les saturées sont nulles, par arrondi d'étiquetage
UPPERCASE_MIN_LETTERS = 4           # en dessous, on garde les sigles tels quels
ALCOHOL_GROUP = "en:alcoholic-beverages"

# Composantes du Nutri-Score : une ligne sans aucune d'elles est inutilisable
KEY_NUTRIENTS = [
    "energy_kcal_100g", "energy_kj_100g", "saturated_fat_100g",
    "sugars_100g", "proteins_100g", "salt_100g", "sodium_100g",
]

# Colonnes converties en float64 / string par type_columns
NUTRIENT_COLUMNS = [
    "energy_kcal_100g", "energy_kj_100g", "fat_100g", "saturated_fat_100g",
    "carbohydrates_100g", "sugars_100g", "fiber_100g", "proteins_100g",
    "salt_100g", "sodium_100g", "fruits_vegetables_legumes_100g", "completeness",
]
STRING_COLUMNS = ["code", "product_name", "brands", "ingredients_text", "allergens", "serving_size"]

# Tous les textes envoyés à la base, où l'on cherche les octets nuls que PostgreSQL refuse
ALL_TEXT_COLUMNS = STRING_COLUMNS + ["main_category", "food_groups_tag_1", "food_groups_tag_2", "nutriscore_grade"]
NUL = "\x00"

# Textes où une chaîne vide veut dire manquant, pas allergens, où elle veut dire aucun allegène
TEXT_COLUMNS = ["product_name", "brands", "ingredients_text", "serving_size"]

# Bornes minimum et maximum en g/100 g, en kcal ou en kJ pour l'énergie
RANGES = {
    "fat_100g": (0, 100),
    "saturated_fat_100g": (0, 100),
    "carbohydrates_100g": (0, 100),
    "sugars_100g": (0, 100),
    "fiber_100g": (0, 100),
    "proteins_100g": (0, 100),
    "salt_100g": (0, 100),
    "sodium_100g": (0, SODIUM_MAX),
    "fruits_vegetables_legumes_100g": (0, 100),
    "energy_kcal_100g": (0, KCAL_MAX),
    "energy_kj_100g": (0, KJ_MAX),
}

# Colonnes dont le manque est signalé par un drapeau <colonne>_missing, sans remplir la valeur.
# Les autres colonnes sont gardées telles quelles. energy_kcal_100g reçoit son drapeau dans derive_missing_energy,
# allergens dans handle_allergens_unknown, et salt / sodium sont dérivés l'un de l'autre.
FLAG_COLUMNS = [
    "brands", "product_name", "ingredients_text", "nova_group",
    "fat_100g", "proteins_100g", "fiber_100g", "fruits_vegetables_legumes_100g",
    "carbohydrates_100g", "sugars_100g", "saturated_fat_100g",
]


@dataclass
class RuleReport:
    """Compte rendu d'une règle pour le rapport avant / après. Une ligne touchée par plusieurs sous-règles compte une fois."""

    rule: str
    rows_before: int
    rows_after: int
    rows_touched: int
    details: dict[str, int] = field(default_factory=dict)


def _report(
    rule: str,
    before: pd.DataFrame,
    after: pd.DataFrame,
    touched: pd.Series | None = None,
    **details: int,
) -> RuleReport:
    """Construit un compte rendu. touched est le masque des lignes dont une valeur a changé."""
    n_touched = 0 if touched is None else int(touched.fillna(False).astype(bool).sum())
    return RuleReport(
        rule=rule,
        rows_before=len(before),
        rows_after=len(after),
        rows_touched=n_touched,
        details={key: int(value) for key, value in details.items()},
    )


# Fonctions utilitaires, qui ne sont pas des règles
def _grade(df: pd.DataFrame) -> pd.Series:
    """Grade en minuscules et sans espaces, pour comparer sans dépendre de la casse."""
    return df["nutriscore_grade"].astype("string").str.strip().str.lower()


def _atwater_kcal(df: pd.DataFrame) -> pd.Series:
    """Énergie recalculée par les facteurs d'Atwater 4/4/9, NA si un macronutriment manque."""
    return 4 * df["carbohydrates_100g"] + 4 * df["proteins_100g"] + 9 * df["fat_100g"]


def _is_alcohol(df: pd.DataFrame) -> pd.Series:
    """Boissons alcoolisées : l'alcool apporte de l'énergie que les macronutriments n'expliquent pas."""
    return df["food_groups_tag_1"].astype("string").eq(ALCOHOL_GROUP).fillna(False).astype(bool)


def _recompute_energy(res: pd.DataFrame, mask: pd.Series) -> None:
    """Remplace les kcal par le 4/4/9 et réaligne les kJ sur les lignes du masque. Modifie res, qui est déjà une copie."""
    new_kcal = _atwater_kcal(res).round(1)
    res["energy_kcal_100g"] = res["energy_kcal_100g"].mask(mask, new_kcal)
    res["energy_kj_100g"] = res["energy_kj_100g"].mask(mask, (new_kcal * KJ_PER_KCAL).round(1))


def _invalidate_energy(res: pd.DataFrame, mask: pd.Series) -> None:
    """Passe kcal et kJ à NA sur les lignes du masque. Garder les kJ laisserait derive_missing_energy refaire les kcal,
    et la règle se déclencherait de nouveau à chaque passage.
    """
    res["energy_kcal_100g"] = res["energy_kcal_100g"].mask(mask)
    res["energy_kj_100g"] = res["energy_kj_100g"].mask(mask)


def _effective_kcal(df: pd.DataFrame) -> pd.Series:
    """Kcal déclarées, sinon celles que derive_missing_energy tirera des kJ. Permet à fix_inconsistent_energy de contrôler
    dès la première passe des kcal qui n'existent pas encore.
    """
    return df["energy_kcal_100g"].fillna((df["energy_kj_100g"] / KJ_PER_KCAL).round(1))


def _changed(before: pd.Series, after: pd.Series) -> pd.Series:
    """Lignes où la valeur a vraiment changé. Passer de NA à une valeur compte, rester NA ne compte pas."""
    differs = (before.isna() != after.isna()) | (before.notna() & after.notna() & (before != after))
    return differs.fillna(False).astype(bool)


def _capitalize_first_letter(text: str) -> str:
    """Majuscule sur la première lettre et non sur le premier caractère : "1664 ROSEE" devient "1664 Rosee"."""
    return re.sub(r"[^\W\d_]", lambda match: match.group().upper(), text.lower(), count=1)


# Règles, dans l'ordre d'exécution
def type_columns(df: pd.DataFrame) -> tuple[pd.DataFrame, RuleReport]:
    """1. Types : textes en string, nutriments en float64. Une valeur non convertible devient NA au lieu de bloquer le nettoyage."""
    res = df.copy()
    coerced = pd.Series(False, index=res.index)
    columns_cast = 0

    for column in NUTRIENT_COLUMNS:
        if column not in res.columns:
            continue
        original = res[column]
        converted = pd.to_numeric(original, errors="coerce").astype("float64")
        coerced |= original.notna() & converted.isna()
        columns_cast += int(converted.dtype != original.dtype)
        res[column] = converted

    for column in STRING_COLUMNS:
        if column not in res.columns:
            continue
        original = res[column]
        converted = original.astype("string")
        columns_cast += int(converted.dtype != original.dtype)
        res[column] = converted

    return res, _report("type_columns", df, res, coerced, columns_cast=columns_cast, values_coerced=coerced.sum())


def _strip_nul_characters(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, int]:
    """ Sous-règle : octets nuls retirés des textes, car PostgreSQL les refuse dans un champ texte."""
    res = df.copy()
    touched = pd.Series(False, index=res.index)
    removed = 0
    for column in ALL_TEXT_COLUMNS:
        if column not in res.columns:
            continue
        text = res[column].astype("string")
        has_nul = text.str.contains(NUL, regex=False).fillna(False).astype(bool)
        if has_nul.any():   # une colonne sans octet nul n'est pas touchée, son type reste inchangé
            res[column] = text.mask(has_nul, text.str.replace(NUL, "", regex=False))
            touched |= has_nul
            removed += int(has_nul.sum())
    return res, touched, removed


def _blank_texts_to_na(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, int]:
    """Sous-règle : texte vide ou fait d'espaces -> NA. Sauf allergens, où une chaîne vide veut dire aucun allergène."""
    res = df.copy()
    touched = pd.Series(False, index=res.index)
    blanks = 0
    for column in TEXT_COLUMNS:
        if column not in res.columns:
            continue
        text = res[column].astype("string")
        blank = (text.str.strip() == "").fillna(False).astype(bool)
        res[column] = text.mask(blank)
        touched |= blank
        blanks += int(blank.sum())
    return res, touched, blanks


def _fix_uppercase_names(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, int]:
    """Sous-règle : noms tout en majuscules -> minuscules avec majuscule initiale. Les sigles courts sont gardés."""
    res = df.copy()
    name = res["product_name"].astype("string")
    letters = name.str.count(r"[^\W\d_]")
    shouting = (
        name.eq(name.str.upper()) & ~name.eq(name.str.lower()) & (letters >= UPPERCASE_MIN_LETTERS)
    ).fillna(False).astype(bool)
    fixed = name.copy()
    fixed[shouting] = name[shouting].map(_capitalize_first_letter)
    res["product_name"] = fixed
    return res, shouting, int(shouting.sum())


def _unify_brand_spelling(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, int]:
    """Sous-règle : chaque variante de casse d'une marque ramenée à la graphie la plus fréquente, pour la compter une fois."""
    res = df.copy()
    brands = res["brands"].astype("string")
    key = brands.str.strip().str.casefold()
    counts = pd.DataFrame({"key": key, "brand": brands}).dropna().groupby(["key", "brand"]).size().rename("n")
    best = counts.reset_index().sort_values(["key", "n", "brand"], ascending=[True, False, True])
    canonical = best.drop_duplicates("key").set_index("key")["brand"]
    unified = key.map(canonical)
    changed = (unified.notna() & (unified != brands)).fillna(False).astype(bool)
    res["brands"] = brands.mask(changed, unified)
    return res, changed, int(changed.sum())


def _strip_codes(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series, int]:
    """Sous-règle : espaces retirés autour du code-barres, sinon un même produit aurait deux codes."""
    res = df.copy()
    original = res["code"].astype("string")
    stripped = original.str.strip()
    changed = (stripped != original).fillna(False).astype(bool)
    res["code"] = stripped
    return res, changed, int(changed.sum())


def normalize_texts(df: pd.DataFrame) -> tuple[pd.DataFrame, RuleReport]:
    """2. Textes : cinq sous-règles enchaînées. Les octets nuls passent en premier, car un texte réduit à un octet nul
    devient vide, puis NA.
    """
    res = df
    touched = pd.Series(False, index=df.index)
    details: dict[str, int] = {}
    for name, step in (
        ("nul_removed", _strip_nul_characters),
        ("blank_to_na", _blank_texts_to_na),
        ("names_fixed", _fix_uppercase_names),
        ("brands_unified", _unify_brand_spelling),
        ("codes_stripped", _strip_codes),
    ):
        res, mask, count = step(res)
        touched |= mask
        details[name] = count
    return res, _report("normalize_texts", df, res, touched, **details)


def enforce_unique_code(df: pd.DataFrame) -> tuple[pd.DataFrame, RuleReport]:
    """3. Une seule fiche par code, la clé primaire de la base. Parmi les doublons, on garde la plus complète,
    puis la plus récente, puis la première rencontrée.
    """
    code = df["code"].astype("string")
    missing = (code.isna() | (code.str.strip() == "")).fillna(True).astype(bool)
    res = df.loc[~missing].reset_index(drop=True)

    sort_keys = [column for column in ("completeness", "last_modified_t") if column in res.columns]
    ranked = res.sort_values(sort_keys, ascending=False, kind="stable") if sort_keys else res
    kept = ranked.drop_duplicates(subset="code", keep="first")
    is_kept = res.index.isin(kept.index)
    counts = res["code"].value_counts()
    out = res.loc[is_kept].reset_index(drop=True)

    dropped = len(df) - len(out)
    report = _report(
        "enforce_unique_code", df, out, None,
        rows_without_code=missing.sum(), duplicates_removed=(~is_kept).sum(),
        codes_concerned=(counts > 1).sum(),
    )
    report.rows_touched = dropped  # lignes touchées = lignes supprimées
    return out, report


def normalize_grade(df: pd.DataFrame) -> tuple[pd.DataFrame, RuleReport]:
    """4. "unknown" et "not-applicable" deviennent NA, la cible n'est jamais remplie. Le drapeau grade_not_applicable,
    posé avant l'effacement, distingue un produit non noté par construction d'un manquant ordinaire.
    """
    res = df.copy()
    grade = _grade(res)
    not_applicable = grade.eq("not-applicable").fillna(False).astype(bool)
    unknown = grade.eq("unknown").fillna(False).astype(bool)

    previous = res["grade_not_applicable"].fillna(False) if "grade_not_applicable" in res.columns else False
    res["grade_not_applicable"] = (not_applicable | previous).astype("boolean")
    res["nutriscore_grade"] = res["nutriscore_grade"].mask(not_applicable | unknown, pd.NA)
    return res, _report(
        "normalize_grade", df, res, not_applicable | unknown,
        not_applicable=not_applicable.sum(), unknown=unknown.sum(),
    )


def drop_unclassifiable(df: pd.DataFrame) -> tuple[pd.DataFrame, RuleReport]:
    """5. Produits sans catégorie supprimés, comme le demande le TP. Sur nos données ils n'ont pas non plus de rayon,
    la condition sur les catégories suffit donc.
    """
    categories = df["categories_tags"]

    # NULL ou liste vide. isna ne voit pas les listes vides
    empty_list = categories.map(lambda x: hasattr(x, "__len__") and len(x) == 0)
    unclassifiable = (categories.isna() | empty_list).astype(bool)

    res = df.loc[~unclassifiable].reset_index(drop=True)
    return res, _report(
        "drop_unclassifiable", df, res, unclassifiable,  # lignes touchées = lignes supprimées
        unclassifiable_dropped=unclassifiable.sum(),
    )


def reconcile_salt_sodium(df: pd.DataFrame) -> tuple[pd.DataFrame, RuleReport]:
    """6. Relation exacte sel = sodium × 2,5. En cas d'écart le sel fait référence, et un manquant est dérivé de l'autre.
    Placée avant le bornage pour qu'une valeur dérivée soit bornée ensuite.
    """
    res = df.copy()
    salt, sodium = res["salt_100g"], res["sodium_100g"]

    inconsistent = (
        salt.notna() & sodium.notna()
        & ((salt - SALT_PER_SODIUM * sodium).abs() > SALT_SODIUM_TOLERANCE)
    )
    sodium = sodium.mask(inconsistent, salt / SALT_PER_SODIUM)

    salt_derived = salt.isna() & sodium.notna()
    sodium_derived = sodium.isna() & salt.notna()
    res["salt_100g"] = salt.mask(salt_derived, sodium * SALT_PER_SODIUM)
    res["sodium_100g"] = sodium.mask(sodium_derived, salt / SALT_PER_SODIUM)
    return res, _report(
        "reconcile_salt_sodium", df, res, inconsistent | salt_derived | sodium_derived,
        sodium_recomputed=inconsistent.sum(), salt_derived=salt_derived.sum(), sodium_derived=sodium_derived.sum(),
    )


def reconcile_kcal_kj(df: pd.DataFrame) -> tuple[pd.DataFrame, RuleReport]:
    """7. Si le rapport kJ / kcal sort de 3,9 à 4,5, les kcal sont recalculées depuis les kJ.
    Les kcal nulles ou absentes sont laissées aux règles 13 et 15.
    """
    res = df.copy()
    kcal, kj = res["energy_kcal_100g"], res["energy_kj_100g"]

    ratio = kj / kcal
    inconsistent = (
        kcal.notna() & kj.notna() & (kcal > 0) & (kj > 0)
        & ~ratio.between(KJ_KCAL_RATIO_MIN, KJ_KCAL_RATIO_MAX)
    )

    new_kcal = (kj / KJ_PER_KCAL).round(1)
    # Compté seulement si la valeur change : l'arrondi peut laisser un rapport hors plage sur de très petites valeurs
    changed = (inconsistent & (new_kcal != kcal)).fillna(False).astype(bool)

    res["energy_kcal_100g"] = kcal.mask(changed, new_kcal)
    return res, _report(
        "reconcile_kcal_kj", df, res, changed,
        ratio_inconsistent=inconsistent.sum(), kcal_recomputed=changed.sum(),
    )


def neutralize_range(
    df: pd.DataFrame, column: str, low: float, high: float
) -> tuple[pd.DataFrame, RuleReport]:
    """8. Valeur hors bornes -> NA, jamais remplacée, car on ne peut pas deviner la bonne valeur."""
    res = df.copy()
    values = res[column]
    invalid = values.notna() & ~values.between(low, high)
    res[column] = values.mask(invalid)
    return res, _report(f"neutralize_range:{column}", df, res, invalid, invalid_to_na=invalid.sum())


def neutralize_subpart_above_total(df: pd.DataFrame) -> tuple[pd.DataFrame, RuleReport]:
    """9. Des sucres au-dessus des glucides, ou des saturées au-dessus des lipides, sont impossibles.
    La sous-partie devient NA, le total est gardé.
    """
    res = df.copy()
    sugars, carbs = res["sugars_100g"], res["carbohydrates_100g"]
    sat, fat = res["saturated_fat_100g"], res["fat_100g"]

    sugars_above = sugars.notna() & carbs.notna() & (sugars > carbs + SUGARS_TOLERANCE)
    saturated_above = sat.notna() & fat.notna() & (sat > fat + SATURATED_TOLERANCE)

    res["sugars_100g"] = sugars.mask(sugars_above)
    res["saturated_fat_100g"] = sat.mask(saturated_above)
    return res, _report(
        "neutralize_subpart_above_total", df, res, sugars_above | saturated_above,
        sugars_above_carbs=sugars_above.sum(), saturated_above_fat=saturated_above.sum(),
    )


def handle_allergens_unknown(df: pd.DataFrame) -> tuple[pd.DataFrame, RuleReport]:
    """10. Une chaîne vide sans ingrédients veut dire inconnu, avec ingrédients elle veut dire aucun allergène déclaré.
    Le drapeau allergens_missing est calculé avant l'effacement des chaînes vides.
    """
    res = df.copy()
    allergens = res["allergens"].astype("string")
    is_empty = allergens.eq("").fillna(False).astype(bool)
    no_ingredients = res["ingredients_text"].isna()
    empty_no_ingredients = (is_empty & no_ingredients).astype(bool)

    unknown = (allergens.isna() | empty_no_ingredients).astype(bool)
    res["allergens_missing"] = unknown.astype("boolean")
    res["allergens"] = allergens.mask(empty_no_ingredients)
    return res, _report(
        "handle_allergens_unknown", df, res, empty_no_ingredients,
        flagged=unknown.sum(), empty_to_na=empty_no_ingredients.sum(),
        none_declared=(is_empty & ~no_ingredients).sum(),
    )


def missing_strategy(
    df: pd.DataFrame, columns: list[str] = FLAG_COLUMNS
) -> tuple[pd.DataFrame, RuleReport]:
    """11. Manquants signalés par un drapeau, jamais remplis : l'imputation se fait dans le pipeline ML, après le split."""
    res = df.copy()
    for column in columns:
        flag_name = f"{column}_missing"
        # Un drapeau déjà posé est gardé : une règle suivante a pu remplir la valeur. C'est l'idempotence
        if flag_name in res.columns:
            previous = res[flag_name].fillna(False).astype(bool)
        else:
            previous = False
        res[flag_name] = (res[column].isna() | previous).astype("boolean")
    return res, _report("missing_strategy", df, res, None, flags_set=len(columns))


def fill_saturated_zero_if_low_fat(df: pd.DataFrame) -> tuple[pd.DataFrame, RuleReport]:
    """12. Saturées manquantes = 0 si les lipides sont sous 0,5 g, car elles en sont une sous-partie.
    Le drapeau de la règle 11 garde la trace du manque d'origine.
    """
    res = df.copy()
    sat, fat = res["saturated_fat_100g"], res["fat_100g"]
    to_zero = sat.isna() & (fat < LOW_FAT_THRESHOLD)
    res["saturated_fat_100g"] = sat.mask(to_zero, 0)
    return res, _report("fill_saturated_zero_if_low_fat", df, res, to_zero, set_to_zero=to_zero.sum())


def fix_inconsistent_energy(df: pd.DataFrame) -> tuple[pd.DataFrame, RuleReport]:
    """13. énergie nulle avec des macronutriments, ou à plus de 50 % du 4/4/9 : recalculée par le 4/4/9.
    
    Si le calcul est impossible, kcal et kJ passent à NA.
    Une ligne n'est comptée que si sa valeur change, pour qu'une seconde passe ne touche rien.
    """
    res = df.copy()
    carbs, proteins, fat = res["carbohydrates_100g"], res["proteins_100g"], res["fat_100g"]
    not_alcohol = ~_is_alcohol(res)

    calc = _atwater_kcal(res)
    computable = calc.between(0, KCAL_MAX).fillna(False).astype(bool)

    zero_with_macros = (_effective_kcal(res) == 0) & ((carbs > 0) | (proteins > 0) | (fat > 0))
    zero_flagged = (zero_with_macros & not_alcohol).fillna(False).astype(bool)
    zero_fix, zero_invalid = zero_flagged & computable, zero_flagged & ~computable
    _recompute_energy(res, zero_fix)
    _invalidate_energy(res, zero_invalid)

    kcal = _effective_kcal(res)
    deviating = (
        kcal.notna() & (kcal > 0) & (calc >= ENERGY_MIN_REFERENCE)
        & ((kcal - calc).abs() / calc > ENERGY_RELATIVE_TOLERANCE)
    )
    deviation_flagged = (deviating & not_alcohol).fillna(False).astype(bool)
    deviation_fix, deviation_invalid = deviation_flagged & computable, deviation_flagged & ~computable
    _recompute_energy(res, deviation_fix)
    _invalidate_energy(res, deviation_invalid)

    # Compté seulement si une valeur change : énergie à 0 et macros minuscules, le 4/4/9 redonne 0,0. C'est l'idempotence
    changed = _changed(df["energy_kcal_100g"], res["energy_kcal_100g"]) | _changed(
        df["energy_kj_100g"], res["energy_kj_100g"]
    )
    return res, _report(
        "fix_inconsistent_energy", df, res, changed,
        zero_recomputed=(zero_fix & changed).sum(), zero_invalidated=(zero_invalid & changed).sum(),
        deviation_recomputed=(deviation_fix & changed).sum(), deviation_invalidated=(deviation_invalid & changed).sum(),
    )


def drop_rows_without_key_nutrient(
    df: pd.DataFrame, columns: list[str] = KEY_NUTRIENTS
) -> tuple[pd.DataFrame, RuleReport]:
    """14. Supprime les lignes sans aucune composante du score. Placée après la règle 13, qui peut effacer
    les dernières valeurs d'une ligne, et avant la règle 15, qui ne doit pas faire revivre une telle ligne.
    """
    mask = df[columns].isna().all(axis=1)
    res = df.loc[~mask].reset_index(drop=True)
    return res, _report(
        "drop_rows_without_key_nutrient", df, res, mask,  # lignes touchées = lignes supprimées
        rows_dropped=mask.sum(),
    )


def derive_missing_energy(df: pd.DataFrame) -> tuple[pd.DataFrame, RuleReport]:
    """15. Kcal manquantes dérivées des kJ, valeur exacte, sinon du 4/4/9, approximation.
    Ce qui reste manquant est signalé, la médiane est appliquée plus tard dans le pipeline ML.
    """
    res = df.copy()
    kcal, kj = res["energy_kcal_100g"], res["energy_kj_100g"]

    from_kj = kcal.isna() & kj.notna()
    kcal = kcal.mask(from_kj, (kj / KJ_PER_KCAL).round(1))

    calc = _atwater_kcal(res)
    from_macros = kcal.isna() & calc.between(0, KCAL_MAX)
    kcal = kcal.mask(from_macros, calc.round(1))

    res["energy_kcal_100g"] = kcal
    res["energy_kcal_100g_missing"] = kcal.isna().astype("boolean")
    return res, _report(
        "derive_missing_energy", df, res, from_kj | from_macros,
        kcal_from_kj=from_kj.sum(), kcal_from_macros=from_macros.sum(),
        flagged=res["energy_kcal_100g_missing"].sum(),
    )


# Règles 1 à 7, avant le bornage
RULES_BEFORE_RANGES = [
    type_columns,
    normalize_texts,
    enforce_unique_code,
    normalize_grade,
    drop_unclassifiable,
    reconcile_salt_sodium,
    reconcile_kcal_kj,
]

# Règles 9 à 15, après le bornage
RULES_AFTER_RANGES = [
    neutralize_subpart_above_total,
    handle_allergens_unknown,
    missing_strategy,
    fill_saturated_zero_if_low_fat,
    fix_inconsistent_energy,
    drop_rows_without_key_nutrient,
    derive_missing_energy,
]


def clean(df: pd.DataFrame) -> tuple[pd.DataFrame, list[RuleReport]]:
    """Le bornage est à part car il prend une colonne et ses bornes en plus du DataFrame."""
    reports = []

    for rule in RULES_BEFORE_RANGES:
        df, report = rule(df)
        reports.append(report)

    for column, (low, high) in RANGES.items():
        df, report = neutralize_range(df, column, low, high)
        reports.append(report)

    for rule in RULES_AFTER_RANGES:
        df, report = rule(df)
        reports.append(report)

    return df, reports