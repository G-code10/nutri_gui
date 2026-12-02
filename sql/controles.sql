-- NutriScope : les cinq requêtes de contrôle.
-- Lues par src/storage/run_queries.py, qui découpe ce fichier sur les marqueurs de nom placés avant chaque requête.
-- Écrites contre la vue "produits", créée avec les mêmes colonnes dans DuckDB et dans PostgreSQL :
-- le même texte tourne sur les deux moteurs, ce qui permet de les comparer.
-- Les pourcentages sont en DOUBLE PRECISION pour éviter les écarts d'arrondi entre moteurs.
-- Les noms entre accolades sont remplacés par les seuils de src/cleaning.py.

-- @name: comptage_par_rayon
-- Une ligne par rayon (une partition) : nombre de produits et part du total.
SELECT
    aisle AS rayon,
    count(*) AS produits,
    CAST(100.0 * count(*) / sum(count(*)) OVER () AS DOUBLE PRECISION) AS part_pct
FROM produits
GROUP BY aisle
ORDER BY produits DESC, rayon;

-- @name: completude
-- Par rayon : Nutri-Score renseigné (a-e), sept nutriments clés tous présents, catégories présentes.
SELECT
    aisle AS rayon,
    count(*) AS produits,
    CAST(100.0 * count(*) FILTER (WHERE nutriscore_grade IN ('a', 'b', 'c', 'd', 'e')) / count(*)
         AS DOUBLE PRECISION) AS nutriscore_pct,
    CAST(100.0 * count(*) FILTER (
             WHERE energy_kcal_100g IS NOT NULL AND fat_100g IS NOT NULL AND saturated_fat_100g IS NOT NULL
               AND carbohydrates_100g IS NOT NULL AND sugars_100g IS NOT NULL AND proteins_100g IS NOT NULL
               AND salt_100g IS NOT NULL
         ) / count(*) AS DOUBLE PRECISION) AS sept_nutriments_pct,
    CAST(100.0 * count(*) FILTER (WHERE has_categories) / count(*) AS DOUBLE PRECISION) AS categories_pct
FROM produits
GROUP BY aisle
ORDER BY rayon;

-- @name: doublons
-- Codes-barres en double (0 attendu) ; couples nom + marque répétés (une information, pas une erreur).
SELECT 'codes en double' AS controle, count(*) AS groupes, CAST(coalesce(sum(n - 1), 0) AS BIGINT) AS lignes_en_trop
FROM (SELECT code, count(*) AS n FROM produits GROUP BY code HAVING count(*) > 1) AS codes
UNION ALL
SELECT 'couples nom + marque répétés', count(*), CAST(coalesce(sum(n - 1), 0) AS BIGINT)
FROM (
    SELECT product_name, brands, count(*) AS n
    FROM produits
    WHERE product_name IS NOT NULL AND brands IS NOT NULL
    GROUP BY product_name, brands
    HAVING count(*) > 1
) AS couples
ORDER BY controle;

-- @name: bornes_coherences
-- Bornes (0 attendu) puis cohérences restantes (listées, pas cachées), avec les tolérances du nettoyage.
SELECT 1 AS ordre, 'borne' AS nature, 'nutriment hors [0, 100] g' AS anomalie, count(*) AS produits
FROM produits
WHERE fat_100g NOT BETWEEN 0 AND 100 OR saturated_fat_100g NOT BETWEEN 0 AND 100
   OR carbohydrates_100g NOT BETWEEN 0 AND 100 OR sugars_100g NOT BETWEEN 0 AND 100
   OR fiber_100g NOT BETWEEN 0 AND 100 OR proteins_100g NOT BETWEEN 0 AND 100
   OR salt_100g NOT BETWEEN 0 AND 100 OR sodium_100g NOT BETWEEN 0 AND 100
   OR fruits_vegetables_legumes_100g NOT BETWEEN 0 AND 100
UNION ALL
SELECT 2, 'borne', 'énergie hors [0, {kcal_max}] kcal', count(*)
FROM produits
WHERE energy_kcal_100g NOT BETWEEN 0 AND {kcal_max}
UNION ALL
SELECT 3, 'cohérence', 'sucres > glucides + {sugars_tolerance} g', count(*)
FROM produits
WHERE sugars_100g > carbohydrates_100g + {sugars_tolerance}
UNION ALL
SELECT 4, 'cohérence', 'saturés > lipides + {saturated_tolerance} g', count(*)
FROM produits
WHERE saturated_fat_100g > fat_100g + {saturated_tolerance}
UNION ALL
SELECT 5, 'cohérence', 'sel ≠ sodium × {salt_per_sodium} (écart > {salt_sodium_tolerance} g)', count(*)
FROM produits
WHERE abs(salt_100g - {salt_per_sodium} * sodium_100g) > {salt_sodium_tolerance}
UNION ALL
SELECT 6, 'cohérence', 'énergie nulle avec un macronutriment positif (hors alcool)', count(*)
FROM produits
WHERE energy_kcal_100g = 0
  AND (fat_100g > 0 OR carbohydrates_100g > 0 OR proteins_100g > 0)
  AND coalesce(aisle_tag, '') <> '{alcohol_group}'
ORDER BY ordre;

-- @name: distribution_nutriscore
-- Par grade : a-e, not-applicable (drapeau du nettoyage), null (inclut « unknown », effacé au nettoyage).
SELECT
    CASE
        WHEN nutriscore_grade IN ('a', 'b', 'c', 'd', 'e') THEN nutriscore_grade
        WHEN grade_not_applicable THEN 'not-applicable'
        ELSE 'null'
    END AS grade,
    count(*) AS produits,
    CAST(100.0 * count(*) / sum(count(*)) OVER () AS DOUBLE PRECISION) AS part_pct,
    CAST(avg(nutriscore_score) AS DOUBLE PRECISION) AS score_moyen
FROM produits
GROUP BY 1
ORDER BY grade;