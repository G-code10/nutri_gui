"""Rejoue les contrôles de sql/controles.sql sur le Parquet et sur PostgreSQL, pour vérifier qu'ils donnent le même résultat.

Rapport : docs/data/controle.md.
Usage : python -m src.storage.run_queries, avec --no-db si PostgreSQL n'est pas lancé.

Données : © Open Food Facts contributors — ODbL.
"""

import argparse
import math
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import duckdb
import psycopg

from src import cleaning, config
from src.storage import db_connection
from src.utils import (
    aisle_slug_sql,
    display_path,
    format_int,
    markdown_table,
    require_input,
    sql_literal,
    today,
)

DEFAULT_OUTPUT = config.CONTROLS_REPORT_PATH
SUCCESS_MARKER = config.SUCCESS_MARKER
CREDIT = f"Données : {config.LICENSE}."

# Colonnes nutritionnelles de la vue, identiques dans les deux moteurs
NUTRIENTS = [
    "energy_kcal_100g", "fat_100g", "saturated_fat_100g", "carbohydrates_100g", "sugars_100g", "fiber_100g",
    "proteins_100g", "salt_100g", "sodium_100g", "fruits_vegetables_legumes_100g",
]

# Vue "produits" sur le Parquet partitionné, aisle vient du nom des dossiers aisle=<slug>
DUCKDB_VIEW = f"""
    CREATE OR REPLACE VIEW produits AS
    SELECT code, product_name, brands, food_groups_tag_1 AS aisle_tag, aisle,
           nutriscore_grade, nutriscore_score, grade_not_applicable,
           {", ".join(NUTRIENTS)},
           coalesce(len(categories_tags), 0) > 0 AS has_categories
    FROM read_parquet({{pattern}}, hive_partitioning = true)
"""

# Même vue sur la base : jointures du schéma normalisé, slug recalculé depuis aisle_code
POSTGRES_VIEW = f"""
    CREATE OR REPLACE TEMP VIEW produits AS
    SELECT p.code, p.product_name, b.name AS brands, p.aisle_code AS aisle_tag,
           {aisle_slug_sql("p.aisle_code")} AS aisle,
           CAST(p.nutriscore_grade AS VARCHAR) AS nutriscore_grade, p.nutriscore_score, p.grade_not_applicable,
           {", ".join("n." + column for column in NUTRIENTS)},
           EXISTS (SELECT 1 FROM product_categories pc WHERE pc.code = p.code) AS has_categories
    FROM products p
    JOIN nutrients n ON n.code = p.code
    LEFT JOIN brands b ON b.brand_id = p.brand_id
    WHERE p.aisle_code IS DISTINCT FROM {sql_literal(cleaning.ALCOHOL_GROUP)}
"""

SQL_PATH = config.ROOT / "sql" / "controles.sql"

# Seuils insérés dans controles.sql, lus dans cleaning.py pour suivre le nettoyage si un seuil change
PARAMETERS = {
    "kcal_max": cleaning.KCAL_MAX,
    "sugars_tolerance": cleaning.SUGARS_TOLERANCE,
    "saturated_tolerance": cleaning.SATURATED_TOLERANCE,
    "salt_per_sodium": cleaning.SALT_PER_SODIUM,
    "salt_sodium_tolerance": cleaning.SALT_SODIUM_TOLERANCE,
    "alcohol_group": cleaning.ALCOHOL_GROUP,
}


def load_queries(path: Path = SQL_PATH) -> dict[str, str]:
    """Requêtes de controles.sql, une par marqueur "-- @name:", avec les seuils de cleaning.py insérés."""
    blocks = path.read_text(encoding="utf-8").split("-- @name:")
    queries = {}
    for block in blocks[1:]:   # le premier bloc est l'en-tête du fichier
        name, query = block.split("\n", 1)
        queries[name.strip()] = query.format(**PARAMETERS).strip()
    return queries


QUERIES = load_queries()

TITLES = {
    "comptage_par_rayon": "1. Comptage par rayon",
    "completude": "2. Complétude par rayon (%)",
    "doublons": "3. Doublons",
    "bornes_coherences": "4. Bornes et cohérences",
    "distribution_nutriscore": "5. Distribution du Nutri-Score",
}
GRADES = ["a", "b", "c", "d", "e"]


@dataclass
class QueryResult:
    """Résultat d'une requête : noms de colonnes et lignes."""

    columns: list[str]
    rows: list[tuple]


@dataclass
class ControlRun:
    """Les cinq contrôles exécutés par un moteur, plus la volumétrie totale de la vue."""

    engine: str
    total: int
    results: dict[str, QueryResult]


