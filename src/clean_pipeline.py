"""Étape clean du pipeline : lit le brut, le nettoie, écrit le nettoyé et le rapport.

Le nettoyé écrit sert à la fois au chargement en base et à la conversion Parquet, qui partent donc du même fichier.
"""

import time
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from src import cleaning, config, report
from src.utils import append_duration, display_path

DEFAULT_OUTPUT = config.CLEANING_REPORT_PATH


def _write_clean(df: pd.DataFrame, path: Path) -> Path:
    """Écrit le nettoyé en Parquet avec la licence en métadonnées, via un fichier temporaire renommé à la fin.

    Une interruption ne laisse jamais un nettoyé à moitié écrit.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    table = pa.Table.from_pandas(df, preserve_index=False)
    table = table.replace_schema_metadata({**(table.schema.metadata or {}), b"license": config.LICENSE.encode()})
    temporary = path.with_name(path.name + ".tmp")
    pq.write_table(table, temporary, compression=config.COMPRESSION)
    temporary.replace(path)
    return path


def clean(source: Path, clean_path: Path, report_path: Path, durations_path: Path | None = None) -> dict:
    """Lit le brut, le nettoie, écrit le nettoyé et le rapport. Renvoie les volumes et les fichiers écrits.

    Chaque sous-étape ajoute sa durée au journal des durées, que le benchmark utilise.
    """
    source_label = display_path(source)

    started = time.perf_counter()
    before = pd.read_parquet(source)
    append_duration(config.STEP_READ, time.perf_counter() - started, len(before), source_label, durations_path)
    print(f"      Lecture : {source_label} ({len(before)} lignes)")

    started = time.perf_counter()
    after, rule_reports = cleaning.clean(before)
    append_duration(config.STEP_CLEAN, time.perf_counter() - started, len(after), source_label, durations_path)
    print(f"      Nettoyage : {len(before)} -> {len(after)} lignes ({len(rule_reports)} comptes rendus)")

    started = time.perf_counter()
    clean_written = _write_clean(after, clean_path)
    append_duration(config.STEP_WRITE_CLEAN, time.perf_counter() - started, len(after), source_label, durations_path)
    print(f"      Nettoyé : {display_path(clean_written)}")

    started = time.perf_counter()
    written = report.generate_report(before, after, rule_reports, report_path, source_label)
    append_duration(config.STEP_REPORT, time.perf_counter() - started, len(after), source_label, durations_path)
    print(f"      Rapport : {display_path(written)}")

    return {"rows_read": len(before), "rows_clean": len(after), "clean_path": clean_written, "report_path": written}