# --- Exécution ---
def _execute(connection, query: str) -> QueryResult:
    """Exécute une requête sur une connexion DuckDB ou psycopg, et renvoie colonnes et lignes."""
    cursor = connection.execute(query)
    rows = cursor.fetchall()
    return QueryResult([description[0] for description in cursor.description], rows)


def _run_all(engine: str, connection) -> ControlRun:
    """Volumétrie de la vue puis chaque requête, dans l'ordre de QUERIES."""
    total = connection.execute("SELECT count(*) FROM produits").fetchone()[0]
    results = {}
    for name, query in QUERIES.items():
        results[name] = _execute(connection, query)
    return ControlRun(engine, int(total), results)


def run_parquet(parquet_dir: Path) -> ControlRun:
    """Contrôles en DuckDB sur le Parquet partitionné. Lève FileNotFoundError si la conversion n'est pas terminée."""
    parquet_dir = Path(parquet_dir)
    if not (parquet_dir / SUCCESS_MARKER).exists():
        raise FileNotFoundError(
            f"{parquet_dir} absent ou incomplet (pas de {SUCCESS_MARKER}) : "
            "lancer python -m nutriscope.pipeline parquet (convert_parquet)"
        )
    with duckdb.connect() as con:
        con.execute(DUCKDB_VIEW.format(pattern=sql_literal((parquet_dir / "**" / "*.parquet").as_posix())))
        return _run_all("Parquet (DuckDB)", con)


def run_postgres(conn: psycopg.Connection) -> ControlRun:
    """Contrôles sur la base PostgreSQL, via une vue temporaire qui disparaît avec la connexion, sans modifier la base."""
    conn.execute(POSTGRES_VIEW)
    return _run_all("Base (PostgreSQL)", conn)


# --- Comparaison et vérifications ---
def _same_value(left, right) -> bool:
    """Même valeur dans les deux moteurs : entiers exacts, décimaux à 1e-9 près à cause du calcul flottant."""
    if left is None or right is None:
        return left is right
    if isinstance(left, (int, float, Decimal)) and isinstance(right, (int, float, Decimal)):
        return math.isclose(float(left), float(right), rel_tol=1e-9, abs_tol=1e-9)
    return left == right


def _same_rows(rows: list[tuple], other_rows: list[tuple]) -> bool:
    """Mêmes lignes dans le même ordre, valeur par valeur."""
    if len(rows) != len(other_rows):
        return False
    for row, other_row in zip(rows, other_rows):
        if len(row) != len(other_row):
            return False
        for value, other_value in zip(row, other_row):
            if not _same_value(value, other_value):
                return False
    return True


def compare(first: ControlRun, second: ControlRun) -> dict[str, bool]:
    """{contrôle: identique ?} pour chaque contrôle, plus "volumétrie", le nombre total de produits."""
    same = {"volumétrie": first.total == second.total}
    for name, result in first.results.items():
        other = second.results[name]
        same[name] = result.columns == other.columns and _same_rows(result.rows, other.rows)
    return same


def _column(result: QueryResult, name: str) -> list:
    """Valeurs d'une colonne du résultat."""
    index = result.columns.index(name)
    return [row[index] for row in result.rows]


def checks(control_run: ControlRun) -> list[tuple[str, bool]]:
    """verifs attendues : libellé et réussite."""
    by_aisle = control_run.results["comptage_par_rayon"]
    duplicates = control_run.results["doublons"]
    anomalies = control_run.results["bornes_coherences"]
    grades = set(_column(control_run.results["distribution_nutriscore"], "grade"))

    duplicate_codes = None
    for control, groups in zip(_column(duplicates, "controle"), _column(duplicates, "groupes")):
        if control == "codes en double":
            duplicate_codes = groups

    bounds_ok = True
    for nature, count in zip(_column(anomalies, "nature"), _column(anomalies, "produits")):
        if nature == "borne" and count != 0:
            bounds_ok = False

    aisles = _column(by_aisle, "rayon")
    return [
        ("la somme du comptage par rayon égale la volumétrie totale", sum(_column(by_aisle, "produits")) == control_run.total),
        ("une ligne par rayon (aucun rayon en double)", len(aisles) == len(set(aisles))),
        ("0 code en double", duplicate_codes == 0),
        ("0 valeur hors bornes", bounds_ok),
        ("les cinq grades a-e sont présents", set(GRADES) <= grades),
    ]


# --- Rapport Markdown ---
def _cell(value) -> str:
    """Mise en forme d'une cellule : entiers groupés par milliers, décimaux à une décimale avec virgule."""
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "oui" if value else "non"
    if isinstance(value, int):
        return format_int(value)
    if isinstance(value, (float, Decimal)):
        return f"{float(value):.1f}".replace(".", ",")
    return str(value)


def _result_table(result: QueryResult) -> str:
    """Tableau Markdown d'un résultat de requête."""
    return markdown_table(result.columns, [[_cell(value) for value in row] for row in result.rows])


def build_markdown(
    parquet: ControlRun, source: str, database: ControlRun | None = None, date: str | None = None
) -> str:
    """Texte de docs/data/controle.md. La date (aujourd'hui par défaut) est la seule donnée variable."""
    date = date or today().isoformat()
    header = (
        "# Contrôles du stockage analytique\n\n"
        f"- Date : {date}\n- Source : `{source}` ({format_int(parquet.total)} produits)\n- {CREDIT}\n"
        "- Requêtes : sql/controles.sql, seuils tirés de src/cleaning.py\n"
        "- Généré par `python -m src.storage.run_queries` : ne pas modifier à la main."
    )
    sections = [header]

    rows = [[label, "✓" if ok else "✗"] for label, ok in checks(parquet)]
    sections.append("## Vérifications\n\n" + markdown_table(["Vérification", "Résultat"], rows))

    same = None
    if database is None:
        sections.append("## Parquet / base\n\nBase non interrogée (`--no-db`).")
    else:
        same = compare(parquet, database)
        rows = [[TITLES.get(name, name), "oui" if ok else "**non**"] for name, ok in same.items()]
        verdict = "identiques" if all(same.values()) else "**différents** : la base et le Parquet ne partent pas du même nettoyé"
        sections.append(
            f"## Parquet / base\n\nMêmes requêtes sur les deux moteurs ; résultats {verdict}.\n\n"
            + markdown_table(["Contrôle", "Identique"], rows)
        )

    for name, result in parquet.results.items():
        parts = [f"## {TITLES.get(name, name)}", _result_table(result)]
        if same is not None and not same[name]:
            parts.append("Résultat de la base, différent :\n\n" + _result_table(database.results[name]))
        sections.append("\n\n".join(parts))
    return "\n\n".join(sections) + "\n"


def run(parquet_dir: Path, output: Path = DEFAULT_OUTPUT, conf: dict | None = None, use_db: bool = True) -> dict:
    """Exécute les contrôles, écrit le Markdown et renvoie le résumé."""
    parquet = run_parquet(parquet_dir)
    database = None
    if use_db:
        with db_connection.connect(conf) as conn:
            database = run_postgres(conn)

    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(build_markdown(parquet, display_path(parquet_dir), database), encoding="utf-8", newline="\n")
    return {
        "parquet": parquet,
        "database": database,
        "identical": None if database is None else compare(parquet, database),
        "checks": checks(parquet),
        "output": output,
    }


def check_database(conf: dict | None = None) -> dict:
    """Les cinq contrôles sur la base seule, juste après le chargement. Renvoie le résumé des contrôles."""
    with db_connection.connect(conf) as conn:
        database = run_postgres(conn)
    return {"database": database, "checks": checks(database)}


def check_parquet_against_database(parquet_dir: Path, output: Path, conf: dict | None = None) -> dict:
    """Controles sur le parquet comparés à la base, avec écriture du rapport, renvoie le résumé de run().

    Lève RuntimeError si le parquet et la base diffèrent après avoir écrit le rapport qui montre les écarts.
    ils ne partent alors pas du même nettoyé, c'est la chaîne qu'il faut corriger.
    """
    summary = run(parquet_dir, output, conf, use_db=True)
    different = [name for name, same in summary["identical"].items() if not same]
    if different:
        raise RuntimeError(
            f"Parquet et base différents ({', '.join(different)}) : ils ne partent pas du même nettoyé ; "
            f"relancer load_db puis parquet (détail : {display_path(summary['output'])})"
        )
    return summary


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Rejoue les cinq contrôles sur le Parquet (et la base).")
    parser.add_argument("--parquet", type=Path, help="dossier partitionné (défaut : le plus récent)")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT, help="fichier Markdown à écrire")
    parser.add_argument("--no-db", action="store_true", help="ne pas interroger la base PostgreSQL")
    args = parser.parse_args(argv)

    parquet = args.parquet or require_input(
        config.PARQUET_DIR, config.PRODUCTS_PREFIX, "", None, "python -m nutriscope.pipeline parquet", require_success=True
    )
    summary = run(parquet, args.out, use_db=not args.no_db)
    for label, ok in summary["checks"]:
        print(f"[{'ok' if ok else 'ÉCHEC'}] {label}")
    if summary["identical"] is not None:
        print("Parquet / base :", "identiques" if all(summary["identical"].values()) else "DIFFÉRENTS")
    print(f"Rapport : {display_path(summary['output'])}")


if __name__ == "__main__":
    main()